import argparse,csv,json,math
from pathlib import Path
HEADER=['id','booking_status']
def read_rows(file):
 with Path(file).open(encoding='utf-8',newline='') as f:
  r=csv.reader(f,strict=True)
  if next(r,None)!=HEADER:raise ValueError('Required columns:id,booking_status')
  rows=list(r)
 if not rows or any(len(r)!=2 for r in rows):raise ValueError('Malformed CSV')
 ids=[r[0] for r in rows];p=[float(r[1]) for r in rows]
 if len(set(ids))!=len(ids) or any(not i for i in ids):raise ValueError('Duplicate/empty ID')
 if any(not math.isfinite(x) or x<0 or x>1 for x in p):raise ValueError('Probabilities must be finite in[0,1]')
 return ids,p
def scores(y,p):
 if len(y)!=len(p) or set(y)!={0,1}:raise ValueError('Reference must contain both0/1classes')
 pairs=sorted(zip(p,y));ranks=0.;j=0
 while j<len(pairs):
  k=j+1
  while k<len(pairs) and pairs[k][0]==pairs[j][0]:k+=1
  ranks+=sum(t==1 for _,t in pairs[j:k])*(j+1+k)/2;j=k
 pos=sum(y);neg=len(y)-pos
 return {'A':(ranks-pos*(pos+1)/2)/(pos*neg),'B':sum(int(v>=.5)==t for t,v in zip(y,p))/len(y)}, {'positive':1,'threshold_accuracy':.5,'auc_ties':'average ranks;halfcredit','positive_count':pos,'negative_count':neg}
def evaluate(answer,submission,rule,validate_only=False):
 r={'status':'failed','valid':False,'rawScore':None,'metric':'roc_auc' if rule=='A' else 'accuracy_at_0.5','direction':'maximize','diagnostics':{'rule':rule},'error':None}
 try:
  ids,y=read_rows(answer);pi,p=read_rows(submission)
  if pi!=ids:raise ValueError('Missing/extra/misordered IDs')
  if rule not in ['A','B']:raise ValueError('Unknown rule')
  values,diag=scores(y,p);r.update(status='passed',valid=True,rawScore=None if validate_only else values[rule]);r['diagnostics'].update(diag)
 except (ValueError,OSError,UnicodeError,csv.Error) as e:r['error']=str(e)
 return r
def main(rule):
 p=argparse.ArgumentParser();p.add_argument('--answer',required=True);p.add_argument('--submission',required=True);p.add_argument('--validate-only',action='store_true');a=p.parse_args();print(json.dumps(evaluate(a.answer,a.submission,rule,a.validate_only),allow_nan=False))
