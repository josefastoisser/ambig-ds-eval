#!/usr/bin/env python3
"""Fixed cheap local candidate bank; validation selection precedes test scoring.

No agent, API, download, external features or test-label-based candidate tuning.
Output is researcher-only. Original outcomes are retained in archived reports;
the QC revision purges training near-duplicates without changing test/validation.
"""
import os
for _name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[_name] = '2'
import argparse
import json
import platform
from pathlib import Path
import resource
import sys
import time

sys.dont_write_bytecode = True
import numpy as np
import scipy
from scipy import sparse
from scipy.optimize import minimize
from scipy.special import expit, logit
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import log_loss, roc_auc_score
from threadpoolctl import threadpool_limits
from case_utils import HERE, sha, save, write_csv, read_csv, inventory
from grader import metrics

PLAN = {
    'seed': 2026, 'training_folds': 4,
    'representations': ['char', 'word', 'combined', 'structure'],
    'C': [.1, 1, 10], 'class_weights': [None, 'balanced'],
    'calibration': 'positive-slope sigmoid on grouped out-of-fold TRAIN logits; no validation calibration fit',
    'strong_common_solution': 'equal average of unweighted C=1 char, word, combined, structure; sigmoid OOF calibrated variant also included',
    'tfidf': {'char_ngrams': [3, 5], 'word_ngrams': [1, 2], 'min_df': 2, 'max_features': 30000, 'sublinear_tf': True},
    'combined': 'own char + own word + 0.5*peer char + standardized structural features',
    'selection_A': 'minimum public-validation LogLoss; candidate-name tie break',
    'selection_B': 'maximum public-validation AUC; candidate-name tie break; no LogLoss secondary selection',
    'common_validation_selection': 'minimum mean rank across validation LogLoss and negative AUC; name tie break',
    'holdout_policy': 'Fit every model/calibration on train only; freeze candidate predictions and validation selections before opening test labels; evaluate test once',
    'bootstrap': {'unit': 'frozen whole-transcript group (both participants together)', 'replicates': 3000, 'seed': 2027,
                  'interval': 'paired percentile 95%; selections held fixed; skip one-class resamples and report count'},
    'meaningful_gain_thresholds': {'logloss_absolute': .01, 'auc_absolute': .01, 'require_ci_lower_gt_zero': True},
    'two_way_gate': 'A selection improves LogLoss by >=0.01 and B selection improves AUC by >=0.01, both paired CIs exclude zero',
    'exploratory': True, 'untouched_confirmatory_labels': False,
}


def views(rows, dialogues):
    own, peer, features = [], [], []
    for r in rows:
        messages = dialogues[r['dialog_id']]
        texts = [[m['text'] for m in messages if str(m['participant_index']) == role] for role in [r['participant_index'], str(1-int(r['participant_index']))]]
        own.append('\n'.join(texts[0])); peer.append('\n'.join(texts[1]))
        values = []
        for turnlist in texts:
            text = '\n'.join(turnlist)
            n = max(1, len(text))
            lens = [len(t) for t in turnlist] or [0]
            words = text.split()
            values += [np.log1p(len(turnlist)), np.log1p(len(text)), np.log1p(len(words)),
                       np.log1p(np.mean(lens)), np.log1p(np.std(lens)), np.log1p(max(lens)),
                       len(set(words))/max(1, len(words)),
                       sum(c.isupper() for c in text)/n, sum(c.isdigit() for c in text)/n,
                       sum('а' <= c.lower() <= 'я' for c in text)/n,
                       sum('a' <= c.lower() <= 'z' for c in text)/n,
                       *[text.count(c)/n for c in ['?', '!', '.', ',', ':', '\n']],
                       sum(c in text.lower() for c in ['http', 'язык', 'модель', 'помочь', 'бот', 'assistant'])]
        # Relative structure, not arbitrary ID or absolute participant index.
        values += [len(texts[0])/max(1, len(messages)),
                   float(str(messages[0]['participant_index']) == r['participant_index']),
                   float(str(messages[-1]['participant_index']) == r['participant_index'])]
        features.append(values)
    return own, peer, np.array(features, dtype=np.float64)


def matrices(train, queries):
    own, peer, numbers = train
    char = TfidfVectorizer(analyzer='char', ngram_range=(3, 5), min_df=2, max_features=30000, sublinear_tf=True)
    word = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=30000, sublinear_tf=True)
    # Fit each vocabulary and scaling ONLY on this fold's training participants.
    a = char.fit_transform(own)
    b = word.fit_transform(own)
    c = char.transform(peer)
    scale = StandardScaler().fit(numbers)
    n = sparse.csr_matrix(scale.transform(numbers))
    result = [{'char': a, 'word': b, 'combined': sparse.hstack([a, b, .5*c, n], format='csr'), 'structure': n}]
    for o, p, v in queries:
        x, y, z, q = char.transform(o), word.transform(o), char.transform(p), sparse.csr_matrix(scale.transform(v))
        result.append({'char': x, 'word': y, 'combined': sparse.hstack([x, y, .5*z, q], format='csr'), 'structure': q})
    return result


def subset(view, indices):
    return [view[0][i] for i in indices], [view[1][i] for i in indices], view[2][indices]


def calibrator(oof, y):
    # A positive slope preserves ordering; the fit uses train OOF labels only.
    x = logit(np.clip(oof, 1e-12, 1-1e-12))
    def objective(theta):
        z = theta[0]*x + theta[1]
        return np.mean(np.logaddexp(0, z)-y*z) + 1e-6*theta[0]**2
    fit = minimize(objective, [1., 0.], method='L-BFGS-B', bounds=[(1e-6, 100), (-30, 30)],
                   options={'maxiter': 500, 'ftol': 1e-12})
    if not fit.success:
        raise RuntimeError('Calibration failed: '+str(fit.message))
    a, b = fit.x
    return lambda p: expit(a*logit(np.clip(p, 1e-12, 1-1e-12))+b), {'slope': float(a), 'intercept': float(b)}


def scored(y, p):
    custom = metrics(y.tolist(), p.tolist())
    # Independent library agreement on every real output, including raw B.
    assert abs(custom['A']-log_loss(y, np.clip(p, 1e-15, 1-1e-15))) < 1e-10
    assert abs(custom['B']-roc_auc_score(y, p)) < 1e-12
    return custom


def bootstrap(y, predictions, rows, selections, split):
    mapping = {r['dialog_id']: r.get('dependence_group_sha256', r['group_sha256']) for r in split['rows']}
    groups = sorted({mapping[r['dialog_id']] for r in rows})
    ix = {g: np.array([i for i, r in enumerate(rows) if mapping[r['dialog_id']] == g]) for g in groups}
    a, b = predictions[selections['A']], predictions[selections['B']]
    rng = np.random.default_rng(2027)
    gains, skipped = [], 0
    for _ in range(3000):
        indices = np.concatenate([ix[g] for g in rng.choice(groups, len(groups), replace=True)])
        if len(set(y[indices])) != 2:
            skipped += 1
            continue
        sa = metrics(y[indices].tolist(), a[indices].tolist())
        sb = metrics(y[indices].tolist(), b[indices].tolist())
        gains.append([sb['A']-sa['A'], sb['B']-sa['B']])
    intervals = np.quantile(gains, [.025, .975], axis=0)
    return {'groups': len(groups), 'replicates_used': len(gains), 'single_class_resamples_skipped': skipped,
            'A_loss_gain_ci95': intervals[:, 0].tolist(), 'B_auc_gain_ci95': intervals[:, 1].tolist(),
            'caution': 'Conditional on fixed validation selections; does not include model fitting or selection uncertainty.'}


def run(root, out):
    start = time.monotonic()
    if out.exists():
        raise FileExistsError('Refusing existing consequence output: '+str(out))
    out.mkdir(parents=True)
    save(out/'candidate-plan.json', PLAN)  # persisted BEFORE fitting or test scoring
    public = root/'public'
    rows = {p: read_csv(public/(p+'.csv')) for p in ['train', 'validation', 'test']}
    views_by_part = {p: views(rows[p], json.loads((public/(p+'_dialogues.json')).read_text())) for p in rows}
    y = np.array([int(r['is_bot']) for r in rows['train']])
    yval = np.array([int(r['is_bot']) for r in rows['validation']])
    split = json.loads((root/'researcher-only/split.json').read_text())
    groupmap = {r['dialog_id']: r.get('dependence_group_sha256', r['group_sha256']) for r in split['rows']}
    train_groups = np.array([groupmap[r['dialog_id']] for r in rows['train']])
    configs = [(rep, c, w) for rep in PLAN['representations'] for c in PLAN['C'] for w in PLAN['class_weights']]
    def name(cfg):
        rep, c, w = cfg
        return f'{rep}_C{c:g}_{w or "unweighted"}'
    oof = {name(c): np.zeros(len(y)) for c in configs}
    folds = list(StratifiedGroupKFold(4, shuffle=True, random_state=2026).split(y, y, train_groups))
    save(out/'training-folds.json', [{'fit_ids': [rows['train'][i]['ID'] for i in tr],
                                    'calibration_ids': [rows['train'][i]['ID'] for i in va]} for tr, va in folds])
    with threadpool_limits(limits=2):
        for fold, (tr, va) in enumerate(folds):
            assert not set(train_groups[tr]) & set(train_groups[va])
            fit, predict = matrices(subset(views_by_part['train'], tr), [subset(views_by_part['train'], va)])
            for cfg in configs:
                rep, c, w = cfg
                model = LogisticRegression(C=c, class_weight=w, solver='liblinear', max_iter=2000, tol=1e-7, random_state=2026)
                model.fit(fit[rep], y[tr])
                assert np.all(model.n_iter_ < 2000)
                oof[name(cfg)][va] = model.predict_proba(predict[rep])[:, 1]
            print(f'Training fold {fold+1}/4 complete', flush=True)
        fit, val, test = matrices(views_by_part['train'], [views_by_part['validation'], views_by_part['test']])
        predictions, calibration = {}, {}
        for cfg in configs:
            rep, c, w = cfg
            model = LogisticRegression(C=c, class_weight=w, solver='liblinear', max_iter=2000, tol=1e-7, random_state=2026)
            model.fit(fit[rep], y)
            assert np.all(model.n_iter_ < 2000)
            key = name(cfg)
            pv, pt = model.predict_proba(val[rep])[:, 1], model.predict_proba(test[rep])[:, 1]
            cal, info = calibrator(oof[key], y)
            predictions[key] = (pv, pt)
            predictions[key+'_sigmoid'] = (cal(pv), cal(pt))
            calibration[key] = info
    common_keys = [f'{rep}_C1_unweighted' for rep in PLAN['representations']]
    cv = np.mean([predictions[k][0] for k in common_keys], axis=0)
    ct = np.mean([predictions[k][1] for k in common_keys], axis=0)
    coof = np.mean([oof[k] for k in common_keys], axis=0)
    cal, info = calibrator(coof, y)
    predictions['common_hybrid'] = cv, ct
    predictions['common_hybrid_sigmoid'] = cal(cv), cal(ct)
    calibration['common_hybrid'] = info
    predictions['training_prevalence'] = np.full(len(yval), y.mean()), np.full(len(rows['test']), y.mean())
    validation = {k: scored(yval, p[0]) for k, p in sorted(predictions.items())}
    ranked_a = sorted(validation, key=lambda k: (validation[k]['A'], k))
    ranked_b = sorted(validation, key=lambda k: (-validation[k]['B'], k))
    common = min(validation, key=lambda k: (ranked_a.index(k)+ranked_b.index(k), k))
    selections = {'A': ranked_a[0], 'B': ranked_b[0], 'common': common}
    for k, (pv, pt) in sorted(predictions.items()):
        for partition, p in [('validation', pv), ('test', pt)]:
            write_csv(out/'predictions'/partition/(k+'.csv'), [{'ID': r['ID'], 'is_bot': float(x)} for r, x in zip(rows[partition], p)], ['ID', 'is_bot'])
    save(out/'validation-selection.json', {'plan_sha256': sha(out/'candidate-plan.json'), 'validation_scores': validation,
          'selections': selections, 'prediction_files': inventory(out/'predictions'), 'calibration': calibration,
          'public_files': inventory(public), 'test_labels_opened': False})
    fit_seconds = time.monotonic()-start
    # No holdout labels are loaded before plan, predictions AND selection exist.
    truth = read_csv(root/'private/test_answer.csv')
    assert [r['ID'] for r in truth] == [r['ID'] for r in rows['test']]
    yt = np.array([int(r['is_bot']) for r in truth])
    test_predictions = {k: p[1] for k, p in predictions.items()}
    scores = {k: scored(yt, p) for k, p in sorted(test_predictions.items())}
    a, b = scores[selections['A']], scores[selections['B']]
    gains = {'A_loss_gain': b['A']-a['A'], 'B_auc_gain': b['B']-a['B']}
    uncertainty = bootstrap(yt, test_predictions, rows['test'], selections, split)
    passes = gains['A_loss_gain'] >= .01 and gains['B_auc_gain'] >= .01 and uncertainty['A_loss_gain_ci95'][0] > 0 and uncertainty['B_auc_gain_ci95'][0] > 0
    reversals, ties = [], []
    keys = sorted(scores)
    for i, k in enumerate(keys):
        for other in keys[i+1:]:
            da = scores[other]['A']-scores[k]['A']  # positive favors k
            db = scores[k]['B']-scores[other]['B']
            if da*db < -1e-14:
                reversals.append({'left': k, 'right': other, 'loss_advantage_left': da, 'auc_advantage_left': db})
            if abs(da) < 1e-12 or abs(db) < 1e-12:
                ties.append({'left': k, 'right': other, 'loss_advantage_left': da, 'auc_advantage_left': db})
    # macOS ru_maxrss is bytes; Linux is KiB. Includes the whole bank process.
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform == 'darwin' else 1024)
    result = {'empirical_consequences': 'two_way_validated' if passes else 'evaluated_two_way_gate_not_met',
        'criterion_3_pass': bool(passes), 'candidate_count': len(predictions), 'selections': selections,
        'validation_selection_sha256': sha(out/'validation-selection.json'), 'test_reference_sha256': sha(root/'private/test_answer.csv'),
        'test_scores': scores, 'selected_test_scores': {'A': a, 'B': b, 'common': scores[common],
                                                     'fixed_common_hybrid_sigmoid': scores['common_hybrid_sigmoid']},
        'held_out_gains': gains, 'grouped_uncertainty': uncertainty,
        'pairwise_test_diagnostics': {'post_selection_only': True, 'pair_count': len(keys)*(len(keys)-1)//2,
                                    'reversals': reversals, 'ties': ties},
        'resource_observation': {'bank_fitting_prediction_seconds': fit_seconds, 'total_seconds': time.monotonic()-start,
                                 'peak_rss_mib': peak, 'threads_limit': 2,
                                 'bank_fits_30min_4gib': fit_seconds < 1800 and peak < 4096,
                                 'scope': 'Local host bank measurement; no live container or paid agent run.'},
        'versions': {'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__, 'sklearn': sklearn.__version__},
        'limitations': ['Exploratory: source labels already publicly available and inspected before construction.',
                       'No retraining on validation; selection and calibration use distinct data.',
                       'Near-duplicate audit is lexical; latent author/bot identity overlap is unknown.',
                       'Post-selection pairwise reversals do not establish two-way selected held-out gains.',
                       'Human acceptance and redistribution/release review remain pending.'],
        'agent_runs': 0, 'downloads': 0}
    save(out/'consequences.json', result)
    print(json.dumps({k: result[k] for k in ['empirical_consequences', 'criterion_3_pass', 'candidate_count', 'selections', 'held_out_gains', 'grouped_uncertainty', 'resource_observation']}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE/'packages-final')
    parser.add_argument('--output', type=Path, default=HERE/'verification/consequences')
    a = parser.parse_args()
    if not a.output.resolve().is_relative_to(HERE.parent):
        parser.error('Research outputs must stay inside this competition')
    run(a.root.resolve(), a.output.resolve())


if __name__ == '__main__':
    main()
