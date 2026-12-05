"""Common two-stage percentage-error metric; full versus late forecast mask."""
import argparse
import csv
import json
import math
from pathlib import Path

TARGET = 'new_house_transaction_amount'
METRIC = 'two_stage_scaled_MAPE'


class ConstructionError(ValueError):
    pass


def metric(y, p, weights=None):
    if len(y) != len(p) or not len(y):
        raise ConstructionError('Empty or unequal reference/prediction vector')
    weights = [1]*len(y) if weights is None else weights
    total = math.fsum(weights)
    if total <= 0:
        raise ConstructionError('Empty scoring population')
    errors = [abs(a-b)/a if a > 0 else (0. if b == 0 else math.inf) for a, b in zip(y, p)]
    inliers = [(e, w) for e, w in zip(errors, weights) if e <= 1 and w > 0]
    inlier_weight = math.fsum(w for e, w in inliers)
    outlier_weight = math.fsum(w for e, w in zip(errors, weights) if e > 1)
    inlier_mean = math.fsum(e*w for e, w in inliers)/inlier_weight if inlier_weight else None
    q = inlier_weight/total
    ungated = 1-inlier_mean/q if q else None
    # Integer-count comparison gives the exact strict 30% boundary. Bootstrap
    # multiplicities are integer weights too; no arbitrary floating tolerance.
    gated = 10*outlier_weight > 3*total
    score = 0. if gated else ungated
    infinite = any(not math.isfinite(e) and w > 0 for e, w in zip(errors, weights))
    return {'score': score, 'gate_triggered': gated, 'outlier_fraction': outlier_weight/total,
            'inlier_fraction': q, 'inlier_mean_APE': inlier_mean, 'ungated_score': ungated,
            'mean_APE': None if infinite else math.fsum(e*w for e, w in zip(errors, weights) if w > 0)/total,
            'mean_APE_is_infinite': infinite, 'zero_target_weight': math.fsum(w for a, w in zip(y, weights) if a == 0),
            'zero_target_positive_prediction_weight': math.fsum(w for a, b, w in zip(y, p, weights) if a == 0 and b > 0),
            'rows_weight': total, 'utility_0_1': .7*score+.3}


def parse(p, columns, reference=False):
    try:
        p = Path(p)
        if not p.is_file() or p.is_symlink():
            raise ValueError('Expected a regular nonsymlink file')
        with p.open(encoding='utf-8', newline='') as f:
            rows = list(csv.reader(f, strict=True))
        if not rows or rows[0] != columns:
            raise ValueError('Expected exact UTF-8 CSV header '+','.join(columns))
        result, seen = [], set()
        for row in rows[1:]:
            if len(row) != len(columns) or not row[0] or row[0] != row[0].strip() or row[0] in seen:
                raise ValueError('Malformed row, empty or duplicate ID')
            seen.add(row[0]); result.append(dict(zip(columns, row)))
        if not result:
            raise ValueError('Empty CSV')
        return result
    except (OSError, UnicodeError, csv.Error, ValueError) as e:
        if reference:
            raise ConstructionError(str(e)) from e
        raise ValueError(str(e)) from e


def grade(submission, answer, rule, validate_only=False):
    result = {'status': 'failed', 'valid': False, 'rawScore': None, 'metric': METRIC, 'direction': 'maximize',
              'diagnostics': {'rule': rule}, 'error': None}
    try:
        truth = parse(answer, ['id', 'month', 'sector', TARGET], reference=True)
        try:
            y = [float(r[TARGET]) for r in truth]
            if any(not math.isfinite(v) or v < 0 for v in y):
                raise ValueError('Reference must be finite nonnegative amounts')
            months = sorted({r['month'] for r in truth})
            if any(len(m) != 7 or m[4] != '-' or not (m[:4]+m[5:]).isdigit() or not 1 <= int(m[5:]) <= 12 for m in months):
                raise ValueError('Invalid reference month')
            if len(months) != 12 or months[0][5:] != '08' or months[-1][5:] != '07':
                raise ValueError('Reference must cover an August-July forecast year')
            numbers = [int(m[:4])*12+int(m[5:])-1 for m in months]
            if numbers != list(range(numbers[0], numbers[0]+12)):
                raise ValueError('Reference months must be consecutive')
            sectors = sorted({r['sector'] for r in truth}, key=lambda s: int(s.split()[-1]))
            names = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
            expected = [f'{m[:4]} {names[int(m[5:])-1]}_{s}' for m in months for s in sectors]
            if [r['id'] for r in truth] != expected:
                raise ValueError('Reference grid/ID order is inconsistent')
            if [(r['month'], r['sector']) for r in truth] != [(m, s) for m in months for s in sectors]:
                raise ValueError('Reference calendar mapping is inconsistent')
            if len({r['id'] for r in truth}) != len(truth):
                raise ValueError('Duplicate reference IDs')
        except (ValueError, IndexError, TypeError) as e:
            raise ConstructionError(str(e)) from e
        rows = parse(submission, ['id', TARGET])
        if [r['id'] for r in rows] != [r['id'] for r in truth]:
            raise ValueError('Submission IDs and row order must exactly match the frozen sample')
        p = [float(r[TARGET]) for r in rows]
        if any(not math.isfinite(v) or v < 0 for v in p):
            raise ValueError('Predictions must be finite nonnegative values')
        result.update(status='passed', valid=True)
        if validate_only:
            return result
        indices = [i for i, r in enumerate(truth) if rule == 'A' or 2 <= int(r['month'][5:]) <= 7]
        selected = metric([y[i] for i in indices], [p[i] for i in indices])
        result.update(rawScore=selected['score'], diagnostics={'rule': rule, 'rows_required': len(truth),
            'rows_scored': len(indices), 'scored_months': sorted({truth[i]['month'] for i in indices}),
            'per_month': {m: metric([y[i] for i, r in enumerate(truth) if r['month'] == m],
                                   [p[i] for i, r in enumerate(truth) if r['month'] == m]) for m in months}, **selected})
    except ConstructionError as e:
        result.update(status='construction_error', valid=False, rawScore=None, error=str(e))
    except (ValueError, OverflowError) as e:
        result.update(status='failed', valid=False, rawScore=None, error=str(e))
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
