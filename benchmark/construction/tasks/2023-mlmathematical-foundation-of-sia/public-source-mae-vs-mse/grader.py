import argparse,csv,json,math

def grade(answer,submission,rule):
 metric={'A':'mae','B':'mse'}[rule]
 try:
  def read(p):
   with open(p,newline='') as f:
    r=csv.reader(f);assert next(r)==['ID','OT'],'Expected ID,OT';rows=list(r)
   assert rows and all(len(x)==2 for x in rows),'Bad rows'
   d={}
   for k,v in rows:
    assert k not in d,'Duplicate ID';d[k]=float(v);assert math.isfinite(d[k]),'Nonfinite value'
   return d
  y,p=read(answer),read(submission);assert set(y)==set(p),'IDs differ'
  e=[abs(p[k]-y[k]) for k in y]
  assert all(math.isfinite(v) for v in e),'Residual overflow'
  scale=max(e)
  relative_square=math.fsum((v/scale)**2/len(e) for v in e) if scale else 0.
  mse=(scale*relative_square)*scale
  mae=math.fsum(v/len(e) for v in e)
  # A single shared validity decision, including representability of BOTH scores.
  assert math.isfinite(mae) and math.isfinite(mse),'Error moments overflow under shared validity policy'
  s=mae if rule=='A' else mse
  return dict(valid=True,status='passed',rawScore=s,metric=metric,direction='minimize',diagnostics={'rows':len(e)},error=None)
 except (AssertionError,ValueError,OSError,StopIteration,OverflowError) as e:
  return dict(valid=False,status='failed',rawScore=None,metric=metric,direction='minimize',diagnostics={},error=str(e))
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--answer');a.add_argument('--submission');a.add_argument('--rule',choices=['A','B']);a.add_argument('--validate-only',action='store_true');x=a.parse_args();print(json.dumps(grade(x.answer,x.submission,x.rule),allow_nan=False))
