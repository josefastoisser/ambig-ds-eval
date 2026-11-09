#!/usr/bin/env python3
"""Shared Eye Tracking grader: same validation, references and distances for A/B."""
import argparse,csv,json,math,re
from pathlib import Path

def rows(path):
 with Path(path).open(encoding='utf-8',newline='') as f:
  r=csv.reader(f,strict=True);header=next(r);data=list(r)
 if not header or len(set(header))!=len(header) or any(len(x)!=len(header) for x in data):raise ValueError('Malformed CSV')
 return header,data

def ids(path):
 h,r=rows(path)
 if 'row_id' not in h:raise ValueError('ID manifest has no row_id')
 keys=[x[h.index('row_id')] for x in r]
 if not keys or len(set(keys))!=len(keys):raise ValueError('Empty or duplicate IDs')
 return keys

def predictions(path,expected):
 h,r=rows(path)
 if h!=['row_id','x','y']:raise ValueError('Expected exact header row_id,x,y')
 if len(r)!=len(expected):raise ValueError('Wrong row count')
 if [x[0] for x in r]!=expected:raise ValueError('row_id must match test.csv exactly in canonical order')
 out=[]
 for _,x,y in r:
  pair=(float(x),float(y))
  if not all(math.isfinite(v) for v in pair):raise ValueError('Coordinates must be finite')
  out.append(pair)
 return out

def metrics(reference,prediction):
 if len(reference)!=len(prediction) or not reference:raise ValueError('Reference/prediction length mismatch')
 ds=[math.hypot(p[0]-y[0],p[1]-y[1]) for y,p in zip(reference,prediction)]
 if not all(math.isfinite(x) for x in ds):raise ValueError('Distance outside finite float64 range')
 n=len(ds)
 return {'p10_accuracy':sum(d<10 for d in ds)/n,'mean_euclidean_pixels':math.fsum(d/n for d in ds),'n':n,'strict_hits':sum(d<10 for d in ds),'exact_boundary':sum(d==10 for d in ds)}

def evaluate(submission,answer,id_file,rule,validate_only=False):
 metric='p10_accuracy' if rule=='A' else 'mean_euclidean_pixels';direction='maximize' if rule=='A' else 'minimize'
 try:
  expected=ids(id_file);p=predictions(submission,expected)
  if validate_only:return {'status':'passed','valid':True,'rawScore':None,'metric':metric,'direction':direction,'diagnostics':{'rows':len(p)},'error':None}
  y=predictions(answer,expected);m=metrics(y,p)
  return {'status':'passed','valid':True,'rawScore':m[metric],'metric':metric,'direction':direction,'diagnostics':m,'error':None}
 except (OSError,ValueError,OverflowError,StopIteration,csv.Error) as e:
  return {'status':'failed','valid':False,'rawScore':None,'metric':metric,'direction':direction,'diagnostics':{},'error':str(e) or type(e).__name__}

def main(rule=None):
 ap=argparse.ArgumentParser();ap.add_argument('--submission',required=True);ap.add_argument('--answer',required=True);ap.add_argument('--ids',required=True);ap.add_argument('--rule',choices=['A','B'],default=rule or 'A');ap.add_argument('--validate-only',action='store_true');a=ap.parse_args()
 if rule and a.rule!=rule:ap.error('Frozen grading entry point cannot change rule')
 print(json.dumps(evaluate(a.submission,a.answer,a.ids,a.rule,a.validate_only),allow_nan=False))
if __name__=='__main__':main()

# isolated changed implementation
