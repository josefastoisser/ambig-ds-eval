#!/usr/bin/env python3
"""Two F1 averaging rules on identical binary references and p>=0.5 outputs."""
import argparse
import csv
import json
import math
from pathlib import Path

METRICS = {'A': 'macro_f1_0_1', 'B': 'micro_f1_0_1'}


def table(path, binary=False):
    with Path(path).open(encoding='utf-8', newline='') as f:
        r = csv.reader(f, strict=True)
        if next(r, None) != ['id', 'Status']:
            raise ValueError('Header must be exactly id,Status')
        out = {}
        for row in r:
            if len(row) != 2:
                raise ValueError('Exactly two fields required')
            key, value = row
            if not key or key.strip() != key or key in out:
                raise ValueError('Empty, padded or duplicate id')
            v = float(value)
            if not math.isfinite(v) or not 0 <= v <= 1:
                raise ValueError('Finite probabilities in [0,1] required')
            if binary and v not in (0, 1):
                raise ValueError('Unchanged binary reference labels required')
            out[key] = int(v) if binary else v
        if not out:
            raise ValueError('Nonempty evaluation population required')
        return out


def diagnostics(y, p):
    if not y or len(y) != len(p) or any(v not in (0, 1) for v in y):
        raise ValueError('Same nonempty rows and binary references required')
    if any(not math.isfinite(v) or not 0 <= v <= 1 for v in p):
        raise ValueError('Finite probabilities in [0,1] required')
    tn = fp = fn = tp = 0
    for v, q in zip(y, p):
        pred = int(q >= .5)
        tn += v == 0 and pred == 0
        fp += v == 0 and pred == 1
        fn += v == 1 and pred == 0
        tp += v == 1 and pred == 1
    f0 = 2*tn/(2*tn+fp+fn) if 2*tn+fp+fn else 0.
    f1 = 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.
    return {'rows': len(y), 'confusion_matrix': [[tn, fp], [fn, tp]],
            'confusion_order': 'rows=true [0,1], columns=predicted [0,1]',
            'F1_0': f0, 'F1_1_diagnostic_only': f1,
            'positiveReferences': tp+fn, 'negativeReferences': tn+fp,
            'threshold': 'p>=0.5', 'class_set': [0, 1], 'zero_division': 0,
            'sample_weighting': 'none', 'alignment': 'id'}


def score(y, p, rule):
    if rule not in METRICS:
        raise ValueError('Unknown rule')
    d = diagnostics(y, p)
    if rule == 'A':
        return (d['F1_0']+d['F1_1_diagnostic_only'])/2
    (tn, fp), (fn, tp) = d['confusion_matrix']
    # Sum class-specific TP, FP, FN across BOTH classes, not just class 1.
    return 2*(tn+tp)/(2*(tn+tp)+2*(fp+fn))


def grade(answer, submission, rule, validate_only=False):
    try:
        y, p = table(answer, True), table(submission)
        if set(y) != set(p):
            raise ValueError('Complete unique id coverage required')
        yy, pp = list(y.values()), [p[k] for k in y]
        d = {} if validate_only else diagnostics(yy, pp)
        return {'status': 'passed', 'valid': True,
                'rawScore': None if validate_only else score(yy, pp, rule),
                'metric': METRICS[rule], 'direction': 'maximize',
                'diagnostics': {**d, 'validation_only': validate_only}, 'error': None}
    except (ValueError, OSError, csv.Error, UnicodeError, OverflowError) as e:
        return {'status': 'failed', 'valid': False, 'rawScore': None,
                'metric': METRICS[rule], 'direction': 'maximize', 'diagnostics': {}, 'error': str(e)}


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
