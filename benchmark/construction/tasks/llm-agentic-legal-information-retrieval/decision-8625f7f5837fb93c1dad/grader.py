"""Strict shared submission validation with source-order citation cap checks."""
import argparse
import csv
import json
from pathlib import Path
import re

class Invalid(ValueError):pass

def citations(value):
    # Original evaluator: character cap, raw split-part cap, THEN normalization/set.
    if len(value)>10000:raise Invalid('predicted_citations exceeds 10000 characters')
    parts=value.split(';')
    if len(parts)>200:raise Invalid('predicted_citations exceeds 200 semicolon parts before deduplication')
    return {re.sub(r'\s+',' ',x.strip()) for x in parts if x.strip()}

def per_query(p,g,rule):
    if rule not in ['A','B']:raise ValueError('Unknown rule')
    if not g:return 1. if rule=='B' or not p else 0.
    tp=len(p&g);fn=len(g-p);fp=len(p-g)
    return 2*tp/(2*tp+fn+(fp if rule=='A' else 0))

def load(p,answer=False):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:
        rd=csv.reader(f,strict=True);head=next(rd,None)
        expected=['query_id','gold_citations' if answer else 'predicted_citations']
        if head!=expected:raise Invalid('Expected header '+','.join(expected))
        rows={}
        for r in rd:
            if len(r)!=2 or not r[0] or r[0] in rows:raise Invalid('Malformed row, blank or duplicate query_id')
            rows[r[0]]=citations(r[1])
        if not rows:raise Invalid('Empty submission')
        return rows

def grade(answer,submission,rule,validate_only=False):
    base={'rawScore':None,'metric':'citation_set_F1' if rule=='A' else 'FP_ignored_set_overlap',
          'direction':'maximize','diagnostics':{'rule':rule},'error':None}
    try:g=load(answer,True)
    except Exception as e:return {**base,'status':'construction_error','valid':False,'error':str(e)}
    try:
        p=load(submission)
        if p.keys()!=g.keys():raise Invalid('Missing or extra query IDs')
        values=[per_query(p[i],gold,rule) for i,gold in g.items()]
        return {**base,'status':'passed','valid':True,'rawScore':None if validate_only else sum(values)/len(values),
                'diagnostics':{'rule':rule,'n_queries':len(values),'per_query':None if validate_only else dict(zip(g,values))}}
    except (ValueError,csv.Error,OSError,UnicodeError) as e:
        return {**base,'status':'failed','valid':False,'error':str(e)}

def main(rule=None):
    p=argparse.ArgumentParser();p.add_argument('--answer',required=True);p.add_argument('--submission',required=True)
    p.add_argument('--validate-only',action='store_true')
    if rule is None:p.add_argument('--rule',choices=['A','B'],required=True)
    a=p.parse_args();print(json.dumps(grade(a.answer,a.submission,rule or a.rule,a.validate_only),allow_nan=False))

if __name__=='__main__':main()
