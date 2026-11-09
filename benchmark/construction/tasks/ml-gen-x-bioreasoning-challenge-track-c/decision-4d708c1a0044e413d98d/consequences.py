#!/usr/bin/env python3
"""Exploratory fixed-bank coverage consequences, using cheap local models only."""
import os
for key in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[key] = '2'
import argparse
from collections import Counter
import difflib
import json
from pathlib import Path
import platform
import re
import resource
import sys
import time

sys.dont_write_bytecode = True
import numpy as np
import scipy
from scipy import sparse
import sklearn
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.feature_extraction import FeatureHasher
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler, normalize
from sklearn.metrics import roc_auc_score
from threadpoolctl import threadpool_limits
from case_utils import HERE, sha, save, read_csv, write_csv, inventory, SUBMISSION
from grader import components, ConstructionError

PLAN = {
 'scope': 'bounded_coverage_reconstruction', 'seed': 2026,
 'features': ['gene_char', 'pert_char', 'additive', 'interactions', 'structure'],
 'C': [.1, 1, 10], 'class_weights': [None, 'balanced'],
 'char_features': 'Separate gene/pert TF-IDF character 2..4-grams, min_df=1, sublinear_tf; fit train only',
 'interaction_features': 'Nonnegative hashed cross-products of gene and perturbation character 2-grams and 2/3/4-letter prefixes, 16384 bins; no id/cohort features',
 'structure_features': 'Symbol lengths, digit and letter proportions, equality, common-prefix length, sequence similarity; descriptive, not pathway annotations',
 'extra_trees': {'trees': 200, 'min_samples_leaf': [5, 20, 50], 'class_weight': 'balanced'},
 'nearest_neighbors': {'k': [5, 25, 100], 'metric': 'cosine', 'weights': 'distance', 'representation': 'additive'},
 'common_hybrid': 'Equal probability average: additive C=1 unweighted, interactions C=1 unweighted, structure C=1 unweighted, ExtraTrees leaf20, cosine KNN k25',
 'constant_priors': 'Training class prior and uniform probabilities; no cohort-dependent priors',
 'mechanistic_prediction_availability': 'Saved repository outputs cover only the original unlabeled test, with zero IDs overlapping this held-out source-training reconstruction. No eligible fixed mechanistic predictions or offline pathway annotations recovered; none fabricated.',
 'fit_policy': 'Train C0 only; no validation refit; hyperparameters selected using public V cohorts only; no test tuning',
 'selection_A': 'Maximize score on C2 (V2); candidate-name tie break',
 'selection_B': 'Maximize score on pooled C1+C2 (V1+V2); candidate-name tie break',
 'selection_common': 'Maximize minimum of individual C1 and C2 scores; candidate-name tie break',
 'holdout_policy': 'Persist plan, all predictions, public-validation selections and hashes before opening test labels; score once without adaptive changes',
 'uncertainty': {'method': 'Two-axis pigeonhole cluster bootstrap: independently resample observed gene and perturbation identities within each fixed test cohort; row weight = product of cluster multiplicities',
                 'replicates': 3000, 'seed': 2027, 'interval': 'Paired percentile 95%, selections fixed; skip resamples lacking component class support',
                 'limitation': 'Only two frozen test cohorts; does not estimate between-population generalization or model/selection uncertainty'},
 'meaningful_gain': {'minimum_absolute_gain_each_rule': .01, 'both_ci_lower_bounds_positive': True},
 'predictions_are': 'Supervised symbol-feature baselines, not validated biological mechanism models',
 'prior_exposure': 'Exploratory: source labels already public/inspected before cohort construction; no untouched confirmatory claim'
}


def symbolic_features(rows):
    numeric, interactions = [], []
    def tokens(symbol):
        s = symbol.lower()
        return sorted({s[:k] for k in [2, 3, 4]} | {s[i:i+2] for i in range(len(s)-1)})
    for row in rows:
        p, g = row['pert'], row['gene']
        descriptors = []
        for symbol in [p, g]:
            n = max(1, len(symbol))
            descriptors += [len(symbol), sum(c.isdigit() for c in symbol)/n,
                            sum(c.isupper() for c in symbol)/n, len(set(symbol.lower()))/n,
                            len(re.match('[A-Za-z]*', symbol).group())/n]
        prefix = os.path.commonprefix([p.lower(), g.lower()])
        descriptors += [float(p == g), len(prefix), abs(len(p)-len(g)),
                        difflib.SequenceMatcher(None, p.lower(), g.lower(), autojunk=False).ratio()]
        numeric.append(descriptors)
        interactions.append({a+'|'+b: 1 for a in tokens(p) for b in tokens(g)})
    hashed = normalize(FeatureHasher(n_features=16384, input_type='dict', alternate_sign=False).transform(interactions))
    return np.array(numeric, dtype=float), hashed


def matrices(train, queries):
    gv = TfidfVectorizer(analyzer='char', ngram_range=(2, 4), min_df=1, sublinear_tf=True)
    pv = TfidfVectorizer(analyzer='char', ngram_range=(2, 4), min_df=1, sublinear_tf=True)
    g = gv.fit_transform([r['gene'] for r in train])
    p = pv.fit_transform([r['pert'] for r in train])
    n, h = symbolic_features(train)
    scaler = StandardScaler().fit(n)
    def assembled(g, p, n, h):
        numeric = sparse.csr_matrix(scaler.transform(n))
        additive = sparse.hstack([g, p], format='csr')
        return {'gene_char': g, 'pert_char': p, 'additive': additive,
                'interactions': sparse.hstack([g, p, h, numeric], format='csr'), 'structure': numeric}
    result = [assembled(g, p, n, h)]
    for rows in queries:
        n, h = symbolic_features(rows)
        result.append(assembled(gv.transform([r['gene'] for r in rows]), pv.transform([r['pert'] for r in rows]), n, h))
    return result


def probabilities(model, matrix):
    raw = model.predict_proba(matrix)
    # A common class order: none, up, down. Classifier internal order is lexical.
    return raw[:, [list(model.classes_).index(k) for k in ['none', 'up', 'down']]]


def score_rows(labels, predictions, weights=None):
    probs = [(float(p[1]), float(p[2])) for p in predictions]
    result = components(list(labels), probs, None if weights is None else list(weights))
    y = np.array(labels)
    p = np.array(probs)
    w = np.ones(len(y)) if weights is None else weights
    de = roc_auc_score(y != 'none', p.sum(axis=1), sample_weight=w)
    ix = y != 'none'; denom = p.sum(axis=1); denom[denom == 0] = 1
    dr = roc_auc_score(y[ix] == 'up', (p[:, 0]/denom)[ix], sample_weight=w[ix])
    assert abs(result['DE_AUROC']-de) < 1e-12 and abs(result['DIR_AUROC']-dr) < 1e-12
    return result


def scores_by_population(labels, predictions, rows):
    names = sorted({r['cohort'] for r in rows})
    scores = {co: score_rows(np.array(labels)[[r['cohort'] == co for r in rows]], predictions[[r['cohort'] == co for r in rows]]) for co in names}
    return {'A': scores[names[-1]], 'B': score_rows(labels, predictions), 'per_cohort': scores}


def bootstrap(labels, predictions, rows, selections):
    rng = np.random.default_rng(2027)
    cohorts = ['C3', 'C4']
    ix = {co: np.array([i for i, r in enumerate(rows) if r['cohort'] == co]) for co in cohorts}
    ids = {co: {axis: sorted({rows[i][axis] for i in ix[co]}) for axis in ['gene', 'pert']} for co in cohorts}
    draws, individual, skipped = [], {co: [] for co in cohorts}, 0
    pa, pb = predictions[selections['A']], predictions[selections['B']]
    labels = np.array(labels)
    for _ in range(3000):
        weights = np.zeros(len(rows))
        for co in cohorts:
            counts = {axis: Counter(rng.choice(names, len(names), replace=True)) for axis, names in ids[co].items()}
            for i in ix[co]:
                weights[i] = counts['gene'][rows[i]['gene']]*counts['pert'][rows[i]['pert']]
        try:
            scores = {}
            for key, pred in [('Aselected', pa), ('Bselected', pb)]:
                local = {}
                for co in cohorts:
                    indices = ix[co]
                    local[co] = components(labels[indices].tolist(), [(float(x[1]), float(x[2])) for x in pred[indices]], weights[indices].tolist())['score']
                local['pool'] = components(labels.tolist(), [(float(x[1]), float(x[2])) for x in pred], weights.tolist())['score']
                scores[key] = local
        except ConstructionError:
            skipped += 1
            continue
        a, b = scores['Aselected'], scores['Bselected']
        draws.append([a['C4']-b['C4'], b['pool']-a['pool']])
        for co in cohorts:
            individual[co].append(a[co]-b[co])
    if not draws:
        raise ValueError('No valid bootstrap resamples')
    bounds = np.quantile(draws, [.025, .975], axis=0)
    return {'method': PLAN['uncertainty']['method'], 'replicates_used': len(draws), 'undefined_resamples_skipped': skipped,
            'A_gain_ci95': bounds[:, 0].tolist(), 'B_gain_ci95': bounds[:, 1].tolist(),
            'individual_cohort_Aselected_minus_Bselected_ci95': {co: np.quantile(vals, [.025, .975]).tolist() for co, vals in individual.items()},
            'clusters': {co: {axis: len(names) for axis, names in v.items()} for co, v in ids.items()},
            'limitation': PLAN['uncertainty']['limitation']}


def run(root, out):
    started = time.monotonic()
    if out.exists():
        raise FileExistsError('Refusing existing consequence output: '+str(out))
    out.mkdir(parents=True)
    save(out/'candidate-plan.json', PLAN)
    public = root/'public'
    rows = {p: read_csv(public/(p+'.csv')) for p in ['train', 'validation', 'test']}
    y = np.array([r['label'] for r in rows['train']])
    yval = np.array([r['label'] for r in rows['validation']])
    fit, val, test = matrices(rows['train'], [rows['validation'], rows['test']])
    bank = {}
    with threadpool_limits(limits=2):
        for feature in PLAN['features']:
            for c in PLAN['C']:
                for weight in PLAN['class_weights']:
                    name = f'{feature}_C{c:g}_{weight or "unweighted"}'
                    model = LogisticRegression(C=c, class_weight=weight, solver='lbfgs', max_iter=2000, tol=1e-6, random_state=2026)
                    model.fit(fit[feature], y)
                    assert np.all(model.n_iter_ < 2000), name
                    bank[name] = (probabilities(model, val[feature]), probabilities(model, test[feature]))
            print('Fitted '+feature, flush=True)
        for leaf in PLAN['extra_trees']['min_samples_leaf']:
            model = ExtraTreesClassifier(n_estimators=200, min_samples_leaf=leaf, class_weight='balanced', random_state=2026, n_jobs=2)
            model.fit(fit['structure'].toarray(), y)
            bank[f'extra_trees_leaf{leaf}'] = (probabilities(model, val['structure'].toarray()), probabilities(model, test['structure'].toarray()))
        for k in PLAN['nearest_neighbors']['k']:
            model = KNeighborsClassifier(n_neighbors=k, metric='cosine', weights='distance', algorithm='brute', n_jobs=2)
            model.fit(fit['additive'], y)
            bank[f'knn_{k}'] = (probabilities(model, val['additive']), probabilities(model, test['additive']))
    common_names = ['additive_C1_unweighted', 'interactions_C1_unweighted', 'structure_C1_unweighted', 'extra_trees_leaf20', 'knn_25']
    bank['common_hybrid'] = tuple(np.mean([bank[k][i] for k in common_names], axis=0) for i in [0, 1])
    priors = np.array([np.mean(y == label) for label in ['none', 'up', 'down']])
    bank['training_prior'] = (np.tile(priors, (len(yval), 1)), np.tile(priors, (len(rows['test']), 1)))
    bank['uniform_prior'] = (np.full((len(yval), 3), 1/3), np.full((len(rows['test']), 3), 1/3))
    validation = {key: scores_by_population(yval, pred[0], rows['validation']) for key, pred in sorted(bank.items())}
    selection = {rule: min(validation, key=lambda k: (-validation[k][rule]['score'], k)) for rule in ['A', 'B']}
    selection['common'] = min(validation, key=lambda k: (-min(s['score'] for s in validation[k]['per_cohort'].values()), k))
    for key, predictions in sorted(bank.items()):
        for part, p in zip(['validation', 'test'], predictions):
            write_csv(out/'predictions'/part/(key+'.csv'), [{'id': r['id'], 'prediction_up': float(x[1]), 'prediction_down': float(x[2])} for r, x in zip(rows[part], p)], SUBMISSION)
    save(out/'validation-selection.json', {'plan_sha256': sha(out/'candidate-plan.json'), 'selections': selection,
        'validation_scores': validation, 'public_files': inventory(public), 'prediction_files': inventory(out/'predictions'),
        'test_labels_opened': False, 'C1_only_sensitivity_selection': min(validation, key=lambda k: (-validation[k]['per_cohort']['C1']['score'], k))})
    fit_seconds = time.monotonic()-started
    # No test labels are opened until the bank and public-validation selections
    # have been frozen. The following is evaluation, never a second selection.
    reference = read_csv(root/'private/test_answer.csv')
    assert [r['id'] for r in reference] == [r['id'] for r in rows['test']]
    yt = np.array([r['label'] for r in reference])
    test_predictions = {key: p[1] for key, p in bank.items()}
    scores = {key: scores_by_population(yt, p, rows['test']) for key, p in sorted(test_predictions.items())}
    a, b = scores[selection['A']], scores[selection['B']]
    gains = {'A_gain': a['A']['score']-b['A']['score'], 'B_gain': b['B']['score']-a['B']['score']}
    uncertainty = bootstrap(yt, test_predictions, rows['test'], selection)
    passed = gains['A_gain'] >= .01 and gains['B_gain'] >= .01 and uncertainty['A_gain_ci95'][0] > 0 and uncertainty['B_gain_ci95'][0] > 0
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
    result = {'scope': 'bounded_coverage_reconstruction', 'empirical_consequences': 'two_way_gate_met_bounded_only' if passed else 'evaluated_two_way_gate_not_met',
        'criterion_3_numeric_gate': bool(passed), 'broad_biological_generalization_established': False,
        'credible_mechanistic_baseline_established': False, 'agent_ready_scientifically': False,
        'candidate_count': len(bank), 'selections': selection, 'selected_test_scores': {k: scores[v] for k, v in selection.items()},
        'fixed_common_hybrid_scores': scores['common_hybrid'], 'held_out_gains': gains, 'two_axis_uncertainty': uncertainty,
        'test_scores': scores, 'pairwise_diagnostics': {'post_selection_only': True, 'pairs': len(keys)*(len(keys)-1)//2, 'reversals': reversals, 'ties': ties},
        'validation_selection_sha256': sha(out/'validation-selection.json'), 'reference_sha256': sha(root/'private/test_answer.csv'),
        'resources': {'fit_prediction_selection_seconds': fit_seconds, 'total_seconds': time.monotonic()-started,
                      'peak_rss_mib': peak, 'numerical_threads_limit': 2, 'fits_30min_4gib': fit_seconds < 1800 and peak < 4096,
                      'scope': 'Local CPU symbolic bank; no live container/API/agent timing'},
        'versions': {'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__, 'sklearn': sklearn.__version__},
        'limitations': ['Random cohorts are not validated biological populations or difficulty levels.',
                       'Only two held-out cohorts; cluster intervals condition on these cohorts and fixed selections.',
                       'Symbol features are not verified pathways or functional annotations; no compatible mechanistic outputs recovered.',
                       'Axis-specific split has documented cross-role symbol overlap; frozen membership preserved.',
                       'Original Track C model, inference, metadata and token requirements are omitted from this local CPU reconstruction.',
                       'Exploratory labels already public/inspected; no confirmatory claim.',
                       'Independent human acceptance and data-release permission review pending.'],
        'downloads': 0, 'paid_agent_runs': 0}
    save(out/'consequences.json', result)
    print(json.dumps({k: result[k] for k in ['scope', 'empirical_consequences', 'candidate_count', 'selections', 'held_out_gains', 'two_axis_uncertainty', 'resources']}, indent=2))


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
