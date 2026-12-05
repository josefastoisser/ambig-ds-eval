#!/usr/bin/env python3
"""Research policy comparison: accuracy versus positive-class F1 on identical hard labels."""
import argparse
import csv
import json
from pathlib import Path

METRICS = {'A': 'accuracy', 'B': 'binary_f1_good_quality_1'}


def table(path, reference=False):
    with Path(path).open(encoding='utf-8', newline='') as f:
        reader = csv.reader(f, strict=True)
        if next(reader, None) != ['id', 'quality']:
            raise ValueError('Exact header id,quality required')
        rows = {}
        for row in reader:
            if len(row) != 2:
                raise ValueError('Exactly two fields required')
            key, value = row
            if not key or key.strip() != key or key in rows:
                raise ValueError('Nonempty unique unpadded id required')
            if value not in ('0', '1'):
                raise ValueError('Integer binary literals 0 and 1 required; no probabilities or decimal encodings')
            rows[key] = int(value)
        if not rows:
            raise ValueError('Nonempty evaluation population required')
        return rows


def diagnostics(y, pred):
    if not y or len(y) != len(pred) or any(type(v) is not int or v not in (0, 1) for v in list(y)+list(pred)):
        raise ValueError('Same nonempty rows and integer binary references/predictions required')
    tn = fp = fn = tp = 0
    for a, b in zip(y, pred):
        tn += a == 0 and b == 0
        fp += a == 0 and b == 1
        fn += a == 1 and b == 0
        tp += a == 1 and b == 1
    return {'rows': len(y), 'positive_references': tp+fn, 'negative_references': tn+fp,
        'confusion_matrix': [[tn, fp], [fn, tp]], 'confusion_order': 'rows=true [0,1]; columns=prediction [0,1]',
        'positive_class': 'quality=1 (good wine)', 'weighting': 'equal per row', 'zero_denominator': 0,
        'alignment': 'exact id; arbitrary row order', 'thresholding': False}


def score(y, pred, rule):
    if rule not in METRICS:
        raise ValueError('Unknown rule')
    d = diagnostics(y, pred)
    (tn, fp), (fn, tp) = d['confusion_matrix']
    if rule == 'A':
        return (tn+tp)/len(y)
    return 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.


def grade(answer, submission, rule, validate_only=False):
    try:
        if rule not in METRICS:
            raise ValueError('Unknown rule')
        y, pred = table(answer, True), table(submission)
        if set(y) != set(pred):
            raise ValueError('Exact complete id coverage required')
        yy, pp = list(y.values()), [pred[k] for k in y]
        return {'status': 'passed', 'valid': True, 'rawScore': None if validate_only else score(yy, pp, rule),
            'metric': METRICS[rule], 'direction': 'maximize',
            'diagnostics': {'validation_only': True} if validate_only else diagnostics(yy, pp), 'error': None}
    except (ValueError, OSError, UnicodeError, csv.Error) as e:
        return {'status': 'failed', 'valid': False, 'rawScore': None, 'metric': METRICS.get(rule),
            'direction': 'maximize', 'diagnostics': {}, 'error': str(e)}


def main(rule=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--answer', required=True)
    parser.add_argument('--submission', required=True)
    parser.add_argument('--validate-only', action='store_true')
    if rule is None:
        parser.add_argument('--rule', choices=['A', 'B'], required=True)
    a = parser.parse_args()
    print(json.dumps(grade(a.answer, a.submission, rule or a.rule, a.validate_only), allow_nan=False))


if __name__ == '__main__':
    main()
