"""Development-only model comparison. Keep the frozen browser model independent."""
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, train_test_split

from src.config import RANDOM_SEED, TARGET_COL
from src.preprocessing import PercentileCapper, clean_data

ROOT = Path(__file__).resolve().parents[1]
UTIL = 'RevolvingUtilizationOfUnsecuredLines'
LATE = ['NumberOfTime30-59DaysPastDueNotWorse', 'NumberOfTime60-89DaysPastDueNotWorse',
        'NumberOfTimes90DaysLate']
FEATURES = [UTIL, 'age', LATE[0], 'DebtRatio', 'MonthlyIncome',
            'NumberOfOpenCreditLinesAndLoans', LATE[2], 'NumberRealEstateLoansOrLines',
            LATE[1], 'NumberOfDependents']
MODELS = ('Logistic', 'Balanced logistic', 'SMOTE logistic', 'Random forest',
          'XGBoost base', 'XGBoost', 'Neural net')


def development():
    import json
    source = ROOT / 'data/cs-training.csv'
    audit = json.loads((ROOT / 'results/data_audit.json').read_text())
    if sha256(source.read_bytes()).hexdigest() != audit['source_sha256']:
        raise ValueError('Expected the original Kaggle cs-training.csv. Check contents and line endings.')
    frame = pd.read_csv(source, index_col=0)
    dev, _ = train_test_split(frame, stratify=frame[TARGET_COL], test_size=.2,
                              random_state=RANDOM_SEED)
    if len(dev) != 120000 or dev[TARGET_COL].sum() != 8021:
        raise ValueError('Development split differs from the original study')
    return dev[FEATURES].reset_index(drop=True), dev[TARGET_COL].to_numpy()


def partitions(x, y):
    """Stratify profile groups by whether any member is positive, never split a group."""
    groups = pd.util.hash_pandas_object(x[FEATURES], index=False).to_numpy()
    unique, inverse = np.unique(groups, return_inverse=True)
    strata = np.bincount(inverse, weights=y) > 0
    outer = StratifiedKFold(5, shuffle=True, random_state=RANDOM_SEED)
    for fold, (train, valid) in enumerate(outer.split(unique, strata), 1):
        fit, cal = train_test_split(train, stratify=strata[train], test_size=.2,
                                    random_state=RANDOM_SEED + fold)
        yield tuple(np.flatnonzero(np.isin(inverse, ids)) for ids in (fit, cal, valid))


def engineer(clean):
    """Use cleaned counts and fold-capped utilization. No outcome or population statistics."""
    x = clean.copy()
    # A sentinel in any bucket makes the aggregate history unknown.
    x['total_late'] = x[LATE].sum(axis=1, min_count=3)
    x['late_buckets'] = x[LATE].gt(0).sum(axis=1).where(x['total_late'].notna())
    x['severe_history'] = x[LATE[2]].gt(0).astype(float).where(x[LATE[2]].notna())
    x['utilization_x_late'] = x[UTIL] * np.log1p(x['total_late'])
    x['log_income_per_person'] = np.log1p(x.MonthlyIncome / (1 + x.NumberOfDependents))
    lines = x.NumberOfOpenCreditLinesAndLoans
    x['property_share'] = x.NumberRealEstateLoansOrLines / lines.where(lines > 0)
    return x


def matrices(x, indices):
    """Fit caps, tail transformations, imputation and scaling using only fit rows."""
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import StandardScaler

    fit, _, _ = indices
    clean = clean_data(x[FEATURES])
    capper = PercentileCapper([UTIL, 'DebtRatio']).fit(clean.iloc[fit])
    clean = capper.transform(clean)
    expanded = engineer(clean)
    for key in ('MonthlyIncome', 'DebtRatio'):
        expanded[key] = np.log1p(expanded[key])
    imputer = SimpleImputer(strategy='median', keep_empty_features=True).fit(expanded.iloc[fit])
    raw = imputer.transform(expanded).astype('float32')
    scaled = StandardScaler().fit(raw[fit]).transform(raw)
    return raw, scaled, list(expanded.columns), clean.shape[1]


def estimator(name, seed, y):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    from xgboost import XGBClassifier

    if name in MODELS[:3]:
        weight = 'balanced' if name == 'Balanced logistic' else None
        return LogisticRegression(max_iter=600, class_weight=weight, random_state=seed)
    if name == 'Random forest':
        return RandomForestClassifier(n_estimators=100, min_samples_leaf=15, max_depth=12,
                                      n_jobs=2, random_state=seed)
    if name in ('XGBoost base', 'XGBoost'):
        return XGBClassifier(n_estimators=200, max_depth=4, learning_rate=.06, subsample=.85,
                             min_child_weight=5, tree_method='hist', random_state=seed, n_jobs=2,
                             scale_pos_weight=float((y == 0).sum() / y.sum()))
    if name == 'Neural net':
        return MLPClassifier(hidden_layer_sizes=(32, 16), activation='relu', solver='adam',
                             batch_size=512, max_iter=150, n_iter_no_change=5, tol=1e-4,
                             random_state=seed)
    raise ValueError(name)


def log_odds(prob):
    p = np.clip(prob, 1e-7, 1 - 1e-7).astype(float)
    return np.log(p / (1 - p)).reshape(-1, 1)


def explain(booster, validation, columns, seed):
    """TreeSHAP on a fixed sample of validation rows in the raw score space."""
    import xgboost as xgb

    rows = np.random.default_rng(seed).choice(len(validation), min(1000, len(validation)), replace=False)
    m = xgb.DMatrix(validation[rows], nthread=2)
    contributions = booster.predict(m, pred_contribs=True)
    margins = booster.predict(m, output_margin=True)
    np.testing.assert_allclose(contributions.sum(axis=1), margins, atol=5e-5)
    return dict(zip(columns, np.abs(contributions[:, :-1]).mean(axis=0).astype(float)))


def run_fold(x, y, indices, fold, models=MODELS):
    from imblearn.over_sampling import SMOTE
    from sklearn.linear_model import LogisticRegression

    seed = RANDOM_SEED + fold
    fit, cal, valid = indices
    raw, scaled, columns, n_base = matrices(x, indices)
    predictions = {}
    importance = {}
    epochs = None
    for name in models:
        values = scaled if name in (*MODELS[:3], 'Neural net') else raw
        if name == 'XGBoost base':
            values = raw[:, :n_base]
        train_x, train_y = values[fit], y[fit]
        if name == 'SMOTE logistic':
            train_x, train_y = SMOTE(sampling_strategy=.5, random_state=seed).fit_resample(train_x, train_y)
        clf = estimator(name, seed, train_y)
        clf.fit(train_x, train_y)
        p_cal = clf.predict_proba(values[cal])[:, 1]
        p = clf.predict_proba(values[valid])[:, 1]
        calibration = LogisticRegression(C=1e6, max_iter=500, tol=1e-8)
        calibration.fit(log_odds(p_cal), y[cal])
        q = calibration.predict_proba(log_odds(p))[:, 1]
        if not np.isfinite(q).all():
            raise ValueError('Non-finite probability')
        predictions[name] = np.column_stack((p, q))
        if name == 'Neural net':
            epochs = int(clf.n_iter_)
        if name == 'XGBoost':
            importance = explain(clf.get_booster(), values[valid], columns, seed)
        print(f'Fold {fold} complete for {name}', flush=True)
    return predictions, importance, epochs
