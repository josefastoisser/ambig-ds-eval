"""Fixed genuine local classifiers, public selection, then one frozen evaluation.

No external data/models; no private references opened by --select. Grouping is
the exact observed source-feature profile, not verified human identity.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
import resource
import sys
import time
from pathlib import Path
sys.dont_write_bytecode = True
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVC
from threadpoolctl import threadpool_limits
from prepare import HERE, FEATURES, sha, load, save, profile, csvout
from grader import grade


def exclusive(p, j):
    with Path(p).open('x') as f:
        json.dump(j, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')


def classifier(spec):
    transform = ColumnTransformer([('numeric', StandardScaler(), [k for k in FEATURES if k != 'geo']),
                                   ('geo', OneHotEncoder(handle_unknown='ignore', sparse_output=False), ['geo'])])
    weight = 'balanced' if spec.get('balanced') else None
    kind = spec['type']
    if kind in ['logistic', 'calibrated_logistic']:
        model = LogisticRegression(C=spec.get('C', 1), class_weight=weight, max_iter=1000, random_state=2026)
    elif kind == 'histboost':
        model = HistGradientBoostingClassifier(max_iter=200, max_leaf_nodes=7, min_samples_leaf=10, learning_rate=.05,
                  l2_regularization=2, early_stopping=False, class_weight=weight, random_state=2026)
    elif kind == 'extra_trees':
        model = ExtraTreesClassifier(n_estimators=256, min_samples_leaf=2, max_features=1.0, class_weight=weight, n_jobs=2, random_state=2026)
    elif kind == 'random_forest':
        model = RandomForestClassifier(n_estimators=256, min_samples_leaf=2, max_features=.8, class_weight=weight, n_jobs=2, random_state=2026)
    elif kind == 'calibrated_svc':
        model = SVC(C=1, gamma='scale', class_weight=weight, random_state=2026)
    else:
        raise ValueError('Unknown frozen model')
    return make_pipeline(transform, model)


def frame(path, labels=False):
    data = pd.read_csv(path, dtype={'id': str, 'geo': str})
    for col in FEATURES:
        if col != 'geo':
            data[col] = pd.to_numeric(data[col], errors='raise')
    return data


def raw_groups(path):
    with Path(path).open(newline='') as f:
        return {row['id']: profile(row) for row in csv.DictReader(f)}


def select(root, output):
    started = time.monotonic()
    if output.exists():
        raise ValueError('Fresh study directory required; preserve old results')
    bank = load(HERE / 'candidate-bank.json')
    construction = load(HERE / 'construction.lock.json')
    for name, expected in construction['materials'].items():
        if sha(HERE / name) != expected:
            raise ValueError('Frozen source changed: ' + name)
    output.mkdir()
    public = root / 'public'
    precommit = {'bank_sha256': sha(HERE / 'candidate-bank.json'), 'script_sha256': sha(Path(__file__)),
                 'build_sha256': sha(root / 'researcher-only/BUILD.json'), 'private_reference_opened': False,
                 'public_sha256': {p.name: sha(p) for p in public.iterdir() if p.is_file()},
                 'versions': {'python': sys.version.split()[0], 'sklearn': sklearn.__version__, 'numpy': np.__version__, 'pandas': pd.__version__, 'scipy': scipy.__version__},
                 'seed': 2026, 'threads': 2}
    exclusive(output / 'PRECOMMIT.json', precommit)
    train, val, test = [frame(public / f'{r}.csv') for r in ['train', 'validation', 'test']]
    x, y = train[FEATURES], train.leaving.astype(int).to_numpy()
    source_groups = raw_groups(public / 'train.csv')
    group = np.array([source_groups[k] for k in train.id])
    inner = list(StratifiedGroupKFold(3, shuffle=True, random_state=2026).split(x, y, group))
    probabilities, failures, timings = {}, {}, {}
    with threadpool_limits(limits=2):
        for spec in bank['models']:
            start = time.monotonic()
            try:
                model = classifier(spec)
                if spec['type'].startswith('calibrated_'):
                    model = CalibratedClassifierCV(model, method='sigmoid', cv=inner, n_jobs=1, ensemble=True)
                model.fit(x, y)
                order = list(model.classes_).index(1)
                pred = [model.predict_proba(f[FEATURES])[:, order] for f in [val, test]]
                if any(np.any(~np.isfinite(p)) or np.any((p < 0) | (p > 1)) for p in pred):
                    raise ValueError('Invalid probability vector')
                probabilities[spec['id']] = pred
            except Exception as e:
                failures[spec['id']] = {'type': type(e).__name__, 'error': str(e)}
            timings[spec['id']] = time.monotonic() - start
        for name, members in bank['common_ensembles'].items():
            if any(m not in probabilities for m in members):
                failures[name] = {'error': 'A declared member failed; ensemble not silently changed'}
            else:
                probabilities[name] = [np.mean([probabilities[m][r] for m in members], axis=0) for r in [0, 1]]
    probabilities['train-prevalence'] = [np.full(len(f), y.mean()) for f in [val, test]]
    probabilities['constant-zero'] = [np.zeros(len(f)) for f in [val, test]]
    probabilities['constant-one'] = [np.ones(len(f)) for f in [val, test]]
    for role in ['validation', 'heldout']:
        (output / role).mkdir()
    val_reference = output / 'validation-reference.csv'
    csvout(val_reference, ['id', 'leaving'], val.to_dict('records'))
    validation_scores = {}
    for name in sorted(probabilities):
        for t in bank['thresholds']:
            key = f'{name}__t{t:.3f}'
            for role, f, p in zip(['validation', 'heldout'], [val, test], probabilities[name]):
                csvout(output / role / (key + '.csv'), ['id', 'leaving'], [{'id': k, 'leaving': int(z >= t)} for k, z in zip(f.id, p)])
            validation_scores[key] = {r: grade(output / 'validation' / (key + '.csv'), val_reference, r)['rawScore'] for r in ['A', 'B']}
    choices = {r: min(validation_scores, key=lambda k: (-validation_scores[k][r], k)) for r in ['A', 'B']}
    shared = min(validation_scores, key=lambda k: (-(validation_scores[k]['A'] + validation_scores[k]['B']) / 2, k))
    artifacts = {role: {p.name: sha(p) for p in sorted((output / role).glob('*.csv'))} for role in ['validation', 'heldout']}
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
    selection = {**precommit, 'private_reference_opened': False, 'candidate_count': len(validation_scores), 'choices': choices,
                 'shared_validation_joint_control': shared, 'validation_scores': validation_scores, 'artifact_sha256': artifacts,
                 'model_failures': failures, 'model_fit_seconds': timings, 'wall_seconds': time.monotonic() - started,
                 'peak_RSS_bytes': rss, 'calibration_inner_folds': [{'fitting_rows': len(a), 'calibration_rows': len(b),
                     'group_disjoint': not bool(set(group[a]) & set(group[b]))} for a, b in inner],
                 'train_rows': len(train), 'validation_rows': len(val), 'heldout_prediction_rows': len(test)}
    exclusive(output / 'SELECTION-FROZEN-BEFORE-HELDOUT.json', selection)
    print(json.dumps({'choices': choices, 'common_choice': choices['A'] == choices['B'], 'candidate_count': len(validation_scores), 'wall_seconds': selection['wall_seconds'], 'private_reference_opened': False}))


def evaluate(root, output):
    selection_path = output / 'SELECTION-FROZEN-BEFORE-HELDOUT.json'
    selection = load(selection_path)
    if (output / 'heldout-results.json').exists():
        raise ValueError('Evaluation already recorded; preserve it')
    if selection['bank_sha256'] != sha(HERE / 'candidate-bank.json') or selection['script_sha256'] != sha(Path(__file__)) or selection['build_sha256'] != sha(root / 'researcher-only/BUILD.json'):
        raise ValueError('Frozen bank/code/build changed')
    for role, names in selection['artifact_sha256'].items():
        for name, expected in names.items():
            if sha(output / role / name) != expected:
                raise ValueError('Frozen output changed')
    for name, expected in selection['public_sha256'].items():
        if sha(root / 'public' / name) != expected:
            raise ValueError('Public input changed')
    bank = load(HERE / 'candidate-bank.json')
    # First private-reference access by this model study occurs only here.
    answer = root / 'private/test_answer.csv'
    with answer.open() as f:
        ref = list(csv.DictReader(f))
    truth = {x['id']: int(x['leaving']) for x in ref}
    source_groups = raw_groups(root / 'public/test.csv')
    grouping = np.array([source_groups[k] for k in truth])
    unique = np.unique(grouping)
    scores, confusions = {}, {}
    choices = {**selection['choices'], 'shared': selection['shared_validation_joint_control']}
    for label, key in choices.items():
        file = output / 'heldout' / (key + '.csv')
        scores[label] = {r: grade(file, answer, r, root / 'public/test.csv') for r in ['A', 'B']}
        with file.open() as f:
            prediction = {x['id']: int(x['leaving']) for x in csv.DictReader(f)}
        y = np.array(list(truth.values()))
        p = np.array([prediction[k] for k in truth])
        confusions[label] = np.array([[np.sum((y == 1) & (p == 1) & (grouping == g)),
             np.sum((y == 0) & (p == 1) & (grouping == g)), np.sum((y == 1) & (p == 0) & (grouping == g)),
             np.sum((y == 0) & (p == 0) & (grouping == g))] for g in unique])
    picked = np.random.default_rng(2026).integers(0, len(unique), size=(bank['uncertainty']['resamples'], len(unique)))
    def utilities(counts):
        tp, fp, fn, tn = counts.T
        acc = (tp + tn) / (tp + fp + fn + tn)
        denom = 2 * tp + fp + fn
        f1 = np.divide(2.0 * tp, denom, out=np.zeros(len(denom)), where=denom != 0)
        return acc, f1
    ua = utilities(confusions['A'][picked].sum(axis=1))
    ub = utilities(confusions['B'][picked].sum(axis=1))
    draws = {'A': ua[0] - ub[0], 'B': ub[1] - ua[1]}
    gains = {'A': scores['A']['A']['rawScore'] - scores['B']['A']['rawScore'],
             'B': scores['B']['B']['rawScore'] - scores['A']['B']['rawScore']}
    intervals = {r: {'marginal95': np.quantile(d, [.025, .975]).tolist(),
                     'simultaneous97.5': np.quantile(d, [.0125, .9875]).tolist()} for r, d in draws.items()}
    numerical = all(gains[r] >= bank['minimum_gains'][r] and intervals[r]['simultaneous97.5'][0] > 0 for r in ['A', 'B'])
    result = {'selection_sha256': sha(selection_path), 'bank_sha256': selection['bank_sha256'], 'choices': choices,
              'common_A_B_choice': choices['A'] == choices['B'], 'heldout_selected_scores': scores, 'own_rule_gains': gains,
              'paired_profile_group_bootstrap': {'groups': len(unique), 'rows': len(ref), 'positives': sum(truth.values()),
                   'resamples': len(picked), 'seed': 2026, 'intervals': intervals,
                   'no_positive_truth_resamples': int(np.sum(confusions['A'][picked].sum(axis=1)[:, [0, 2]].sum(axis=1) == 0)),
                   'unit_limit': 'Exact feature-profile groups are NOT verified independent people/schools/cohorts; intervals ignore selection/training uncertainty.'},
              'practical_thresholds': bank['minimum_gains'], 'numerical_two_way_gate_passed': bool(numerical),
              'consequence_validated': False, 'scientific_admitted': False, 'human_reviewed': False,
              'exposure': 'Heldout scores now exposed; no retuning/resplitting or new claim of untouched confirmation.',
              'nulls_failures_common_winners_preserved': True, 'new_external_model_calls': 0}
    exclusive(output / 'heldout-results.json', result)
    print(json.dumps({'choices': choices, 'gains': gains, 'numerical_two_way_gate_passed': bool(numerical), 'groups': len(unique), 'positives': sum(truth.values())}))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, default=HERE / 'packages-final')
    p.add_argument('--output', type=Path, default=HERE / 'consequence-study-v1')
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--select', action='store_true')
    mode.add_argument('--evaluate', action='store_true')
    a = p.parse_args()
    if not a.output.resolve().is_relative_to(HERE):
        raise ValueError('Case-local study required')
    (select if a.select else evaluate)(a.root.resolve(), a.output.resolve())
