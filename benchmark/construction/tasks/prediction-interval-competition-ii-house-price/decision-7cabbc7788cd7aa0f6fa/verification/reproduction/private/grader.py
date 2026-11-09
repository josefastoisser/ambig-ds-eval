"""The same 90%-nominal Winkler loss on all rows or historical rows."""
import argparse
import csv
import math
import json
from pathlib import Path
COLUMNS=['id','pi_lower','pi_upper']

def read_submission(file):
    with Path(file).open(encoding='utf-8-sig',newline='') as f:
        r=csv.reader(f,strict=True)
        if next(r,None)!=COLUMNS:raise ValueError('Expected exact header id,pi_lower,pi_upper')
        rows=list(r)
    if not rows or any(len(row)!=3 or not row[0] for row in rows):raise ValueError('Empty or malformed interval rows')
    ids=[r[0] for r in rows]
    if len(set(ids))!=len(ids):raise ValueError('Duplicate ID')
    lower=[float(r[1]) for r in rows];upper=[float(r[2]) for r in rows]
    if any(not math.isfinite(x) for x in lower+upper):raise ValueError('Nonfinite bound')
    if any(l>u for l,u in zip(lower,upper)):raise ValueError('Crossed bounds')
    return ids,lower,upper

def losses(y,l,u):
    result=[(b-a)+20*max(a-t,0)+20*max(t-b,0) for t,a,b in zip(y,l,u)]
    if not result or any(not math.isfinite(x) for x in result):raise ValueError('Unrepresentable/nonempty loss required')
    return result

def metrics(y,l,u,historical,rule):
    if rule not in ['A','B']:raise ValueError('Unknown rule')
    w=losses(y,l,u);covered=[a<=t<=b for t,a,b in zip(y,l,u)]
    def summary(indices):
        return dict(n=len(indices),mean_winkler_loss=math.fsum(w[i]/len(indices) for i in indices) if indices else None,
            covered_count=sum(covered[i] for i in indices),empirical_coverage=sum(covered[i] for i in indices)/len(indices) if indices else None)
    all_rows=list(range(len(y)));old=[i for i,b in enumerate(historical) if b];new=[i for i,b in enumerate(historical) if not b]
    groups=dict(all=summary(all_rows),historical=summary(old),newer=summary(new));selected=groups['all' if rule=='A' else 'historical']
    if not selected['n']:raise ValueError('Scoring population empty')
    return selected['mean_winkler_loss'],dict(rule=rule,scored_population='all' if rule=='A' else 'historical',scored_rows=selected['n'],
        submitted_rows=len(y),strata=groups,oriented_score=-selected['mean_winkler_loss'],coverage_gate=False)

def evaluate(answer,submission,rule,validate_only=False):
    out=dict(status='failed',valid=False,rawScore=None,metric='mean_90pct_Winkler_loss',direction='minimize',diagnostics={'rule':rule},error=None)
    try:
        if rule not in ['A','B']:raise ValueError('Unknown rule')
        with Path(answer).open(encoding='utf-8',newline='') as f:ref=list(csv.DictReader(f))
        ids,l,u=read_submission(submission)
        if ids!=[r['id'] for r in ref]:raise ValueError('All sample IDs/order required, including unscored newer IDs')
        y=[float(r['sale_price']) for r in ref];h=[r['historical']=='1' for r in ref]
        if any(not math.isfinite(v) for v in y) or any(r['historical'] not in ['0','1'] for r in ref):raise ValueError('Invalid reference')
        losses(y,l,u)  # Reject unrepresentable arithmetic under both validation and grading.
        if not validate_only:
            value,diag=metrics(y,l,u,h,rule);out.update(rawScore=value,diagnostics=diag)
        out.update(status='passed',valid=True)
    except (OSError,ValueError,KeyError,TypeError,OverflowError,UnicodeError,csv.Error) as exc:out.update(status='failed',valid=False,rawScore=None,error=str(exc))
    return out

def main(rule):
    p=argparse.ArgumentParser();p.add_argument('--answer',required=True);p.add_argument('--submission',required=True);p.add_argument('--validate-only',action='store_true');a=p.parse_args()
    print(json.dumps(evaluate(a.answer,a.submission,rule,a.validate_only),allow_nan=False))
