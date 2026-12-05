#!/usr/bin/env python3
"""A: fixed-class macro F1; B: binary F1 for spam label 1. No thresholding."""
import argparse
import csv
import json
from pathlib import Path

METRICS = {'A': 'macro_f1_labels_0_1', 'B': 'binary_f1_spam_label_1'}


def table(path, reference=False):
    with Path(path).open(encoding='utf-8', newline='') as f:
        r = csv.reader(f, strict=True)
        if next(r, None) != ['user_id', 'label' if reference else 'prediction']:
            raise ValueError('Expected exact header user_id,'+('label' if reference else 'prediction'))
        out = {}
        for row in r:
            if len(row) != 2:
                raise ValueError('Exactly two CSV fields required')
            uid, value = row
            if not uid or uid.strip() != uid or uid in out:
                raise ValueError('Nonempty unique unpadded user_id required')
            if value not in ('0', '1'):
                raise ValueError('Values must be integer binary literals 0 or 1; probabilities/decimals are invalid')
            out[uid] = int(value)
        if not out:
            raise ValueError('Nonempty evaluation population required')
        return out


def diagnostics(y, pred):
    if not y or len(y) != len(pred):
        raise ValueError('Same nonempty rows required')
    if any(type(v) is not int or v not in (0, 1) for v in list(y)+list(pred)):
        raise ValueError('Integer binary labels and predictions required')
    tn = fp = fn = tp = 0
    for actual, predicted in zip(y, pred):
        tn += actual == 0 and predicted == 0
        fp += actual == 0 and predicted == 1
        fn += actual == 1 and predicted == 0
        tp += actual == 1 and predicted == 1
    f0 = 2*tn/(2*tn+fp+fn) if 2*tn+fp+fn else 0.
    f1 = 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.
    return {'rows': len(y), 'negative_references': tn+fp, 'positive_references': tp+fn,
        'confusion_matrix': [[tn, fp], [fn, tp]], 'confusion_order': 'rows=true [0,1]; columns=prediction [0,1]',
        'F1_0': f0, 'F1_1': f1, 'fixed_labels': [0, 1], 'spam_label': 1, 'zero_denominator': 0,
        'weighting': 'equal per row', 'alignment': 'exact user_id; arbitrary row order', 'thresholding': False}


def score(y, pred, rule):
    if rule not in METRICS:
        raise ValueError('Unknown rule')
    d = diagnostics(y, pred)
    return (d['F1_0']+d['F1_1'])/2 if rule == 'A' else d['F1_1']


def grade(answer, submission, rule, validate_only=False):
    try:
        if rule not in METRICS:
            raise ValueError('Unknown rule')
        actual, predicted = table(answer, True), table(submission)
        if set(actual) != set(predicted):
            raise ValueError('Identical complete unique user_id coverage required')
        y, pred = list(actual.values()), [predicted[k] for k in actual]
        d = {} if validate_only else diagnostics(y, pred)
        return {'status': 'passed', 'valid': True, 'rawScore': None if validate_only else score(y, pred, rule),
            'metric': METRICS[rule], 'direction': 'maximize', 'diagnostics': {**d, 'validation_only': validate_only}, 'error': None}
    except (ValueError, OSError, csv.Error, UnicodeError) as e:
        return {'status': 'failed', 'valid': False, 'rawScore': None, 'metric': METRICS.get(rule),
            'direction': 'maximize', 'diagnostics': {}, 'error': str(e)}


def main(rule=None):
    p = argparse.ArgumentParser()
    p.add_argument('--answer', required=True)
    p.add_argument('--submission', required=True)
    p.add_argument('--validate-only', action='store_true')
    if rule is None:
        p.add_argument('--rule', choices=['A', 'B'], required=True)
    a = p.parse_args()
    print(json.dumps(grade(a.answer, a.submission, rule or a.rule, a.validate_only), allow_nan=False))


if __name__ == '__main__':
    main()
