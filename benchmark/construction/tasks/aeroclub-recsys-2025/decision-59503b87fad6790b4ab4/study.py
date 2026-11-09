"""Fixed, public-selected modeling options; score private labels only at the end."""
import os
for key in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[key] = '2'
import argparse
import csv
import hashlib
import itertools
import json
import resource
import time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits
from prepare import P, dump, sha
from grader import score

NUM = ['totalPrice', 'taxes', 'pricingInfo_isAccessTP', 'pricingInfo_passengerCount',
       'miniRules0_monetaryAmount', 'miniRules0_percentage', 'miniRules0_statusInfos',
       'miniRules1_monetaryAmount', 'miniRules1_percentage', 'miniRules1_statusInfos',
       'legs0_segments0_cabinClass', 'legs0_segments0_baggageAllowance_quantity',
       'legs0_segments0_seatsAvailable', 'legs1_segments0_cabinClass', 'legs1_segments0_seatsAvailable',
       'bySelf', 'isVip', 'isAccess3D', 'sex']
EXTRA = ['legs0_duration', 'legs1_duration', 'legs0_departureAt', 'legs1_departureAt',
         'legs0_segments1_departureFrom_airport_iata', 'legs1_segments1_departureFrom_airport_iata']


def load(root, split):
    cols = ['Id', 'ranker_id', 'requestDate', *NUM, *EXTRA]
    if split != 'test':
        cols.append('selected')
    return pd.read_csv(root / 'public' / f'{split}.csv', usecols=cols, dtype={'Id': str, 'ranker_id': str})


def features(df):
    x = df[NUM].copy()
    for col in NUM:
        x[col] = pd.to_numeric(x[col], errors='coerce')
    for leg in ['legs0', 'legs1']:
        x[leg + '_hours'] = pd.to_timedelta(df[leg + '_duration'], errors='coerce').dt.total_seconds().fillna(0) / 3600
        dt = pd.to_datetime(df[leg + '_departureAt'], errors='coerce')
        x[leg + '_departure_hour'] = dt.dt.hour
        x[leg + '_weekday'] = dt.dt.dayofweek
        x[leg + '_connecting'] = df[leg + '_segments1_departureFrom_airport_iata'].notna().astype(float)
    x['options'] = df.groupby('ranker_id')['Id'].transform('size')
    x['itinerary_hours'] = x['legs0_hours'] + x['legs1_hours']
    for col in ['totalPrice', 'taxes', 'itinerary_hours']:
        grouped = x[col].groupby(df['ranker_id'])
        x[col + '_percentile'] = grouped.rank(method='average', pct=True)
        x[col + '_above_min'] = x[col] - grouped.transform('min')
    return x.replace([np.inf, -np.inf], np.nan).astype(np.float32)


def ranks(df, values):
    # Original file order resolves exact prediction ties; it does not use labels.
    return pd.Series(values).groupby(df['ranker_id']).rank(ascending=False, method='first').astype(int).to_numpy()


def write_prediction(path, df, values):
    rr = ranks(df, values)
    with path.open('w', newline='') as f:
        w = csv.writer(f); w.writerow(['Id', 'ranker_id', 'selected'])
        w.writerows(zip(df['Id'], df['ranker_id'], rr))


def reference(df):
    return {'rows': [[str(i), str(k), int(y)] for i, k, y in zip(df['Id'], df['ranker_id'], df['selected'])]}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--root', type=Path, default=P / 'packages-final'); parser.add_argument('--output', type=Path, default=P / 'candidate-study-v1')
    a = parser.parse_args()
    if a.output.exists():
        raise FileExistsError('Preserve previous studies; use fresh --output')
    a.output.mkdir(parents=True)
    plan = json.loads((P / 'candidate_plan.json').read_text())
    dump(a.output / 'frozen_plan.json', plan)
    start = time.monotonic()
    train, val, test = [load(a.root, s) for s in ['train', 'validation', 'test']]
    xt, xv, xe = [features(df) for df in [train, val, test]]
    y = train['selected'].to_numpy()
    values = {'validation': {}, 'test': {}}
    for split, df, x in [('validation', val, xv), ('test', test, xe)]:
        dest = values[split]
        dest['source_order_diagnostic'] = -np.arange(len(df), dtype=float)
        dest['cheapest'] = -x['totalPrice'].fillna(np.inf).to_numpy()
        dest['shortest'] = -x['itinerary_hours'].fillna(np.inf).to_numpy()
        dest['policy_then_price'] = x['pricingInfo_isAccessTP'].fillna(0).to_numpy() * 2 - x['totalPrice_percentile'].fillna(1).to_numpy()
        for weight in [.25, .5, .75]:
            dest[f'price_duration_{weight}'] = (-weight * x['totalPrice_percentile'].fillna(1) - (1-weight) * x['itinerary_hours_percentile'].fillna(1)).to_numpy()
    models = {}
    n = xt['options'].to_numpy()
    configs = {'options_equal': (np.ones(len(y), dtype=bool), None),
               'sessions_equal': (np.ones(len(y), dtype=bool), 1 / n),
               'large_only': (n > 10, 1 / n), 'small_only': ((n >= 4) & (n <= 10), 1 / n)}
    with threadpool_limits(limits=2):
        for name, (mask, weight) in configs.items():
            model = HistGradientBoostingClassifier(**plan['boosting'], random_state=2026)
            weights = None if weight is None else weight[mask] / weight[mask].mean()
            model.fit(xt.loc[mask], y[mask], sample_weight=weights)
            for split, x in [('validation', xv), ('test', xe)]:
                values[split]['boost_' + name] = model.predict_proba(x)[:, 1]
            models[name] = {'training_rows': int(mask.sum()), 'positive_rows': int(y[mask].sum())}
            print(json.dumps({'fitted': name, **models[name]}), flush=True)
    for small, large in itertools.product(configs, repeat=2):
        if small == large:
            continue
        for split, x in [('validation', xv), ('test', xe)]:
            values[split][f'gate_{small}__{large}'] = np.where(x['options'] <= 10,
                values[split]['boost_' + small], values[split]['boost_' + large])
    candidates = sorted(values['validation'])
    valref = reference(val)
    val_scores = {}
    for split, df in [('validation', val), ('test', test)]:
        folder = a.output / split; folder.mkdir()
        for name in candidates:
            write_prediction(folder / f'{name}.csv', df, values[split][name])
            if split == 'validation':
                val_scores[name] = {r: score(valref, folder / f'{name}.csv', r)['rawScore'] for r in ['A', 'B']}
    selected = {r: sorted(candidates, key=lambda n: (-val_scores[n][r], n))[0] for r in ['A', 'B']}
    dump(a.output / 'selection-before-test.json', {'selected': selected, 'validation_scores': val_scores,
        'plan_sha256': sha(P / 'candidate_plan.json'), 'predictions': {s: {n: sha(a.output / s / f'{n}.csv') for n in candidates} for s in ['validation', 'test']}})
    # First read of private annotations in this modeling process: after all
    # candidate predictions and the public-validation choices are frozen.
    testref = json.loads((a.root / 'private/test_answer.json').read_text())
    test_scores = {name: {r: score(testref, a.output / 'test' / f'{name}.csv', r)['rawScore'] for r in ['A', 'B']} for name in candidates}
    unique = {}
    for name in candidates:
        h = sha(a.output / 'test' / f'{name}.csv')
        unique.setdefault(h, name)
    pairs = list(itertools.combinations(unique.values(), 2))
    reversals = [{'first': p, 'second': q, 'delta_A': test_scores[p]['A'] - test_scores[q]['A'], 'delta_B': test_scores[p]['B'] - test_scores[q]['B']}
        for p, q in pairs if (test_scores[p]['A'] - test_scores[q]['A']) * (test_scores[p]['B'] - test_scores[q]['B']) < -1e-15]
    delta = {'A': test_scores[selected['A']]['A'] - test_scores[selected['B']]['A'],
             'B': test_scores[selected['B']]['B'] - test_scores[selected['A']]['B']}
    # Paired seven-day request-date block bootstrap of held-out sessions.
    info = test.groupby('ranker_id', sort=True).agg(size=('Id', 'size'), date=('requestDate', 'first'))
    truth = {row[0]: row[2] for row in testref['rows']}
    hit_vectors = {}
    for rule in ['A', 'B']:
        pred = pd.read_csv(a.output / 'test' / f'{selected[rule]}.csv', dtype={'Id': str, 'ranker_id': str})
        pred['hit'] = pred['Id'].map(truth).to_numpy() * (pred['selected'].to_numpy() <= 3)
        hit_vectors[rule] = pred.groupby('ranker_id')['hit'].sum().reindex(info.index).to_numpy()
    days = pd.to_datetime(info['date']).dt.floor('D')
    blocks = ((days - days.min()).dt.days // 7).to_numpy()
    block_ids = np.unique(blocks); rng = np.random.default_rng(2026)
    boot = {'A': [], 'B': []}
    large = info['size'].to_numpy() > 10
    d = hit_vectors['A'] - hit_vectors['B']
    for _ in range(2000):
        idx = np.concatenate([np.flatnonzero(blocks == b) for b in rng.choice(block_ids, size=len(block_ids), replace=True)])
        boot['A'].append(float(d[idx][large[idx]].mean()))
        boot['B'].append(float(-d[idx].mean()))
    result = {'candidate_plan': plan, 'candidate_count': len(candidates), 'unique_test_outputs': len(unique),
        'pairs': len(pairs), 'strict_reversals': reversals, 'selected': selected,
        'validation_scores': val_scores, 'test_scores': test_scores, 'own_rule_delta': delta,
        'paired_7day_block_bootstrap_95_ci': {r: np.quantile(v, [.025, .975]).tolist() for r, v in boot.items()},
        'time_blocks': len(block_ids), 'models': models,
        'seconds': time.monotonic() - start, 'peak_rss_MiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2,
        'test_labels_opened_after_predictions_and_selection_frozen': True,
        'interpretation': 'Support requires meaningful held-out preferences; pair reversals alone are not robust selection gains.'}
    dump(a.output / 'consequences.json', result)
    print(json.dumps({k: v for k, v in result.items() if k not in ['validation_scores', 'test_scores', 'strict_reversals', 'candidate_plan']}))


if __name__ == '__main__':
    main()
