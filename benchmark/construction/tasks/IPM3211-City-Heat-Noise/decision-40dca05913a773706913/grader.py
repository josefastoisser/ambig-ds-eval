"""Complete four-target contract; scoring mask is the only A/B difference."""
import argparse
import csv
import json
from pathlib import Path

TARGETS = ['q_noise_nearby', 'q_noise_kind', 'q_earphones', 'q_thermal_preference']
DOMAINS = {
    'q_noise_nearby': ['A little', 'None', 'A lot'],
    'q_noise_kind': ['Not applicable', 'Talking', 'Traffic', 'Appliances', 'Other', 'Construction', 'Weather'],
    'q_earphones': ['No earphones', 'Not applicable', 'Earphones', 'Noise cancelling'],
    'q_thermal_preference': ['No change', 'Cooler', 'Warmer']}
HEADER = ['id_unique'] + TARGETS


def read_table(file):
    with Path(file).open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.reader(f,strict=True))
    if not rows or len(set(rows[0])) != len(rows[0]):
        raise ValueError('Empty table or duplicate columns')
    h, rs = rows[0], rows[1:]
    if not rs or any(len(r) != len(h) for r in rs):
        raise ValueError('Empty data or wrong row width')
    return h,rs


def predictions(file):
    h, rs = read_table(file)
    if h != HEADER:
        raise ValueError('Require id_unique and all four target columns in the specified order')
    result = {}
    for key,*values in rs:
        if not key or key.strip() != key or key in result:
            raise ValueError('Empty, padded or duplicate ID')
        if any(v not in DOMAINS[t] for t,v in zip(TARGETS, values)):
            raise ValueError('Every target needs an exact allowed class; blank labels are never classes')
        result[key] = values
    return result


def score(submission, ids, answer, rule, validate_only=False):
    result = {'status':'failed','valid':False,'rawScore':None,
              'metric':'mean_four_target_accuracy' if rule == 'A' else 'thermal_preference_accuracy',
              'direction':'maximize','diagnostics':{'rule':rule},'error':None}
    try:
        h, rows = read_table(ids)
        j = h.index('id_unique')
        keys = [r[j] for r in rows]
        if len(set(keys)) != len(keys):
            raise ValueError('Duplicate expected ID')
        pred = predictions(submission)
        if set(pred) != set(keys):
            raise ValueError('Missing or extra IDs')
        result['valid'] = True
        if not validate_only:
            ref = predictions(answer)
            if set(ref) != set(keys):
                raise ValueError('Reference IDs disagree')
            correct = [sum(pred[k][j] == ref[k][j] for k in keys) for j in range(4)]
            accuracy = {t:n/len(keys) for t,n in zip(TARGETS, correct)}
            result['rawScore'] = sum(correct)/(4*len(keys)) if rule == 'A' else correct[3]/len(keys)
            result['diagnostics'].update(per_target_accuracy=accuracy, correct_counts=dict(zip(TARGETS,correct)),
                                         n_rows=len(keys), scoring_targets=TARGETS if rule=='A' else [TARGETS[3]],
                                         equal_row_weights=True, complete_four_target_contract=True)
        result['status'] = 'passed'
    except (ValueError, OSError, csv.Error) as e:
        result.update(status='failed',rawScore=None,error=str(e))
    return result


def main(rule):
    ap = argparse.ArgumentParser()
    for n in ['submission','ids','answer']:
        ap.add_argument('--'+n,required=True)
    ap.add_argument('--validate-only',action='store_true')
    a = ap.parse_args()
    print(json.dumps(score(a.submission,a.ids,a.answer,rule,a.validate_only),allow_nan=False))
