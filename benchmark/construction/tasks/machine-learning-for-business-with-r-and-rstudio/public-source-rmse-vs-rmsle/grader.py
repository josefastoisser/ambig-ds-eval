"""Shared output validity, original-dollar RMSE versus natural-log1p RMSLE."""
import argparse,csv,json,math

def grade(answer,submission,rule):
 metric={'A':'rmse_dollars','B':'rmsle_log1p'}[rule]
 try:
  def read(p):
   with open(p,newline='') as f:
    r=csv.reader(f);assert next(r)==['Id','SalePrice'],'Expected Id,SalePrice';rows=list(r)
   assert rows and all(len(x)==2 for x in rows),'Bad rows'
   d={}
   for k,v in rows:
    assert k not in d,'Duplicate Id';d[k]=float(v);assert math.isfinite(d[k]) and d[k]>=0,'Nonnegative finite values required'
   return d
  y,p=read(answer),read(submission);assert set(y)==set(p),'IDs differ'
  e=[p[k]-y[k] if rule=='A' else math.log1p(p[k])-math.log1p(y[k]) for k in y]
  scale=max(map(abs,e))
  score=scale*math.sqrt(math.fsum((v/scale)**2 for v in e)/len(e)) if scale else 0.
  assert math.isfinite(score),'Overflow'
  return dict(valid=True,status='passed',rawScore=score,metric=metric,direction='minimize',diagnostics={'rows':len(e)},error=None)
 except (AssertionError,ValueError,OSError,StopIteration,OverflowError) as e:
  return dict(valid=False,status='failed',rawScore=None,metric=metric,direction='minimize',diagnostics={},error=str(e))
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--answer');a.add_argument('--submission');a.add_argument('--rule',choices=['A','B']);a.add_argument('--validate-only',action='store_true');x=a.parse_args();print(json.dumps(grade(x.answer,x.submission,x.rule),allow_nan=False))
