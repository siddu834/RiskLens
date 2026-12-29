"""Run from the project root. Only anonymous aggregate results leave .runs/."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.benchmark import MODELS, development, partitions, run_fold


def train():
    x, y = development()
    private = ROOT / '.runs'
    private.mkdir(exist_ok=True)
    folds = np.zeros(len(x), dtype=int)
    predictions = np.full((len(x), len(MODELS), 2), np.nan)
    diagnostics = []
    with threadpool_limits(limits=1, user_api='blas'):
        for number, indices in enumerate(partitions(x, y), 1):
            fit, cal, valid = indices
            if folds[valid].any():
                raise ValueError('Duplicate validation indices')
            folds[valid] = number
            print(f'Fold {number} sizes', [len(a) for a in indices], flush=True)
            scores, shap, epochs = run_fold(x, y, indices, number)
            for j, name in enumerate(MODELS):
                predictions[valid, j] = scores[name]
            diagnostics.append(dict(fold=number, fit=len(fit), calibration=len(cal),
                                    validation=len(valid), nn_epochs=epochs, shap=shap))
    if (folds == 0).any() or not np.isfinite(predictions).all():
        raise ValueError('Incomplete predictions')
    np.savez_compressed(private / 'benchmark.npz', y=y, folds=folds, scores=predictions,
                        models=np.array(MODELS), diagnostics=json.dumps(diagnostics))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report-only', action='store_true', help='Recompute aggregates from private scores')
    if not parser.parse_args().report_only:
        train()
    from src.research_report import report
    report()
    from scripts.plot_comparisons import draw
    draw(json.loads((ROOT / "website/data/benchmark.json").read_text())["tests"])
