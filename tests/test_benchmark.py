"""Regression tests use synthetic profiles and the public aggregates only."""
import json

import numpy as np
import pandas as pd
import pytest
from scipy.stats import ttest_rel

from src.benchmark import FEATURES, LATE, MODELS, ROOT, UTIL, engineer, matrices, partitions
from src.preprocessing import clean_data
from src.research_report import calibration, holm, paired_test, top_budget


def example():
    x = pd.DataFrame(1., columns=FEATURES, index=range(100))
    x['age'] = np.arange(100) + 18.
    x.loc[1::2, 'age'] = x['age'].to_numpy()[::2]
    return x, np.arange(100) % 6 == 0


def test_group_isolation_and_oof_coverage():
    x, y = example()
    seen = []
    for fit, cal, valid in partitions(x, y):
        ids = [set(x.age.iloc[idx]) for idx in (fit, cal, valid)]
        assert sum(map(len, ids)) == len(set.union(*ids))
        assert len(fit) + len(cal) + len(valid) == len(y)
        seen.extend(valid)
    assert sorted(seen) == list(range(len(y)))


def test_domain_features_propagate_unknowns_without_inventing_data():
    x, _ = example()
    x.loc[0, LATE[0]] = 96
    x.loc[0, 'NumberOfOpenCreditLinesAndLoans'] = 0
    x.loc[0, 'MonthlyIncome'] = np.nan
    result = engineer(clean_data(x))
    assert result.loc[0, ['property_share','total_late','late_buckets',
                          'utilization_x_late','log_income_per_person']].isna().all()
    assert result.loc[1, 'total_late'] == result.loc[1, 'late_buckets'] == 3
    assert result.loc[1, 'log_income_per_person'] == pytest.approx(np.log1p(.5))
    assert x.loc[0, LATE[0]] == 96


def test_calibration_and_validation_cannot_change_fit_transformations():
    x, y = example()
    parts = next(partitions(x, y))
    before = matrices(x, parts)
    x.loc[np.r_[parts[1], parts[2]], [UTIL, 'MonthlyIncome']] = 1e8
    after = matrices(x, parts)
    for a, b in zip(before[:2], after[:2]):
        np.testing.assert_array_equal(a[parts[0]], b[parts[0]])
    assert np.isfinite(after[1]).all()


def test_statistics_and_tied_budget():
    a = np.array([.45, .42, .41, .4, .39])
    b = np.full(5, .38)
    test = paired_test(a, b, .25)
    assert test['paired_p'] == pytest.approx(ttest_rel(a, b).pvalue)
    assert test['corrected_p'] > test['paired_p']
    assert test['mean'] == pytest.approx(.034)
    with pytest.raises(ValueError):
        paired_test(a, a, .25)
    tests = [dict(corrected_p=p) for p in [.025, .01, .026]]
    holm(tests)
    assert [r['holm_p'] for r in tests] == pytest.approx([.05, .03, .05])
    y = np.array([1, 0, 1, 0])
    p = np.array([1., .8, .8, 0.])
    assert top_budget(y, p, .5) == 1.5
    assert sum(n for _, _, n in calibration(y, p)) == len(y)


def test_exported_experiment_matches_folds():
    data = json.loads((ROOT / 'website/data/benchmark.json').read_text())
    scores = pd.read_csv(ROOT / 'results/benchmark_folds.csv')
    assert len(scores) == 5 * len(MODELS)
    assert set(data['models']) == set(MODELS)
    assert data['records'] == 120000 and data['positives'] == 8021
    assert data['sources']['cs-training.csv'] == json.loads(
        (ROOT / 'results/data_audit.json').read_text())['source_sha256']
    for row in data['folds']:
        assert row['fit']+row['calibration']+row['validation'] == 120000
    for name, entry in data['models'].items():
        assert sum(row[2] for row in entry['bins']) == 120000
        assert 0 <= entry['no_late_caught'] <= entry['top_5_caught'] <= 6000
        assert all(0 <= entry['calibrated'][k] <= 1 for k in ('roc','ap','brier'))
    ap = scores.pivot(index='fold', columns='model', values='ap')
    for row in data['tests']:
        actual = paired_test(ap.XGBoost, ap[row['reference']], data['validation_train_ratio'])
        assert actual['corrected_p'] == pytest.approx(row['corrected_p'], abs=1e-10)
        assert row['holm_p'] >= row['corrected_p']


def test_curve_export_spans_both_axes_with_rare_events():
    from src.research_report import curves

    y = np.zeros(20000, dtype=int)
    y[-300:] = 1
    displayed = curves(y, np.arange(len(y)))
    recall, precision = np.array(displayed['pr']).T
    assert recall[0] == 1 and recall[-1] == 0
    assert precision[0] == pytest.approx(y.mean()) and precision[-1] == 1
    assert np.all(np.diff(recall) <= 0)
    assert np.max(-np.diff(recall)) < .011
    assert displayed['roc'][0] == [0, 0] and displayed['roc'][-1] == [1, 1]
