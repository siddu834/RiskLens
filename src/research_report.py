"""Aggregate only. No borrower profiles, IDs, labels or individual scores are published."""
import json
import platform
from hashlib import sha256

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import (average_precision_score, brier_score_loss, log_loss,
                             precision_recall_curve, roc_auc_score, roc_curve)

from src.benchmark import FEATURES, LATE, MODELS, ROOT, development
from src.config import TARGET_COL
from src.preprocessing import clean_data


def paired_test(challenger, reference, ratio):
    """Positive differences favor challenger. Fold dependence correction is approximate."""
    d = np.asarray(challenger) - np.asarray(reference)
    n, mean = len(d), float(d.mean())
    if n < 2 or not np.isfinite(d).all() or np.ptp(d) == 0:
        raise ValueError('Need at least two finite, nonconstant paired differences')
    se = d.std(ddof=1) * np.sqrt(1 / n + ratio)
    half = stats.t.ppf(.975, n - 1) * se
    return dict(mean=mean, differences=d.tolist(), paired_p=float(stats.ttest_rel(challenger, reference).pvalue),
                corrected_p=float(2 * stats.t.sf(abs(mean / se), n - 1)),
                ci95=[mean-half, mean+half], df=n-1)


def holm(tests):
    """Step-down family-wise adjustment of corrected, two-sided p-values."""
    ordered = sorted(tests, key=lambda t: t['corrected_p'])
    running = 0.
    for i, row in enumerate(ordered):
        running = max(running, (len(ordered)-i)*row['corrected_p'])
        row['holm_p'] = min(1., running)


def performance(y, p):
    return dict(ap=average_precision_score(y, p), roc=roc_auc_score(y, p),
                brier=brier_score_loss(y, p), log_loss=log_loss(y, p))


def calibration(y, p):
    bins = np.minimum((p*10).astype(int), 9)
    result = []
    for i in range(10):
        idx = bins == i
        if idx.any():
            result.append([float(p[idx].mean()), float(y[idx].mean()), int(idx.sum())])
    return result


def curves(y, p):
    fpr, tpr, _ = roc_curve(y, p)
    precision, recall, _ = precision_recall_curve(y, p)

    def sample(x, z, progress):
        # Keep real thresholds spread across the plot. Uniform threshold-index
        # sampling hides most high-precision behavior on imbalanced data.
        indices = np.searchsorted(progress, np.linspace(0, progress[-1], 151))
        indices[-1] = len(x) - 1
        return np.column_stack([x[indices], z[indices]]).round(5).tolist()
    return dict(roc=sample(fpr, tpr, fpr + tpr), pr=sample(recall, precision, 1 - recall))


def top_budget(y, p, fraction=.05, subgroup=None):
    """Expected positives with random tie breaking at the budget boundary."""
    k = int(len(y) * fraction)
    cut = np.partition(p, len(y)-k)[-k]
    above = p > cut
    values = y if subgroup is None else y * subgroup
    return float(values[above].sum() + (k-above.sum())*values[p == cut].mean())


def audit(x, y, external):
    source = clean_data(x)
    other = clean_data(external) if external is not None else None
    rows = []
    for key in FEATURES:
        v = source[key]
        missing = v.isna().to_numpy()
        row = dict(feature=key, missing=int(missing.sum()), median=v.median(),
                   p01=v.quantile(.01), p99=v.quantile(.99),
                   spearman=v.corr(pd.Series(y), method='spearman'),
                   rate_observed=y[~missing].mean(),
                   rate_missing=y[missing].mean() if missing.any() else None)
        if other is not None:
            w = other[key]
            row.update(ks=stats.ks_2samp(v.dropna(), w.dropna()).statistic,
                       missing_delta_pp=float((w.isna().mean()-missing.mean())*100))
        rows.append(row)
    return rows


def report():
    import sklearn, scipy, xgboost, imblearn
    with np.load(ROOT / '.runs/benchmark.npz', allow_pickle=False) as data:
        y, folds, scores = data['y'], data['folds'], data['scores']
        diagnostics = json.loads(str(data['diagnostics']))
        assert tuple(data['models']) == MODELS
    x, expected = development()
    np.testing.assert_array_equal(y, expected)
    assert scores.shape == (len(y), len(MODELS), 2)
    if not np.isfinite(scores).all() or scores.min() < 0 or scores.max() > 1:
        raise ValueError('Invalid probabilities')
    rows = []
    models = {}
    no_history = x[LATE].eq(0).all(axis=1).to_numpy()
    for j, name in enumerate(MODELS):
        raw, calibrated = scores[:, j].T
        for fold in range(1, 6):
            mask = folds == fold
            rows.append(dict(model=name, fold=fold, n=int(mask.sum()),
                             **performance(y[mask], calibrated[mask])))
        models[name] = dict(raw=performance(y, raw), calibrated=performance(y, calibrated),
                            raw_bins=calibration(y, raw), bins=calibration(y, calibrated),
                            top_5_caught=top_budget(y, calibrated),
                            no_late_caught=top_budget(y, calibrated, subgroup=no_history),
                            **curves(y, calibrated))
    table = pd.DataFrame(rows)
    wide = table.pivot(index='fold', columns='model', values='ap')
    ratio = float(np.mean([d['validation'] / (d['fit']+d['calibration']) for d in diagnostics]))
    tests = []
    for ref in MODELS:
        if ref != 'XGBoost':
            tests.append(dict(reference=ref, **paired_test(wide.XGBoost, wide[ref], ratio)))
    holm(tests)
    importance = pd.DataFrame([d.pop('shap') for d in diagnostics]).mean().sort_values(ascending=False)
    test_file = ROOT / 'data/cs-test.csv'
    external = pd.read_csv(test_file, index_col=0) if test_file.exists() else None
    if external is not None and (not external[TARGET_COL].isna().all() or len(external) != 101503):
        raise ValueError('Expected the unlabeled Kaggle competition file')
    result = dict(records=len(x), positives=int(y.sum()), folds=diagnostics,
                  no_late_positives=int(y[no_history].sum()),
                  models=models, tests=tests, validation_train_ratio=ratio, shap=importance.to_dict(),
                  audit=audit(x, y, external), external_n=len(external) if external is not None else 0,
                  versions={m.__name__:m.__version__ for m in [np,pd,scipy,sklearn,xgboost,imblearn]},
                  python=platform.python_version(),
                  sources={f.name:sha256(f.read_bytes()).hexdigest() for f in
                           [ROOT/'data/cs-training.csv',test_file] if f.exists()})
    output = ROOT / 'website/data/benchmark.json'
    output.write_text(json.dumps(result, allow_nan=False, separators=(',', ':'))+'\n')
    table.to_csv(ROOT / 'results/benchmark_folds.csv', index=False)
    print(wide.mean().to_string())
    print('Wrote aggregate results to', output)
