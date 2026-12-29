import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def reject_constant(value):
    raise ValueError(value)


def test_website_data_is_strict_json():
    for path in (ROOT / 'website/data').rglob('*.json'):
        json.loads(path.read_text(encoding='utf-8'), parse_constant=reject_constant)


def test_threshold_counts_and_reported_optima():
    rows = json.loads((ROOT / 'website/data/threshold_metrics.json').read_text())
    assert len(rows) == 101
    for row in rows:
        assert sum(row[k] for k in ('tn', 'fp', 'fn', 'tp')) == 120000
        denominator = 2 * row['tp'] + row['fp'] + row['fn']
        assert row['f1_score'] == pytest.approx(2 * row['tp'] / denominator)
        assert row['illustrative_cost'] == 50000 * row['fn'] + 5000 * row['fp']
    # Check reported development optima against data, without freezing a search result.
    report = (ROOT / 'docs/reproduction_report.md').read_text(encoding='utf-8')
    best_f1 = max(rows, key=lambda x: x['f1_score'])['threshold']
    best_cost = min(rows, key=lambda x: x['illustrative_cost'])['threshold']
    assert f'F1 optimum is {best_f1:.2f}' in report
    assert f'cost optimum is {best_cost:.2f}' in report


def test_test_metrics_match_confusion_matrix():
    row = json.loads((ROOT / 'results/final_test_metrics.json').read_text())
    assert sum(row[k] for k in ('tn', 'fp', 'fn', 'tp')) == 30000
    assert row['threshold'] == .23
    assert row['precision'] == pytest.approx(row['tp'] / (row['tp'] + row['fp']))
    assert row['recall'] == pytest.approx(row['tp'] / (row['tp'] + row['fn']))
    assert row['f1_score'] == pytest.approx(2 * row['tp'] / (2 * row['tp'] + row['fp'] + row['fn']))


def test_overview_matches_fixed_results_and_audit():
    from html.parser import HTMLParser

    class Overview(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids = set()
            self.anchors = set()
            self.meters = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if 'id' in attrs:
                assert attrs['id'] not in self.ids
                self.ids.add(attrs['id'])
            if tag == 'a' and attrs.get('href', '').startswith('#'):
                self.anchors.add(attrs['href'][1:])
            if tag == 'meter':
                self.meters.append((int(attrs['value']), int(attrs['max'])))

    overview = Overview()
    overview.feed((ROOT / 'website/index.html').read_text(encoding='utf-8'))
    assert overview.anchors <= overview.ids
    metrics = json.loads((ROOT / 'results/final_test_metrics.json').read_text())
    evidence = json.loads((ROOT / 'website/data/evidence.json').read_text())
    assert metrics == evidence['final_metrics']
    groups = json.loads((ROOT / 'results/data_audit.json').read_text())['history_at_threshold_023']
    assert overview.meters == [(r['positives'] - r['missed'], r['positives']) for r in groups[:2]]
    assert sum(r['missed'] for r in groups) == metrics['fn']
