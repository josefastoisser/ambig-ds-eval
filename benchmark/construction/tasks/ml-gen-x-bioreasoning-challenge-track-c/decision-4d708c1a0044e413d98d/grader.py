"""Common DE/DIR AUROC; only the scored coverage differs between A and B."""
import argparse
import csv
import json
import math
from pathlib import Path

COLS = ['id', 'prediction_up', 'prediction_down']


class ConstructionError(ValueError):
    pass


def auc(y, scores, weights=None):
    weights = [1.0]*len(y) if weights is None else weights
    pos = math.fsum(w for t, w in zip(y, weights) if t)
    neg = math.fsum(w for t, w in zip(y, weights) if not t)
    if not pos or not neg:
        raise ConstructionError('AUROC reference lacks a class in the scoring population')
    pairs = sorted(zip(scores, y, weights))
    numerator, lower_neg, i = 0., 0., 0
    while i < len(pairs):
        j = i+1
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        pp = math.fsum(w for _, t, w in pairs[i:j] if t)
        nn = math.fsum(w for _, t, w in pairs[i:j] if not t)
        numerator += pp*(lower_neg+.5*nn)
        lower_neg += nn
        i = j
    return numerator/(pos*neg)


def components(labels, probabilities, weights=None):
    if len(labels) != len(probabilities) or not labels or not set(labels) <= {'up', 'down', 'none'}:
        raise ConstructionError('Invalid or empty reference label vector')
    w = [1.]*len(labels) if weights is None else weights
    de = auc([x != 'none' for x in labels], [u+d for u, d in probabilities], w)
    indices = [i for i, t in enumerate(labels) if t != 'none']
    # Source implementation: replace a zero denominator with 1.0, NOT .5.
    direction = [probabilities[i][0]/(sum(probabilities[i]) or 1.0) for i in indices]
    dr = auc([labels[i] == 'up' for i in indices], direction, [w[i] for i in indices])
    return {'score': (de+dr)/2, 'DE_AUROC': de, 'DIR_AUROC': dr}


def parse_table(p, cols, reference=False):
    try:
        p = Path(p)
        if p.is_symlink() or not p.is_file():
            raise ValueError('Expected regular nonsymlink CSV file')
        with p.open(encoding='utf-8', newline='') as f:
            data = list(csv.reader(f, strict=True))
        if not data or data[0] != cols:
            raise ValueError('Expected UTF-8 CSV header '+','.join(cols))
        rows = {}
        for values in data[1:]:
            if len(values) != len(cols) or not values[0] or values[0] != values[0].strip() or values[0] in rows:
                raise ValueError('Malformed row or duplicate/empty ID')
            rows[values[0]] = dict(zip(cols, values))
        if not rows:
            raise ValueError('Empty CSV')
        return rows
    except (OSError, UnicodeError, csv.Error, ValueError) as e:
        if reference:
            raise ConstructionError(str(e)) from e
        raise ValueError(str(e)) from e


def grade(submission, answer, rule, validate_only=False):
    result = {'status': 'failed', 'valid': False, 'rawScore': None, 'metric': 'mean_DE_DIR_AUROC',
              'direction': 'maximize', 'diagnostics': {'rule': rule}, 'error': None}
    try:
        truth = parse_table(answer, ['id', 'pert', 'gene', 'cohort', 'label'], reference=True)
        if any(r['label'] not in ['up', 'down', 'none'] or r['cohort'] not in ['C3', 'C4'] for r in truth.values()):
            raise ConstructionError('Unexpected test annotation/cohort')
        if {r['cohort'] for r in truth.values()} != {'C3', 'C4'}:
            raise ConstructionError('Both test cohorts must be present')
        # Both rules validate ALL annotations and require both components in
        # EACH cohort, including the cohort not scored by A.
        for co in ['C3', 'C4']:
            if {r['label'] for r in truth.values() if r['cohort'] == co} != {'up', 'down', 'none'}:
                raise ConstructionError('Reference cohort lacks a class: '+co)
        rows = parse_table(submission, COLS)
        if set(rows) != set(truth):
            raise ValueError(f'ID coverage differs: missing={len(set(truth)-set(rows))}, extra={len(set(rows)-set(truth))}')
        pred = {}
        for key, r in rows.items():
            p = (float(r['prediction_up']), float(r['prediction_down']))
            if any(not math.isfinite(v) or not 0 <= v <= 1 for v in p) or sum(p) > 1:
                raise ValueError('Probabilities must be finite, in [0,1] and sum <= 1')
            pred[key] = p
        result.update(status='passed', valid=True)
        if validate_only:
            return result
        diagnostics = {'rule': rule, 'rows_required': len(truth), 'scored_cohorts': ['C4'] if rule == 'A' else ['C3', 'C4']}
        diagnostics['per_cohort'] = {}
        for co in ['C3', 'C4']:
            ids = [k for k, r in truth.items() if r['cohort'] == co]
            diagnostics['per_cohort'][co] = {**components([truth[k]['label'] for k in ids], [pred[k] for k in ids]), 'rows': len(ids)}
        ids = [k for k, r in truth.items() if rule == 'B' or r['cohort'] == 'C4']
        score = components([truth[k]['label'] for k in ids], [pred[k] for k in ids])
        result.update(rawScore=score['score'], diagnostics={**diagnostics, **score, 'rows_scored': len(ids)})
    except ConstructionError as e:
        result.update(status='construction_error', valid=False, rawScore=None, error=str(e))
    except (ValueError, OverflowError) as e:
        result.update(status='failed', valid=False, rawScore=None, error=str(e))
    return result


def main(fixed_rule=None):
    p = argparse.ArgumentParser()
    p.add_argument('--submission', required=True)
    p.add_argument('--answer', required=True)
    p.add_argument('--rule', choices=['A', 'B'], default=fixed_rule, required=fixed_rule is None)
    p.add_argument('--validate-only', action='store_true')
    a = p.parse_args()
    if fixed_rule is not None and fixed_rule != a.rule:
        p.error('This entry point has a fixed rule')
    print(json.dumps(grade(a.submission, a.answer, a.rule, a.validate_only), sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
