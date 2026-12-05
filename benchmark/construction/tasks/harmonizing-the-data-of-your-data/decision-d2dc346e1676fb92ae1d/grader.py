"""Age-only canonical set F1, binary or endpoint-relative fractional matching."""
import argparse
import csv
import json
import math
from pathlib import Path
from age_parser import canonical_values


def weight(a, b, rule):
    if a == b: return 1.
    if rule == 'A' or a[0] != 'interval' or b[0] != 'interval': return 0.
    def h(x, y): return float(min(x, y)/max(x, y)) if max(x, y)>0 else 1.
    return .5*(h(a[1], b[1])+h(a[2], b[2]))


def maximum_mass(weights):
    """Rectangular Hungarian assignment, with optional zero-weight matches."""
    if not weights or not weights[0]: return 0.
    if len(weights) > len(weights[0]): weights = [list(x) for x in zip(*weights)]
    n, m = len(weights), len(weights[0])
    u = [0.]*(n+1); v = [0.]*(m+1); p = [0]*(m+1); way = [0]*(m+1)
    for i in range(1, n+1):
        p[0] = i; j0 = 0; minv = [float('inf')]*(m+1); used = [False]*(m+1)
        while True:
            used[j0] = True; i0 = p[j0]; delta = float('inf'); j1 = 0
            for j in range(1, m+1):
                if used[j]: continue
                cur = -weights[i0-1][j-1]-u[i0]-v[j]
                if cur < minv[j]: minv[j] = cur; way[j] = j0
                if minv[j] < delta: delta = minv[j]; j1 = j
            for j in range(m+1):
                if used[j]: u[p[j]] += delta; v[j] -= delta
                else: minv[j] -= delta
            j0 = j1
            if p[j0] == 0: break
        while True:
            j1 = way[j0]; p[j0] = p[j1]; j0 = j1
            if j0 == 0: break
    return math.fsum(weights[p[j]-1][j-1] for j in range(1,m+1) if p[j])


def study_score(pred, ref, rule):
    p, r = list(canonical_values(pred)), list(canonical_values(ref))
    if not p or not r: return (1. if not p and not r else 0.), dict(predicted=len(p), reference=len(r), mass=0., numeric_reference=any(x[0]=='interval' for x in r))
    mass = float(len(set(p)&set(r))) if rule == 'A' else maximum_mass([[weight(a,b,rule) for b in r] for a in p])
    return 2*mass/(len(p)+len(r)), dict(predicted=len(p), reference=len(r), mass=mass, numeric_reference=any(x[0]=='interval' for x in r))


def unique_object(pairs):
    d = {}
    for k,v in pairs:
        if k in d: raise ValueError('Duplicate JSON key')
        d[k] = v
    return d


def read_predictions(file):
    with Path(file).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f, strict=True)
        if next(reader,None) != ['PXD','prediction']: raise ValueError('Required header PXD,prediction')
        rows = list(reader)
    if not rows or any(len(r)!=2 for r in rows): raise ValueError('Empty or malformed CSV')
    ids = [r[0] for r in rows]
    if any(not x for x in ids) or len(set(ids))!=len(ids): raise ValueError('Missing or duplicate PXD')
    output = {}
    for pxd,text in rows:
        values = json.loads(text,object_pairs_hook=unique_object,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))
        canonical_values(values); output[pxd]=values
    return output


def evaluate(answer, submission, rule, validate_only=False):
    result = dict(status='failed',valid=False,rawScore=None,metric='age_binary_set_f1' if rule=='A' else 'age_fractional_set_f1',direction='maximize',diagnostics={'rule':rule},error=None)
    try:
        if rule not in ['A','B']: raise ValueError('Unknown rule')
        reference = json.loads(Path(answer).read_text()); prediction = read_predictions(submission)
        if list(prediction)!=list(reference): raise ValueError('Missing, extra or misordered PXD; use sample order')
        details = {pxd:dict(score=(v:=study_score(prediction[pxd],ref,rule))[0],**v[1]) for pxd,ref in reference.items()}
        numeric = [v['score'] for v in details.values() if v['numeric_reference']]
        other = [v['score'] for v in details.values() if not v['numeric_reference']]
        result.update(status='passed',valid=True,rawScore=None if validate_only else math.fsum(v['score'] for v in details.values())/len(details))
        if not validate_only: result['diagnostics'].update(studies=len(details),per_study=details,numeric_affected_studies=len(numeric),numeric_affected_mean=math.fsum(numeric)/len(numeric) if numeric else None,other_studies=len(other),other_mean=math.fsum(other)/len(other) if other else None)
    except (ValueError,TypeError,OSError,UnicodeError,csv.Error,OverflowError) as e: result['error']=str(e)
    return result


def main(rule):
    p=argparse.ArgumentParser();p.add_argument('--answer',required=True);p.add_argument('--submission',required=True);p.add_argument('--validate-only',action='store_true');a=p.parse_args()
    print(json.dumps(evaluate(a.answer,a.submission,rule,a.validate_only),allow_nan=False))
