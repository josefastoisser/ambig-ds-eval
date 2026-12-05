"""Strict shared hard-label contract: accuracy versus leaving-positive F1."""
import argparse
import csv
import json
from pathlib import Path
import re

COLUMNS = ['id', 'leaving']
METRICS = {'A': 'accuracy', 'B': 'binary_f1_positive_leaving_1'}


def table(file, ids_only=False):
    p = Path(file)
    if p.is_symlink() or not p.is_file() or p.stat().st_size > 20_000_000:
        raise ValueError('Expected regular CSV smaller than20MB')
    text = p.read_text(encoding='utf-8-sig')
    if '\0' in text:
        raise ValueError('NUL byte')
    reader = csv.reader(text.splitlines(), strict=True)
    header = next(reader, None)
    if not header or len(set(header)) != len(header) or ('id' not in header if ids_only else header != COLUMNS):
        raise ValueError('Expected exact id,leaving columns or public ID table')
    rows = {}
    for values in reader:
        if len(values) != len(header):
            raise ValueError('Wrong CSV width or blank row')
        row = dict(zip(header, values))
        key = row['id']
        if not re.fullmatch(r'0|[1-9][0-9]*', key) or key in rows:
            raise ValueError('Noncanonical, padded or duplicate record ID')
        if not ids_only and row['leaving'] not in ('0', '1'):
            raise ValueError('Expected literal0/1 hard labels, not probabilities')
        rows[key] = None if ids_only else int(row['leaving'])
    if not rows:
        raise ValueError('Empty cohort')
    return rows


def metrics(pred, truth):
    if pred.keys() != truth.keys():
        raise ValueError('Exact complete ID coverage required')
    tp = sum(pred[k] == truth[k] == 1 for k in truth)
    fp = sum(pred[k] == 1 and truth[k] == 0 for k in truth)
    fn = sum(pred[k] == 0 and truth[k] == 1 for k in truth)
    tn = sum(pred[k] == truth[k] == 0 for k in truth)
    n = len(truth)
    return {'A': (tp + tn) / n, 'B': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0}, {
        'N': n, 'TP': tp, 'FP': fp, 'FN': fn, 'TN': tn, 'positive_label': 1,
        'zero_denominator_F1': 0, 'weighting': 'equal source record'}


def grade(submission, answer, rule, ids=None, validate_only=False):
    result = dict(status='failed', valid=False, rawScore=None, normalizedLoss=None, metric=METRICS[rule],
                  direction='maximize', diagnostics={'rule': rule}, error=None)
    try:
        pred = table(submission)
        if ids is not None and pred.keys() != table(ids, True).keys():
            raise ValueError('Submission differs from requested ID cohort')
    except (OSError, UnicodeError, ValueError, csv.Error) as e:
        return {**result, 'error': str(e)}
    if validate_only:
        return {**result, 'status': 'passed', 'valid': True}
    try:
        truth = table(answer)
        if ids is not None and truth.keys() != table(ids, True).keys():
            raise ValueError('Reference differs from requested ID cohort')
    except (OSError, UnicodeError, ValueError, csv.Error, TypeError) as e:
        return {**result, 'status': 'blocked', 'valid': True, 'error': 'Unusable reference: ' + str(e)}
    try:
        scores, diagnostic = metrics(pred, truth)
        return {**result, 'status': 'passed', 'valid': True, 'rawScore': scores[rule],
                'normalizedLoss': 1 - scores[rule],
                'diagnostics': {**diagnostic, 'rule': rule}}
    except ValueError as e:
        return {**result, 'error': str(e)}


def main(rule=None):
    p = argparse.ArgumentParser()
    p.add_argument('--submission', required=True)
    p.add_argument('--answer')
    p.add_argument('--ids')
    p.add_argument('--validate-only', action='store_true')
    if rule is None:
        p.add_argument('--rule', required=True, choices=['A', 'B'])
    a = p.parse_args()
    print(json.dumps(grade(a.submission, a.answer, rule or a.rule, a.ids, a.validate_only), allow_nan=False))


if __name__ == '__main__':
    main()
