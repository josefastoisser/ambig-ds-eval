"""Strict shared CSV contract; graders never fit prediction transforms."""
import argparse
import csv
import json
import sys
sys.dont_write_bytecode = True
from metric import encoded_score, scores, vector


def read(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ['ID', 'prediction']:
            raise ValueError('Expected exactly ID,prediction')
        result = {}
        for row in reader:
            key = row['ID']
            if not key or key in result or None in row:
                raise ValueError('Empty/duplicate ID or malformed row')
            result[key] = row['prediction']
    return result


def grade(answer, submission, rule, validate_only=False):
    metric = 'signed_pearson' if rule == 'A' else 'residual_r2'
    try:
        y, p = read(answer), read(submission)
        if y.keys() != p.keys():
            raise ValueError('Submission IDs do not match reference')
        predictions = [p[k] for k in y]
        vector(predictions)
        if validate_only:
            return {'valid': True, 'error': None, 'rows': len(y)}
        values = scores(list(y.values()), predictions)
        encoded = encoded_score(values[rule])
        return {'valid': True, 'status': 'passed', 'rawScore': encoded['score'],
                'rule': rule, 'metric': metric, **encoded, 'rows': len(y),
                'diagnostics': {'rule': rule, 'rows': len(y), 'rawScoreDecimal': encoded['score_decimal'],
                                'numericOverflow': encoded['score'] is None}, 'error': None}
    except (ValueError, ArithmeticError, TypeError, csv.Error) as exc:
        return {'valid': False, 'status': 'failed', 'score': None, 'rawScore': None,
                'rule': rule, 'metric': metric, 'diagnostics': {'rule': rule},
                'direction': 'maximize', 'error': str(exc)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--answer', required=True)
    parser.add_argument('--submission', required=True)
    parser.add_argument('--rule', choices=['A', 'B'], required=True)
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    print(json.dumps(grade(args.answer, args.submission, args.rule, args.validate_only), allow_nan=False))
