import argparse,csv,json,math
def table(p):
 with open(p,newline='',encoding='utf-8-sig') as f:
  r=list(csv.reader(f,strict=True))
 if not r or r[0]!=['id','MedHouseVal'] or len(r)<2:raise ValueError('Expected id,MedHouseVal')
 out={}
 for row in r[1:]:
  if len(row)!=2:raise ValueError('Wrong width')
  k,v=row
  if not k or k!=k.strip() or k in out:raise ValueError('Duplicate/padded/empty ID')
  x=float(v)
  if not math.isfinite(x):raise ValueError('Nonfinite value')
  out[k]=x
 return out
def score(submission,answer,rule):
 result=dict(status='failed',valid=False,rawScore=None,metric='rmse' if rule=='A' else 'mae',direction='minimize',error=None)
 try:
  p,y=table(submission),table(answer)
  if p.keys()!=y.keys():raise ValueError('Missing/extra IDs')
  e=[abs(p[k]-y[k]) for k in y];s=max(e)
  if not math.isfinite(s):raise ValueError('Residual overflow')
  value=s*math.sqrt(math.fsum((x/s)**2 for x in e)/len(e)) if rule=='A' and s else math.fsum(x/len(e) for x in e)
  if not math.isfinite(value):raise ValueError('Score overflow')
  result.update(status='passed',valid=True,rawScore=value,diagnostics={'rows':len(y),'equal_weights':True,'clipping':False})
 except (ValueError,OSError,csv.Error,OverflowError) as e:result['error']=str(e)
 return result
def main(rule):
 p=argparse.ArgumentParser();p.add_argument('--submission',required=True);p.add_argument('--answer',required=True);a=p.parse_args();print(json.dumps(score(a.submission,a.answer,rule),allow_nan=False))
