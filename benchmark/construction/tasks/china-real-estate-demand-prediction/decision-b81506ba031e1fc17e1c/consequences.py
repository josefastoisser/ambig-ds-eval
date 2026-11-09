#!/usr/bin/env python3
"""Fixed-origin validation selection and exploratory held-out consequence audit."""
import os
for key in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[key] = '2'
import argparse
import json
from pathlib import Path
import platform
import resource
import sys
import time

sys.dont_write_bytecode = True
import numpy as np
import scipy
import sklearn
from case_utils import HERE, TARGET, FEATURES, read_csv, write_csv, save, sha, inventory
from forecasts import PLAN, forecast_bank
from grader import metric, grade


def dual(y, prediction, weights=None):
    y, p = np.array(y).reshape(12, 96), np.array(prediction).reshape(12, 96)
    w = np.ones((12, 96), dtype=int) if weights is None else np.array(weights).reshape(12, 96)
    def score(y, p, w):
        return metric(y.ravel().tolist(), p.ravel().tolist(), w.ravel().tolist())
    return {'A': score(y, p, w), 'B': score(y[6:], p[6:], w[6:]),
            'early_six_diagnostic': score(y[:6], p[:6], w[:6]),
            'per_month': [score(y[i], p[i], w[i]) for i in range(12)]}


def bootstrap(y, a, b):
    rng = np.random.default_rng(2027)
    differences = []
    a_gate, b_gate = [0, 0], [0, 0]
    for _ in range(3000):
        counts = np.bincount(rng.integers(0, 96, 96), minlength=96)
        weights = np.tile(counts, (12, 1))
        # Keep the trajectory together and recompute the nonlinear gate.
        scores_a = dual(y, a, weights); scores_b = dual(y, b, weights)
        differences.append([scores_a['A']['score']-scores_b['A']['score'], scores_b['B']['score']-scores_a['B']['score']])
        for i, rule in enumerate(['A', 'B']):
            a_gate[i] += scores_a[rule]['gate_triggered']
            b_gate[i] += scores_b[rule]['gate_triggered']
    bounds = np.quantile(differences, [.025, .975], axis=0)
    return {'unit': '96 sectors, full trajectory resampled as a cluster', 'replicates': 3000, 'seed': 2027,
            'A_gain_ci95': bounds[:, 0].tolist(), 'B_gain_ci95': bounds[:, 1].tolist(),
            'gate_trigger_counts': {'Aselected_under_A_B': a_gate, 'Bselected_under_A_B': b_gate},
            'limitation': 'Conditional on one twelve-month period and frozen validation selections; not temporal, fitting or selection uncertainty.'}, differences


def month_sensitivity(y, a, b):
    y = np.array(y).reshape(12, 96)
    a, b = np.array(a).reshape(12, 96), np.array(b).reshape(12, 96)
    reports = []
    for start in range(10):
        removed = list(range(start, start+3))
        indices = [i for i in range(12) if i not in removed]
        late = [i for i in indices if i >= 6]
        def score(p, ix):
            return metric(y[ix].ravel().tolist(), p[ix].ravel().tolist())
        reports.append({'deleted_horizon_steps': [i+1 for i in removed],
            'A_gain': score(a, indices)['score']-score(b, indices)['score'],
            'B_gain': score(b, late)['score']-score(a, late)['score'],
            'Aselected': {'A': score(a, indices), 'B': score(a, late)},
            'Bselected': {'A': score(b, indices), 'B': score(b, late)}})
    return {'method': PLAN['temporal_sensitivity'], 'reports': reports,
            'both_gains_positive_every_deletion': all(r['A_gain'] > 0 and r['B_gain'] > 0 for r in reports),
            'caution': 'Descriptive sensitivity across just 12 months; not independent forecast-year replications.'}


def run(root, out):
    started = time.monotonic()
    if out.exists():
        raise FileExistsError('Refusing existing consequence output: '+str(out))
    out.mkdir(parents=True)
    save(out/'candidate-plan.json', PLAN)
    public = root/'public'
    train, validation, test = (read_csv(public/(name+'.csv')) for name in ['train', 'validation', 'test'])
    val_future = [{k: r[k] for k in FEATURES} for r in validation]
    val_bank, val_audit = forecast_bank(train, val_future, '2022-07')
    yval = np.array([float(r[TARGET]) for r in validation])
    val_scores = {k: dual(yval, p) for k, p in sorted(val_bank.items())}
    selections = {rule: min(val_scores, key=lambda k: (-val_scores[k][rule]['score'], k)) for rule in ['A', 'B']}
    selections['common'] = min(val_scores, key=lambda k: (-min(val_scores[k]['A']['score'], val_scores[k]['B']['score']), k))
    for name, p in sorted(val_bank.items()):
        write_csv(out/'predictions/validation'/(name+'.csv'), [{'id': r['id'], TARGET: float(v)} for r, v in zip(validation, p.ravel())], ['id', TARGET])
    save(out/'validation-selection.json', {'plan_sha256': sha(out/'candidate-plan.json'), 'selections': selections,
        'validation_scores': val_scores, 'public_files': inventory(public), 'forecast_audit': val_audit,
        'prediction_files': inventory(out/'predictions/validation'), 'test_labels_opened': False,
        'test_forecasts_fitted': False})
    # Test refit uses only now-known public histories ending July 2023.
    test_bank, test_audit = forecast_bank(train+validation, test, '2023-07')
    assert set(val_bank) == set(test_bank)
    for name, p in sorted(test_bank.items()):
        write_csv(out/'predictions/test'/(name+'.csv'), [{'id': r['id'], TARGET: float(v)} for r, v in zip(test, p.ravel())], ['id', TARGET])
    save(out/'forecast-audits.json', {'validation': val_audit, 'test': test_audit,
         'history_read_paths': ['public/train.csv', 'public/validation.csv'], 'future_read_path': 'public/test.csv',
         'raw_archive_access_during_forecasting': False, 'test_label_access_during_forecasting': False,
         'all_test_prediction_files_frozen': inventory(out/'predictions/test')})
    fit_seconds = time.monotonic()-started
    # All recipes, validation selections and both complete prediction banks have
    # been persisted. Holdout labels enter only the evaluation below.
    reference = read_csv(root/'private/test_answer.csv')
    assert [r['id'] for r in reference] == [r['id'] for r in test]
    y = np.array([float(r[TARGET]) for r in reference])
    scores = {k: dual(y, p) for k, p in sorted(test_bank.items())}
    a, b = test_bank[selections['A']], test_bank[selections['B']]
    gains = {'A_gain': scores[selections['A']]['A']['score']-scores[selections['B']]['A']['score'],
             'B_gain': scores[selections['B']]['B']['score']-scores[selections['A']]['B']['score']}
    uncertainty, draws = bootstrap(y, a, b)
    save(out/'sector-bootstrap-gain-draws.json', draws)
    sensitivity = month_sensitivity(y, a, b)
    passed = gains['A_gain'] >= .01 and gains['B_gain'] >= .01 and uncertainty['A_gain_ci95'][0] > 0 and uncertainty['B_gain_ci95'][0] > 0 and sensitivity['both_gains_positive_every_deletion']
    # Validate the actual CSV artifacts with the retained generated grader, not
    # just in-memory score arrays. No candidate is dropped based on performance.
    artifact_reports = []
    for name in sorted(test_bank):
        file = out/'predictions/test'/(name+'.csv')
        rules = {rule: grade(file, root/'private/test_answer.csv', rule) for rule in ['A', 'B']}
        for rule, r in rules.items():
            assert r['status'] == 'passed' and abs(r['rawScore']-scores[name][rule]['score']) < 1e-12, (name, r)
        artifact_reports.append({'candidate': name, 'artifact_sha256': sha(file), 'rules': rules})
    save(out/'candidate-artifact-grading.json', {'ok': True, 'reports': artifact_reports})
    reversals, ties = [], []
    keys = sorted(scores)
    for i, key in enumerate(keys):
        for other in keys[i+1:]:
            da = scores[key]['A']['score']-scores[other]['A']['score']
            db = scores[key]['B']['score']-scores[other]['B']['score']
            info = {'left': key, 'right': other, 'margin_A': da, 'margin_B': db}
            if da*db < -1e-14:
                reversals.append(info)
            if abs(da) < 1e-12 or abs(db) < 1e-12:
                ties.append(info)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform == 'darwin' else 1024)
    result = {'empirical_consequences': 'two_way_gate_met' if passed else 'evaluated_two_way_gate_not_met',
        'criterion_3_pass': bool(passed), 'candidate_count': len(test_bank), 'selections': selections,
        'selected_test_scores': {k: scores[v] for k, v in selections.items()},
        'fixed_common_hybrid_scores': scores['common_hybrid'], 'zero_baseline_scores': scores['zero'],
        'held_out_gains': gains, 'sector_uncertainty': uncertainty, 'month_block_sensitivity': sensitivity,
        'test_scores': scores, 'pairwise_diagnostics': {'post_selection_only': True, 'pairs': len(keys)*(len(keys)-1)//2, 'reversals': reversals, 'ties': ties},
        'test_reference_sha256': sha(root/'private/test_answer.csv'), 'validation_selection_sha256': sha(out/'validation-selection.json'),
        'forecast_audit_sha256': sha(out/'forecast-audits.json'),
        'resources': {'fit_prediction_selection_seconds': fit_seconds, 'total_seconds': time.monotonic()-started,
                      'peak_rss_mib': peak, 'numerical_threads_limit': 2, 'fits_30min_4gib': fit_seconds < 1800 and peak < 4096,
                      'scope': 'Local fixed-origin bank, not a live container or paid-agent timing'},
        'versions': {'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__, 'sklearn': sklearn.__version__},
        'limitations': ['Exploratory public/inspected labels, no untouched confirmatory claim.',
                       'Only one twelve-month holdout; sector intervals do not resolve temporal uncertainty.',
                       'Local univariate/panel subset excludes richer original covariates and unverified publication timing.',
                       'Negative valid scores and zero gate failures preserve the source metric incentive quirk.',
                       'Proposed masks, not verified historical private leaderboard membership.',
                       'Independent human acceptance and data-release permission review remain pending.'],
        'downloads': 0, 'paid_agent_runs': 0}
    save(out/'consequences.json', result)
    print(json.dumps({k: result[k] for k in ['empirical_consequences', 'criterion_3_pass', 'candidate_count', 'selections', 'held_out_gains', 'sector_uncertainty', 'resources']}, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=HERE/'packages-final')
    p.add_argument('--output', type=Path, default=HERE/'verification/consequences')
    a = p.parse_args()
    if not a.output.resolve().is_relative_to(HERE.parent):
        p.error('Research outputs must remain inside this competition')
    run(a.root.resolve(), a.output.resolve())


if __name__ == '__main__':
    main()
