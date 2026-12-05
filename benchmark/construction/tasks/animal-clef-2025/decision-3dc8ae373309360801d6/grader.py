"""Strict local submission contract; scoring retains the recovered evaluator's components."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from official_evaluator import BAKS, BAUS


def evaluate(answer, submission, rule, validate_only=False):
    metric = 'species-macro ' + ('sqrt(BAKS*BAUS)' if rule == 'A' else '(BAKS+BAUS)/2')
    out = dict(status='failed', valid=False, rawScore=None, metric=metric,
               direction='maximize', diagnostics={'rule': rule}, error=None)
    try:
        truth = pd.read_csv(answer, dtype=str, keep_default_na=False)
        pred = pd.read_csv(submission, dtype=str, keep_default_na=False)
        if list(pred.columns) != ['image_id', 'identity']:
            raise ValueError('Expected exactly image_id,identity')
        if pred.image_id.tolist() != truth.image_id.tolist() or pred.image_id.duplicated().any():
            raise ValueError('IDs must match sample_submission.csv exactly, including order')
        if not pred.identity.str.fullmatch(r'(LynxID2025|SalamanderID2025|SeaTurtleID2022)_.+|new_individual').all():
            raise ValueError('Empty or malformed identity')
        # The official notebook accidentally validates solution rather than prediction
        # prefixes. This wrapper fixes input validation only; components are unchanged.
        out.update(status='passed', valid=True)
        if validate_only:
            return out
        unknown = truth.loc[truth.new_identity == 'True', 'identity'].unique()
        components = {}
        scores = []
        for dataset, rows in truth.groupby('dataset'):
            p = pred.loc[rows.index, 'identity'].to_numpy()
            k = BAKS(rows.identity.to_numpy(), p, unknown)
            u = BAUS(rows.identity.to_numpy(), p, unknown, 'new_individual')
            k = 0.0 if np.isnan(k) else float(k)
            u = 0.0 if np.isnan(u) else float(u)
            s = float(np.sqrt(k*u) if rule == 'A' else (k+u)/2)
            components[dataset] = dict(BAKS=k, BAUS=u, combined=s)
            scores.append(s)
        out.update(rawScore=float(np.mean(scores)), diagnostics=dict(rule=rule, species=components))
    except Exception as exc:
        out.update(status='failed', valid=False, rawScore=None, error=str(exc))
    return out


def main(rule=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--answer', required=True)
    ap.add_argument('--submission', required=True)
    ap.add_argument('--rule', choices=['A', 'B'], default=rule or 'A')
    ap.add_argument('--validate-only', action='store_true')
    a = ap.parse_args()
    print(json.dumps(evaluate(a.answer, a.submission, a.rule, a.validate_only), allow_nan=False))


if __name__ == '__main__':
    main()
