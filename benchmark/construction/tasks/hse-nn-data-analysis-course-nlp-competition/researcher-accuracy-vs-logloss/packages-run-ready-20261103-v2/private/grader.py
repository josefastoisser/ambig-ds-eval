import argparse,csv,json,math
EPS=1e-15
def table(p,reference=False):
 with open(p,encoding='utf-8-sig',newline='') as f:r=list(csv.reader(f,strict=True))
 if len(r)<2 or r[0]!=['test_id','is_duplicate']:raise ValueError('Expected test_id,is_duplicate')
 out={}
 for row in r[1:]:
  if len(row)!=2:raise ValueError('Wrong width')
  k,v=row
  if not k or k!=k.strip() or k in out:raise ValueError('Empty/padded/duplicate ID')
  x=float(v)
  if not math.isfinite(x) or not 0<=x<=1:raise ValueError('Probability outside [0,1] or nonfinite')
  if reference and v not in ['0','1']:raise ValueError('Reference must be integer binary')
  out[k]=x
 return out
def score(submission,answer,rule):
 r=dict(status='failed',valid=False,rawScore=None,metric='accuracy_at_0.5' if rule=='A' else 'binary_log_loss',direction='maximize' if rule=='A' else 'minimize',error=None)
 try:
  p,y=table(submission),table(answer,True)
  if p.keys()!=y.keys():raise ValueError('Missing/extra IDs')
  if rule=='A':s=sum((p[k]>=.5)==bool(y[k]) for k in y)/len(y)
  else:
   q={k:min(1-EPS,max(EPS,v)) for k,v in p.items()}
   s=math.fsum(-math.log(q[k]) if y[k] else -math.log1p(-q[k]) for k in y)/len(y)
  r.update(status='passed',valid=True,rawScore=s,diagnostics={'n_rows':len(y),'threshold':'>=0.5','logloss_clip':EPS,'natural_log':True,'equal_weights':True})
 except (OSError,ValueError,csv.Error) as e:r['error']=str(e)
 return r
def main(rule):
 p=argparse.ArgumentParser();p.add_argument('--submission',required=True);p.add_argument('--answer',required=True);a=p.parse_args();print(json.dumps(score(a.submission,a.answer,rule),allow_nan=False))
