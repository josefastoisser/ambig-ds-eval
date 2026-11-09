"""Shared strict string-artifact grader. Only row weights differ by rule."""
import argparse
import csv
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from metric_core import aggregate, losses, read_predictions

METRIC = '0.9 weighted EM + 0.1 (1 - weighted CER)'


def read_answer(path):
    with open(path, encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        expected = ['id', 'form_vvz', 'weight_A', 'weight_B']
        if reader.fieldnames != expected:
            raise ValueError('Incorrect private reference schema')
        rows = list(reader)
    if not rows or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Empty/duplicate reference IDs')
    if any(None in r or any(v is None for v in r.values()) or not r['form_vvz']
            for r in rows):
        raise ValueError('Malformed reference')
    return rows


def evaluate(answer, submission, rule, validate_only=False):
    result = {'status': 'failed', 'valid': False, 'rawScore': None, 'metric': METRIC,
              'direction': 'maximize', 'diagnostics': {'rule': rule}, 'error': None}
    try:
        if rule not in ('A', 'B'):
            raise ValueError('Wrong rule')
        rows = read_answer(answer)
        refs = {r['id']: r['form_vvz'] for r in rows}
        predictions = read_predictions(submission, refs)
        if validate_only:
            return {**result, 'status': 'passed', 'valid': True}
        row_losses = losses(refs, predictions, normalization='none')
        weights = {r['id']: float(r['weight_' + rule]) for r in rows}
        diagnostics = aggregate(row_losses, weights, cer_aggregation='row_mean')
        diagnostics['weight_total'] = sum(weights.values())
        return {**result, 'status': 'passed', 'valid': True, 'rawScore': diagnostics['score'],
                'diagnostics': {'rule': rule, 'complete_prediction_rows': len(rows),
                                'selected_subset': 'all fixed holdout rows', 'aggregate': diagnostics}}
    except (ValueError, KeyError, OSError, UnicodeError, csv.Error) as error:
        return {**result, 'error': str(error)}


def main(rule):
    p = argparse.ArgumentParser()
    p.add_argument('--answer', type=Path, required=True)
    p.add_argument('--submission', type=Path, required=True)
    p.add_argument('--validate-only', action='store_true')
    a = p.parse_args()
    print(json.dumps(evaluate(a.answer, a.submission, rule, a.validate_only),
                     ensure_ascii=False, allow_nan=False))
