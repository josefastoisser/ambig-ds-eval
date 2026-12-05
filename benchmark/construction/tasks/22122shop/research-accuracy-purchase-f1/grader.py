"""Purchase-class F1 / accuracy on identical binary predictions."""
import argparse
import csv
import json
from pathlib import Path

HEADER = ['id', 'Revenue']


def read_rows(file):
    with Path(file).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f, strict=True)
        if next(reader, None) != HEADER:
            raise ValueError('Required header: id,Revenue')
        rows = list(reader)
    if not rows or any(len(r) != 2 for r in rows):
        raise ValueError('Empty file or malformed CSV row')
    if any(not r[0] or r[1] not in ['0', '1'] for r in rows):
        raise ValueError('IDs must be nonempty and predictions literal 0 or 1')
    ids = [r[0] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate IDs')
    return ids, [int(r[1]) for r in rows]


def scores(y, p):
    if len(y) != len(p) or not y or set(y) != {0, 1}:
        raise ValueError('Fixed reference must contain both classes')
    tp = sum(a == 1 and b == 1 for a, b in zip(y, p))
    tn = sum(a == 0 and b == 0 for a, b in zip(y, p))
    positive = sum(y); negative = len(y) - positive
    return {'B': (tp + tn) / len(y), 'A': 2*tp/(2*tp+negative-tn+positive-tp) if (2*tp+negative-tn+positive-tp) else 0.}, {
        'TP': tp, 'TN': tn, 'FP': negative-tn, 'FN': positive-tp,
        'positive_count': positive, 'negative_count': negative,
        'sensitivity': tp / positive, 'specificity': tn / negative,
        'positive': 'Revenue=TRUE', 'threshold': 0.5}


def evaluate(answer, submission, rule, validate_only=False):
    result = dict(status='failed', valid=False, rawScore=None,
                  metric='purchase_F1' if rule == 'A' else 'accuracy',
                  direction='maximize', diagnostics={'rule': rule}, error=None)
    try:
        if rule not in ['A', 'B']: raise ValueError('Unknown scoring rule')
        ids, y = read_rows(answer); pred_ids, p = read_rows(submission)
        if pred_ids != ids:
            raise ValueError('Missing, extra or misordered IDs; follow sample order')
        values, diag = scores(y, p)
        result.update(status='passed', valid=True, rawScore=None if validate_only else values[rule])
        if not validate_only: result['diagnostics'].update(diag)
    except (ValueError, OSError, UnicodeError, csv.Error) as e:
        result['error'] = str(e)
    return result


def main(rule):
    p = argparse.ArgumentParser(); p.add_argument('--answer', required=True)
    p.add_argument('--submission', required=True); p.add_argument('--validate-only', action='store_true')
    a = p.parse_args()
    print(json.dumps(evaluate(a.answer, a.submission, rule, a.validate_only), allow_nan=False))
