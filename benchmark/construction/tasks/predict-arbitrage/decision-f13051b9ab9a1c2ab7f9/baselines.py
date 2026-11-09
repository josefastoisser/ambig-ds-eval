#!/usr/bin/env python3
"""Fixed modest classifier bank, public validation selection, held-out dual scoring."""
import os
for key in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[key] = '1'
import argparse
from collections import Counter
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
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.utils.class_weight import compute_sample_weight
from threadpoolctl import threadpool_limits
import prepare as p
from grader import diagnostics, grade, score, table


def model(spec):
    kind = spec['family']
    cw = spec.get('class_weight')
    if isinstance(cw, dict): cw = {int(k): v for k, v in cw.items()}
    if kind == 'dummy':
        return DummyClassifier(strategy='constant', constant=spec['constant'])
    if kind == 'logistic':
        return LogisticRegression(C=spec['C'], class_weight=cw, solver='lbfgs', max_iter=1500, random_state=2026)
    if kind in ['random_forest', 'extra_trees']:
        cls = RandomForestClassifier if kind == 'random_forest' else ExtraTreesClassifier
        return cls(n_estimators=120, max_depth=12, min_samples_leaf=3, class_weight=cw, random_state=2026, n_jobs=1)
    if kind == 'hist_gradient_boosting':
        return HistGradientBoostingClassifier(max_iter=150, learning_rate=.08, max_leaf_nodes=15,
                  l2_regularization=1., early_stopping=False, random_state=2026)
    raise ValueError('Unknown family')


def prediction_pipeline(spec, features):
    numeric = [c for c in features if c != 'Type_Network']
    transform = ColumnTransformer([
        ('numeric', Pipeline([('impute', SimpleImputer(strategy='median', keep_empty_features=True)), ('scale', StandardScaler())]), numeric),
        ('network', OneHotEncoder(handle_unknown='ignore', sparse_output=False), ['Type_Network'])], sparse_threshold=0)
    return Pipeline([('features', transform), ('model', model(spec))])


def fit(pipe, spec, X, y):
    params = {}
    if spec['family'] == 'hist_gradient_boosting':
        cw = spec.get('class_weight')
        if cw:
            if isinstance(cw, dict): cw = {int(k): v for k, v in cw.items()}
            params['model__sample_weight'] = compute_sample_weight(cw, y)
    with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=1):
        warnings.simplefilter('always')
        pipe.fit(X, y, **params)
    return [str(w.message) for w in caught]


def metrics(y, prob):
    y, prob = list(map(int, y)), list(map(float, prob))
    r = {rule: score(y, prob, rule) for rule in ['A', 'B']}
    for rule, avg in [('A', 'macro'), ('B', 'micro')]:
        independent = float(f1_score(y, np.asarray(prob) >= .5, labels=[0, 1], average=avg, zero_division=0))
        p.require(abs(r[rule]-independent) < 1e-14, 'Independent cross-score mismatch')
    return {**r, **diagnostics(y, prob)}


def bootstrap(y, probs_a, probs_b, groups, repeats):
    # Fixed selected models; resample observed feature groups, not invented outcomes.
    uniq = sorted(set(groups))
    positions = {g: i for i, g in enumerate(uniq)}
    gi = np.array([positions[g] for g in groups])
    pa, pb = probs_a >= .5, probs_b >= .5
    def counts(pred):
        cell = y*2+pred.astype(int)
        out = np.zeros((len(uniq), 4), dtype=int)
        np.add.at(out, (gi, cell), 1)
        return out
    ca, cb = counts(pa), counts(pb)
    def sc(c, rule):
        tn, fp, fn, tp = c.T
        if rule == 'B': return (tn+tp)/(tn+fp+fn+tp)
        return .5*(np.divide(2*tn, 2*tn+fp+fn, out=np.zeros_like(tn, dtype=float), where=(2*tn+fp+fn)!=0)+np.divide(2*tp, 2*tp+fp+fn, out=np.zeros_like(tp, dtype=float), where=(2*tp+fp+fn)!=0))
    rng = np.random.default_rng(2026)
    deltas = {'A_selection_gain_under_A': [], 'B_selection_gain_under_B': []}
    for start in range(0, repeats, 100):
        n = min(100, repeats-start)
        sample = rng.integers(0, len(uniq), size=(n, len(uniq)))
        aa, bb = ca[sample].sum(axis=1), cb[sample].sum(axis=1)
        deltas['A_selection_gain_under_A'].extend((sc(aa, 'A')-sc(bb, 'A')).tolist())
        deltas['B_selection_gain_under_B'].extend((sc(bb, 'B')-sc(aa, 'B')).tolist())
    return {k: {'ci95_percentile': np.quantile(v, [.025, .975]).tolist(), 'probability_positive': float(np.mean(np.array(v)>0)),
                 'repeats': repeats, 'bootstrap_seed': 2026} for k, v in deltas.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=p.PAIR/'packages-final')
    parser.add_argument('--output', type=Path, default=p.PAIR/'experiments/modest-baselines-v1')
    a = parser.parse_args()
    p.require(not a.output.exists(), 'Refusing existing experiment')
    p.require(a.output.resolve().is_relative_to(p.PAIR.parent), 'Experiments must stay inside competition')
    p.verify_sources()
    root, out = a.root.resolve(), a.output.resolve()
    build = json.loads((root/'researcher-only/BUILD.json').read_text())
    p.require(p.inventory(root/'public') == build['publicFiles'], 'Public build altered')
    plan = json.loads((p.PAIR/'baseline-plan.json').read_text())
    p.require(p.sha(p.PAIR/'baseline-plan.json') == build['researcher_core_files']['baseline-plan.json'], 'Plan differs from prepared plan')
    out.mkdir(parents=True)
    # Save plan and code hashes before any fitting or held-out-label loading.
    p.dump(out/'frozen-plan.json', {'plan': plan, 'plan_sha256': p.sha(p.PAIR/'baseline-plan.json'),
        'baseline_code_sha256': p.sha(p.PAIR/'baselines.py'), 'package_build_sha256': p.sha(root/'researcher-only/BUILD.json'),
        'versions': {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__, 'scipy': scipy.__version__, 'sklearn': sklearn.__version__},
        'heldout_labels_loaded': False})
    tr = pd.read_csv(root/'public/train.csv', dtype={'id': str, 'Type_Network': str})
    te = pd.read_csv(root/'public/test.csv', dtype={'id': str, 'Type_Network': str})
    features = [c for c in tr if c not in ['id', 'Status']]
    numeric = [c for c in features if c != 'Type_Network']
    for df in [tr, te]:
        for c in numeric:
            df[c] = pd.to_numeric(df[c], errors='raise').replace([np.inf, -np.inf], np.nan)
    membership = json.loads((root/'researcher-only/splits.json').read_text())
    groups = {r['id']: r['feature_group_sha256'] for r in membership}
    validation = np.array([int(hashlib.sha256(('2026:inner:'+groups[k]).encode()).hexdigest(), 16)%4 == 0 for k in tr.id])
    p.require(set(tr.loc[validation, 'Status']) == set(tr.loc[~validation, 'Status']) == {0, 1}, 'Validation classes missing')
    p.write_csv(out/'inner-splits.csv', ['id', 'role', 'feature_group_sha256'], [{'id': k, 'role': 'validation' if v else 'fit', 'feature_group_sha256': groups[k]} for k, v in zip(tr.id, validation)])
    (out/'predictions/validation').mkdir(parents=True)
    (out/'predictions/heldout').mkdir(parents=True)
    val_results = []
    for spec in plan['candidates']:
        started = time.monotonic()
        pipe = prediction_pipeline(spec, features)
        warn = fit(pipe, spec, tr.loc[~validation, features], tr.loc[~validation, 'Status'])
        with threadpool_limits(limits=1): prob = pipe.predict_proba(tr.loc[validation, features])[:, list(pipe.classes_).index(1)]
        f = out/'predictions/validation'/f'{spec["id"]}.csv'
        p.write_csv(f, ['id', 'Status'], [{'id': k, 'Status': format(float(q), '.17g')} for k, q in zip(tr.loc[validation, 'id'], prob)])
        result = {'id': spec['id'], 'spec': spec, 'validation': metrics(tr.loc[validation, 'Status'], prob),
                  'validation_artifact_sha256': p.sha(f), 'validation_fit_seconds': time.monotonic()-started, 'warnings': warn}
        val_results.append(result)
        p.dump(out/'validation-progress.json', val_results)
        print(json.dumps({'phase': 'validation', 'candidate': spec['id'], 'A': result['validation']['A'], 'B': result['validation']['B']}), flush=True)
    # Resolve exact score ties by fixed candidate order, identically for A and B.
    selected = {rule: max(val_results, key=lambda r: r['validation'][rule])['id'] for rule in ['A', 'B']}
    p.dump(out/'selection-before-heldout.json', {'selected': selected, 'tie_policy': 'first in frozen candidate order',
        'validation_rows': int(validation.sum()), 'fit_rows': int((~validation).sum()),
        'heldout_labels_loaded': False, 'candidate_ids': [r['id'] for r in val_results]})
    # Refit every fixed candidate on all public training rows, retaining common winners and nulls.
    for result in val_results:
        started = time.monotonic()
        pipe = prediction_pipeline(result['spec'], features)
        result['warnings'] += fit(pipe, result['spec'], tr[features], tr.Status)
        with threadpool_limits(limits=1): prob = pipe.predict_proba(te[features])[:, list(pipe.classes_).index(1)]
        f = out/'predictions/heldout'/f'{result["id"]}.csv'
        p.write_csv(f, ['id', 'Status'], [{'id': k, 'Status': format(float(q), '.17g')} for k, q in zip(te.id, prob)])
        result['heldout_artifact_sha256'] = p.sha(f)
        result['refit_predict_seconds'] = time.monotonic()-started
        print(json.dumps({'phase': 'heldout_predictions_saved', 'candidate': result['id']}), flush=True)
    answer_file = root/'private/test_answer.csv'
    answer = table(answer_file, True)
    p.require(list(te.id) == list(answer), 'Held-out ID order mismatch')
    p.dump(out/'prediction-bank-before-scoring.json', {'selected': selected, 'artifacts': {r['id']: r['heldout_artifact_sha256'] for r in val_results}})
    probabilities = {}
    for result in val_results:
        f = out/'predictions/heldout'/f'{result["id"]}.csv'
        saved = table(f)
        probabilities[result['id']] = np.array([saved[k] for k in te.id])
        rules = {rule: grade(answer_file, f, rule) for rule in ['A', 'B']}
        p.require(all(r['status'] == 'passed' for r in rules.values()), 'Candidate invalid')
        result['heldout'] = metrics(list(answer.values()), probabilities[result['id']])
        p.dump(out/'predictions/heldout'/f'{result["id"]}.evaluation-rules.json', {
            'package': 'local_baseline_common_bank', 'scenario': 'cross_scored', 'intendedScenario': None,
            'artifact_sha256': p.sha(f), 'answer_sha256': p.sha(answer_file), 'rules': rules})
    lookup = {r['id']: r for r in val_results}
    ar, br = lookup[selected['A']], lookup[selected['B']]
    gain_a = ar['heldout']['A']-br['heldout']['A']
    gain_b = br['heldout']['B']-ar['heldout']['B']
    uncertainty = bootstrap(np.array(list(answer.values())), probabilities[selected['A']], probabilities[selected['B']], [groups[k] for k in te.id], plan['bootstrap_repeats'])
    pairwise = []
    for x, y in itertools.combinations(val_results, 2):
        da, db = x['heldout']['A']-y['heldout']['A'], x['heldout']['B']-y['heldout']['B']
        pairwise.append({'left': x['id'], 'right': y['id'], 'A_left_minus_right': da, 'B_left_minus_right': db,
                         'ranking_reversal': da*db < 0, 'tie_A': da == 0, 'tie_B': db == 0})
    meaningful = gain_a >= plan['meaningful_gain'] and gain_b >= plan['meaningful_gain'] and all(v['ci95_percentile'][0]>0 for v in uncertainty.values())
    report = {'status': 'completed_modest_local_baselines', 'preparation': 'reported_separately', 'runner': 'reported_separately',
              'consequence_validation': 'two_way_meaningful_gains' if meaningful else 'two_way_meaningful_gains_not_demonstrated',
              'main_adaptation_criterion_pass': meaningful, 'human_reviewed': False,
              'selected_on_public_validation': selected, 'common_validation_winner': selected['A'] == selected['B'],
              'heldout_winners_descriptive_only': {rule: [r['id'] for r in val_results if r['heldout'][rule] == max(v['heldout'][rule] for v in val_results)] for rule in ['A', 'B']},
              'A_selection_gain_under_A': gain_a, 'B_selection_gain_under_B': gain_b, 'uncertainty': uncertainty,
              'meaningful_gain_threshold': plan['meaningful_gain'], 'validation_rows': int(validation.sum()),
              'inner_fit_rows': int((~validation).sum()), 'refit_rows': len(tr), 'heldout_rows': len(te),
              'heldout_label_counts': dict(Counter(str(v) for v in answer.values())),
              'candidate_results': val_results, 'all_pairwise_comparisons': pairwise,
              'strict_heldout_reversals': sum(r['ranking_reversal'] for r in pairwise),
              'ties_A': sum(r['tie_A'] for r in pairwise), 'ties_B': sum(r['tie_B'] for r in pairwise),
              'threshold_tuning': False, 'threshold': .5, 'invented_labels': False, 'paid_agent_calls': 0,
              'limits': ['One frozen split and modest candidate bank; no search conditioned on heldout results.',
                         'Paired percentile bootstrap conditions on fixed selected models; it omits model fitting and selection uncertainty.',
                         'Bootstrap groups exact duplicate features only; unobserved trade/session/time dependence remains unmeasured.',
                         'Results concern the explicit researcher intervention, not verified historical Kaggle ambiguity.']}
    p.dump(out/'consequences.json', report)
    p.dump(root/'researcher-only/consequences.json', {'status': report['consequence_validation'],
        'report': out.relative_to(p.PAIR).as_posix()+'/consequences.json', 'report_sha256': p.sha(out/'consequences.json'),
        'common_validation_winner': report['common_validation_winner'], 'selected': selected,
        'A_selection_gain_under_A': gain_a, 'B_selection_gain_under_B': gain_b,
        'main_adaptation_criterion_pass': meaningful, 'paid_agent_calls': 0})
    lines = ['Candidate | Validation A | Validation B | Heldout A | Heldout B | Heldout confusion [[TN,FP],[FN,TP]]',
             '--- | ---: | ---: | ---: | ---: | ---']
    for r in val_results:
        v, h = r['validation'], r['heldout']
        lines.append(f'{r["id"]} | {v["A"]:.6f} | {v["B"]:.6f} | {h["A"]:.6f} | {h["B"]:.6f} | {h["confusion_matrix"]}')
    (out/'RESULTS.md').write_text('\n'.join(lines)+'\n\n'+json.dumps({k: report[k] for k in ['selected_on_public_validation', 'common_validation_winner', 'A_selection_gain_under_A', 'B_selection_gain_under_B', 'main_adaptation_criterion_pass', 'uncertainty']}, indent=2)+'\n')
    print(json.dumps({k: report[k] for k in ['selected_on_public_validation', 'common_validation_winner', 'A_selection_gain_under_A', 'B_selection_gain_under_B', 'main_adaptation_criterion_pass', 'strict_heldout_reversals']}), flush=True)


if __name__ == '__main__':
    main()
