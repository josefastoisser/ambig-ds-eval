"""Safe strict-JSON FLARES grader; shared source-compatible A/B assignment."""
import argparse
import csv
import json
from pathlib import Path
from core import evaluate, load_table


def grade(submission, answer, rule, texts=None, validate_only=False):
    result = dict(status='failed', valid=False, rawScore=None,
                  metric='typed_span_pooled_micro_f1_partial_' + ('0.5' if rule == 'A' else '0'),
                  direction='maximize', diagnostics={'rule': rule}, error=None)
    try:
        pred = load_table(submission)
        if texts:
            inputs = load_table(texts, False)
            if pred.keys() != inputs.keys() or any(pred[k]['TEXT'] != inputs[k]['TEXT'] for k in inputs):
                raise ValueError('Submission ID/TEXT mismatch')
    except (OSError, ValueError, TypeError, UnicodeError, csv.Error, RecursionError) as e:
        return {**result, 'errorKind': 'submission_error', 'error': str(e)}
    try:
        ref = load_table(answer)
        if texts and (ref.keys() != inputs.keys() or any(ref[k]['TEXT'] != inputs[k]['TEXT'] for k in inputs)):
            raise ValueError('Reference ID/TEXT mismatch')
    except (OSError, ValueError, TypeError, UnicodeError, csv.Error, RecursionError) as e:
        return {**result, 'status': 'failed', 'errorKind': 'reference_error', 'error': str(e)}
    try:
        all_scores, total, _ = evaluate(pred, ref)
        return {**result, 'status': 'passed', 'valid': True,
                'rawScore': None if validate_only else all_scores[rule],
                'diagnostics': {'rule': rule, 'counts': total, 'bothScores': all_scores,
                                'validationOnly': validate_only}}
    except (ValueError, TypeError) as e:
        return {**result, 'errorKind': 'submission_error', 'error': str(e)}


def main(rule=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--submission', required=True)
    parser.add_argument('--answer', required=True)
    parser.add_argument('--texts')
    parser.add_argument('--validate-only', action='store_true')
    if rule is None:
        parser.add_argument('--rule', choices=['A', 'B'], required=True)
    args = parser.parse_args()
    print(json.dumps(grade(args.submission, args.answer, rule or args.rule,
                           args.texts, args.validate_only), allow_nan=False))


if __name__ == '__main__':
    main()
