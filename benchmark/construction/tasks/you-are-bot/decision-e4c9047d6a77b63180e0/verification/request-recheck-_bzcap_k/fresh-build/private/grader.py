"""Strict participant-level LogLoss / pooled ROC AUC; Python standard library."""
import argparse
import csv
import json
import math
from pathlib import Path

META = {'A': ('binary_logloss', 'minimize'), 'B': ('binary_roc_auc', 'maximize')}
EPS = 1e-15


class ConstructionError(ValueError):
    pass


def table(path, reference=False):
    try:
        p = Path(path)
        if p.is_symlink() or not p.is_file():
            raise ValueError('Expected a regular nonsymlink CSV file')
        with p.open(encoding='utf-8', newline='') as f:
            rows = list(csv.reader(f, strict=True))
        if not rows or rows[0] != ['ID', 'is_bot']:
            raise ValueError('Expected UTF-8 CSV header ID,is_bot in that order')
        out = {}
        for row in rows[1:]:
            if len(row) != 2 or not row[0] or row[0] != row[0].strip() or row[0] in out:
                raise ValueError('Malformed row, empty or duplicate ID')
            if reference and row[1] not in ['0', '1']:
                raise ValueError('Reference labels must be binary integers')
            x = float(row[1])
            if not math.isfinite(x) or not 0 <= x <= 1:
                raise ValueError('Probability must be finite and within [0,1]')
            out[row[0]] = x
        if not out:
            raise ValueError('Empty CSV')
        return out
    except (ValueError, OSError, UnicodeError, csv.Error) as e:
        if reference:
            raise ConstructionError(str(e)) from e
        raise ValueError(str(e)) from e


def metrics(y, p):
    if len(y) != len(p) or not y or set(y) != {0, 1}:
        raise ConstructionError('Reference must contain both classes on a fixed nonempty row set')
    clipped = [max(EPS, min(1-EPS, x)) for x in p]
    loss = -math.fsum(math.log(q) if t else math.log1p(-q) for t, q in zip(y, clipped))/len(y)
    # Mann-Whitney rank-sum with average ranks for exact ties. B uses the raw
    # probabilities; only A clips. No rounding, thresholding or pair constraint.
    ordered = sorted(zip(p, y))
    rank_sum, i = 0.0, 0
    while i < len(ordered):
        j = i + 1
        while j < len(ordered) and ordered[j][0] == ordered[i][0]:
            j += 1
        rank_sum += ((i+1+j)/2) * sum(t for _, t in ordered[i:j])
        i = j
    npos = sum(y)
    auc = (rank_sum - npos*(npos+1)/2)/(npos*(len(y)-npos))
    return {'A': loss, 'B': auc}


def grade(submission, answer, rule, validate_only=False):
    metric, direction = META[rule]
    result = {'status': 'failed', 'valid': False, 'rawScore': None, 'metric': metric,
              'direction': direction, 'diagnostics': {}, 'error': None}
    try:
        truth = table(answer, reference=True)
        if set(truth.values()) != {0, 1}:
            raise ConstructionError('Reference lacks a class')
        pred = table(submission)
        if set(pred) != set(truth):
            raise ValueError(f'ID coverage differs: missing={len(set(truth)-set(pred))}, extra={len(set(pred)-set(truth))}')
        result.update(status='passed', valid=True, diagnostics={'rows': len(truth), 'rule': rule})
        if not validate_only:
            values = metrics(list(truth.values()), [pred[k] for k in truth])
            result['rawScore'] = values[rule]
            if rule == 'A':
                result['diagnostics']['utility_exp_negative_loss'] = math.exp(-values['A'])
                result['diagnostics']['clipped_rows'] = sum(x < EPS or x > 1-EPS for x in pred.values())
    except ConstructionError as e:
        result.update(status='construction_error', error=str(e), valid=False, rawScore=None)
    except (ValueError, OverflowError) as e:
        result.update(status='failed', error=str(e), valid=False, rawScore=None)
    return result


def main(fixed_rule=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--submission', required=True)
    parser.add_argument('--answer', required=True)
    parser.add_argument('--rule', choices=['A', 'B'], default=fixed_rule, required=fixed_rule is None)
    parser.add_argument('--validate-only', action='store_true')
    a = parser.parse_args()
    if fixed_rule is not None and a.rule != fixed_rule:
        parser.error('This entry point has a fixed rule')
    print(json.dumps(grade(a.submission, a.answer, a.rule, a.validate_only), allow_nan=False, sort_keys=True))


if __name__ == '__main__':
    main()
