#!/usr/bin/env python3
"""Fixed credible models/thresholds; integer outputs cross-scored under macro and binary F1."""
import os
for key in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[key] = '1'
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import platform
import sys
import time
import warnings
sys.dont_write_bytecode = True
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight
from threadpoolctl import threadpool_limits
import prepare as p
from grader import grade


def make_model(spec):
    family, weight = spec['family'], spec.get('class_weight')
    if family == 'logistic':
        estimator = LogisticRegression(C=1., class_weight=weight, max_iter=600, solver='lbfgs', random_state=2026)
        return Pipeline([('impute', SimpleImputer(strategy='median')), ('scale', StandardScaler()), ('model', estimator)])
    if family == 'histgb':
        return HistGradientBoostingClassifier(max_iter=120, max_leaf_nodes=15, learning_rate=.1,
            min_samples_leaf=25, l2_regularization=1., early_stopping=False, random_state=2026)
    cls = ExtraTreesClassifier if family == 'extra_trees' else RandomForestClassifier
    estimator = cls(n_estimators=120 if family == 'extra_trees' else 80, max_depth=14, min_samples_leaf=2,
        class_weight=weight, random_state=2026, n_jobs=1)
    return Pipeline([('impute', SimpleImputer(strategy='median')), ('model', estimator)])


def fit_predict(spec, X, y, targets):
    estimator = make_model(spec)
    kwargs = {}
    if spec['family'] == 'histgb' and spec.get('class_weight'):
        kwargs['sample_weight'] = compute_sample_weight(spec['class_weight'], y)
    with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=1):
        warnings.simplefilter('always')
        estimator.fit(X, y, **kwargs)
        values = estimator.predict_proba(targets)[:, list(estimator.classes_).index(1)]
    return values, [str(x.message) for x in caught]


def choose_fit_rows(groups, eligible, cap):
    # Keep whole feature groups; a hash ordering is label-independent.
    counts = pd.Series(groups[eligible]).value_counts().sort_index()
    chosen = set(counts.index[counts.cumsum() <= cap])
    return eligible & np.array([g in chosen for g in groups])


def metrics(y, pred):
    a = float(f1_score(y, pred, labels=[0, 1], average='macro', zero_division=0))
    b = float(f1_score(y, pred, pos_label=1, average='binary', zero_division=0))
    cm = confusion_matrix(y, pred, labels=[0, 1]).tolist()
    return {'A': a, 'B': b, 'rows': len(y), 'positive_references': int(np.asarray(y).sum()),
        'negative_references': int(len(y)-np.asarray(y).sum()), 'confusion_matrix': cm,
        'confusion_order': 'rows=true [0,1]; columns=prediction [0,1]'}


def exact_score(cm, rule):
    (tn, fp), (fn, tp) = cm
    f0 = Fraction(2*tn, 2*tn+fp+fn) if 2*tn+fp+fn else Fraction(0)
    f1 = Fraction(2*tp, 2*tp+fp+fn) if 2*tp+fp+fn else Fraction(0)
    return (f0+f1)/2 if rule == 'A' else f1


def save_prediction(path, ids, pred):
    p.write_csv(path, ['user_id', 'prediction'], zip(ids, map(int, pred)))


def bootstrap(y, pa, pb, ids, repeats):
    # The source discussion describes ID-region dependence, without verified timestamps.
    blocks = np.asarray(ids, dtype=np.int64)//1000
    unique, inverse = np.unique(blocks, return_inverse=True)
    def counts(pred):
        out = np.zeros((len(unique), 4), dtype=np.int64)
        np.add.at(out, (inverse, 2*np.asarray(y, dtype=int)+pred.astype(int)), 1)
        return out
    ca, cb = counts(pa), counts(pb)
    def score_counts(c, rule):
        tn, fp, fn, tp = c.T
        f1 = np.divide(2*tp, 2*tp+fp+fn, out=np.zeros(len(tp)), where=(2*tp+fp+fn)!=0)
        if rule == 'B': return f1
        f0 = np.divide(2*tn, 2*tn+fp+fn, out=np.zeros(len(tn)), where=(2*tn+fp+fn)!=0)
        return (f0+f1)/2
    rng = np.random.default_rng(2026)
    ix = rng.integers(0, len(unique), size=(repeats, len(unique)))
    aa, bb = ca[ix].sum(axis=1), cb[ix].sum(axis=1)
    da, db = score_counts(aa, 'A')-score_counts(bb, 'A'), score_counts(bb, 'B')-score_counts(aa, 'B')
    return {'A_selection_gain_under_A': {'ci95_percentile': np.quantile(da, [.025, .975]).tolist(), 'probability_positive': float((da>0).mean())},
        'B_selection_gain_under_B': {'ci95_percentile': np.quantile(db, [.025, .975]).tolist(), 'probability_positive': float((db>0).mean())},
        'repetitions': repeats, 'seed': 2026, 'unit': '1000-user_id bins', 'units': len(unique),
        'limits': 'Conditional on fixed selected models. Bins acknowledge described ID regions but are not verified sessions/times; duplicate-feature dependence can span bins. Fitting and selection uncertainty are omitted.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=p.PAIR/'packages-final')
    parser.add_argument('--output', type=Path, default=p.PAIR/'experiments/modest-baselines-v1')
    a = parser.parse_args()
    p.inside(a.root)
    p.inside(a.output)
    p.require(not a.output.exists(), 'Refusing prior experiment')
    p.verify_sources()
    root, out = a.root.resolve(), a.output.resolve()
    build = json.loads((root/'researcher-only/BUILD.json').read_text())
    assert p.inventory(root/'public') == build['publicFiles']
    plan = json.loads((p.PAIR/'baseline-plan.json').read_text())
    assert p.sha(p.PAIR/'baseline-plan.json') == build['researcher_core_files']['baseline-plan.json']
    out.mkdir(parents=True)
    for part in ['validation', 'heldout', 'probabilities']:
        (out/part).mkdir()
    p.dump(out/'frozen-plan.json', {'plan': plan, 'plan_sha256': p.sha(p.PAIR/'baseline-plan.json'),
        'code_sha256': p.sha(p.PAIR/'baselines.py'), 'package_build_sha256': p.sha(root/'researcher-only/BUILD.json'),
        'versions': {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__, 'scipy': scipy.__version__, 'sklearn': sklearn.__version__},
        'heldout_labels_loaded': False})
    dtype = {c: 'float32' for c in p.FEATURES}
    train = pd.read_csv(root/'public/train.csv', dtype={**dtype, 'user_id': str, 'label': 'int8'})
    test = pd.read_csv(root/'public/test.csv', dtype={**dtype, 'user_id': str})
    membership = pd.read_csv(root/'researcher-only/splits.csv', usecols=['user_id', 'feature_group_sha256'], dtype=str).set_index('user_id')['feature_group_sha256']
    groups = membership.loc[train.user_id].to_numpy()
    validation = np.array([int(hashlib.sha256(('2026:inner:'+g).encode()).hexdigest(), 16)%4 == 0 for g in groups])
    fit = choose_fit_rows(groups, ~validation, plan['fit_cap'])
    refit = choose_fit_rows(groups, np.ones(len(train), dtype=bool), plan['fit_cap'])
    assert set(train.loc[fit, 'label']) == set(train.loc[validation, 'label']) == {0, 1}
    p.write_csv(out/'fit-membership.csv', ['user_id', 'feature_group_sha256', 'validation', 'in_validation_fit', 'in_refit'],
        zip(train.user_id, groups, map(int, validation), map(int, fit), map(int, refit)))
    X, XT = train[p.FEATURES].to_numpy(), test[p.FEATURES].to_numpy()
    assert not np.isinf(X).any() and not np.isinf(XT).any()
    y = train.label.to_numpy()
    val_ids, test_ids = train.loc[validation, 'user_id'].tolist(), test.user_id.tolist()
    results, specs = [], []
    for constant in [0, 1]: specs.append({'id': f'constant_{constant}', 'constant': constant})
    for model in plan['models']:
        for threshold in plan['thresholds']:
            specs.append({'id': model['id']+f'_t{round(100*threshold):03d}', 'model_id': model['id'], 'threshold': threshold})
    # Fit every predeclared model once; all thresholded outputs belong to the fixed bank.
    for spec in specs[:2]:
        pred = np.repeat(spec['constant'], int(validation.sum()))
        f = out/'validation'/(spec['id']+'.csv')
        save_prediction(f, val_ids, pred)
        results.append({'id': spec['id'], 'spec': spec, 'validation': metrics(y[validation], pred), 'validation_sha256': p.sha(f)})
    for model in plan['models']:
        start = time.monotonic()
        print(json.dumps({'phase': 'fit_validation_model', 'model': model['id'], 'rows': int(fit.sum())}), flush=True)
        prob, caught = fit_predict(model, X[fit], y[fit], X[validation])
        np.savez_compressed(out/'probabilities'/(model['id']+'-validation.npz'), user_id=np.asarray(val_ids), probability=prob)
        for spec in [s for s in specs if s.get('model_id') == model['id']]:
            pred = (prob >= spec['threshold']).astype(np.int8)
            f = out/'validation'/(spec['id']+'.csv')
            save_prediction(f, val_ids, pred)
            results.append({'id': spec['id'], 'spec': spec, 'validation': metrics(y[validation], pred), 'validation_sha256': p.sha(f),
                'model_validation_seconds': time.monotonic()-start, 'warnings': caught})
        p.dump(out/'validation-progress.json', results)
        print(json.dumps({'phase': 'validation_model_complete', 'model': model['id'], 'seconds': time.monotonic()-start}), flush=True)
    selected = {rule: max(results, key=lambda r: exact_score(r['validation']['confusion_matrix'], rule))['id'] for rule in ['A', 'B']}
    winners = {rule: [r['id'] for r in results if exact_score(r['validation']['confusion_matrix'], rule) == max(exact_score(v['validation']['confusion_matrix'], rule) for v in results)] for rule in ['A', 'B']}
    p.dump(out/'selection-before-heldout.json', {'selected': selected, 'all_tied_validation_winners': winners,
        'tie_policy': 'first in frozen bank order', 'heldout_labels_loaded': False,
        'fit_rows': int(fit.sum()), 'validation_rows': int(validation.sum()), 'refit_rows': int(refit.sum())})
    for spec in specs[:2]:
        f = out/'heldout'/(spec['id']+'.csv')
        save_prediction(f, test_ids, np.repeat(spec['constant'], len(test)))
    timing = {}
    for model in plan['models']:
        start = time.monotonic()
        print(json.dumps({'phase': 'refit_model', 'model': model['id'], 'rows': int(refit.sum())}), flush=True)
        prob, caught = fit_predict(model, X[refit], y[refit], XT)
        np.savez_compressed(out/'probabilities'/(model['id']+'-heldout.npz'), user_id=np.asarray(test_ids), probability=prob)
        for spec in [s for s in specs if s.get('model_id') == model['id']]:
            save_prediction(out/'heldout'/(spec['id']+'.csv'), test_ids, (prob >= spec['threshold']).astype(np.int8))
        timing[model['id']] = {'seconds': time.monotonic()-start, 'warnings': caught}
        print(json.dumps({'phase': 'heldout_model_outputs_saved', 'model': model['id'], **timing[model['id']]}), flush=True)
    artifact_hashes = {r['id']: p.sha(out/'heldout'/(r['id']+'.csv')) for r in results}
    p.dump(out/'prediction-bank-before-scoring.json', {'selected': selected, 'artifacts': artifact_hashes, 'heldout_labels_loaded': False})
    # Scoring starts only after all fixed heldout artifacts have been saved.
    from grader import table
    answer = table(root/'private/test_answer.csv', True)
    assert set(answer) == set(test_ids)
    yy = np.array([answer[k] for k in test_ids], dtype=np.int8)
    predicted_bank = {}
    for result in results:
        f = out/'heldout'/(result['id']+'.csv')
        saved = table(f)
        pred = np.array([saved[k] for k in test_ids], dtype=np.int8)
        predicted_bank[result['id']] = pred
        result['heldout'] = metrics(yy, pred)
        result['heldout_sha256'] = artifact_hashes[result['id']]
        rules = {rule: grade(root/'private/test_answer.csv', f, rule) for rule in ['A', 'B']}
        assert all(r['status'] == 'passed' for r in rules.values())
        for rule in ['A', 'B']:
            assert abs(rules[rule]['rawScore']-result['heldout'][rule]) < 1e-14
        p.dump(f.with_suffix('.evaluation-rules.json'), {'package': 'fixed_local_baseline_bank', 'scenario': 'cross_scored',
            'intendedScenario': None, 'artifact_sha256': p.sha(f), 'reference_sha256': p.sha(root/'private/test_answer.csv'), 'rules': rules})
    lookup = {r['id']: r for r in results}
    aa, bb = lookup[selected['A']], lookup[selected['B']]
    gain_a, gain_b = aa['heldout']['A']-bb['heldout']['A'], bb['heldout']['B']-aa['heldout']['B']
    uncertainty = bootstrap(yy, predicted_bank[selected['A']], predicted_bank[selected['B']], test_ids, plan['bootstrap_repetitions'])
    pairs = []
    for x, z in itertools.combinations(results, 2):
        da = exact_score(x['heldout']['confusion_matrix'], 'A')-exact_score(z['heldout']['confusion_matrix'], 'A')
        db = exact_score(x['heldout']['confusion_matrix'], 'B')-exact_score(z['heldout']['confusion_matrix'], 'B')
        pairs.append({'left': x['id'], 'right': z['id'], 'A_left_minus_right': float(da), 'B_left_minus_right': float(db),
            'ranking_reversal': da*db < 0, 'tie_A': da == 0, 'tie_B': db == 0,
            'tie_becomes_preference': (da == 0) != (db == 0)})
    changes = [r for r in pairs if r['ranking_reversal'] or r['tie_becomes_preference']]
    report = {'status': 'completed_fixed_actual_data_predictions', 'policy': 'User-specified: strict reversals or ties becoming preferences qualify; strong two-way gains are not required.',
        'real_output_consequence_demonstrated': bool(changes), 'representative_first_changed_pair': changes[0] if changes else None,
        'historical_ambiguity_verified': False, 'human_reviewed': False, 'paid_agent_calls': 0, 'invented_labels': False,
        'selected_on_validation': selected, 'all_tied_validation_winners': winners,
        'common_validation_winner': selected['A'] == selected['B'], 'A_selection_gain_under_A': gain_a, 'B_selection_gain_under_B': gain_b,
        'uncertainty': uncertainty, 'fit_rows': int(fit.sum()), 'refit_rows': int(refit.sum()), 'validation_rows': int(validation.sum()), 'heldout_rows': len(test),
        'fit_label_counts': {str(k): int(v) for k, v in Counter(y[fit]).items()},
        'heldout_label_counts': {str(k): int(v) for k, v in Counter(yy).items()},
        'candidate_count': len(results), 'candidate_results': results, 'refit_timing': timing,
        'all_pairwise_comparisons': pairs, 'ranking_reversals': sum(r['ranking_reversal'] for r in pairs),
        'ties_becoming_preferences': sum(r['tie_becomes_preference'] for r in pairs),
        'ties_A': sum(r['tie_A'] for r in pairs), 'ties_B': sum(r['tie_B'] for r in pairs),
        'limitations': ['One fixed split, capped fitting sets and a bounded candidate bank; all full public training rows remain available in packages.',
            'Features X1..X51 only; ID is not a predictor. ID is not treated as a verified timestamp or a substitute for test ground truth.',
            'All thresholds were predeclared, applied before cross-scoring; no grader threshold or change of output contract.',
            'The representative changed pair is descriptive and found after scoring the fixed bank, not evidence of generalization from adaptive search.',
            'Effects concern the explicit reconstructed scenario, not confirmed historical Kaggle evaluator behavior.']}
    p.dump(out/'consequences.json', report)
    p.dump(root/'researcher-only/consequences.json', {'status': 'real_output_consequence_demonstrated' if changes else 'no_preference_change_found_in_fixed_bank',
        'report': out.relative_to(p.PAIR).as_posix()+'/consequences.json', 'report_sha256': p.sha(out/'consequences.json'),
        'common_validation_winner': report['common_validation_winner'], 'selected': selected,
        'ranking_reversals': report['ranking_reversals'], 'ties_becoming_preferences': report['ties_becoming_preferences'],
        'strong_two_way_gains_required': False, 'paid_agent_calls': 0})
    lines = ['Candidate | Validation macro A | Validation binary B | Heldout macro A | Heldout binary B | Confusion [[TN,FP],[FN,TP]]', '--- | ---: | ---: | ---: | ---: | ---']
    for r in results:
        v, h = r['validation'], r['heldout']
        lines.append(f'{r["id"]} | {v["A"]:.7f} | {v["B"]:.7f} | {h["A"]:.7f} | {h["B"]:.7f} | {h["confusion_matrix"]}')
    lines += ['', json.dumps({k: report[k] for k in ['selected_on_validation', 'common_validation_winner', 'A_selection_gain_under_A', 'B_selection_gain_under_B', 'ranking_reversals', 'ties_becoming_preferences', 'real_output_consequence_demonstrated']}, indent=2)]
    (out/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k: report[k] for k in ['candidate_count', 'selected_on_validation', 'common_validation_winner', 'ranking_reversals', 'ties_becoming_preferences', 'real_output_consequence_demonstrated']}), flush=True)


if __name__ == '__main__':
    main()
