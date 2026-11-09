import argparse,csv,json
def table(p):
 with open(p,encoding='utf-8-sig',newline='') as f:rows=list(csv.reader(f,strict=True))
 if len(rows)<2 or rows[0]!=['id','Predicted']:raise ValueError('Expected id,Predicted')
 out={}
 for row in rows[1:]:
  if len(row)!=2:raise ValueError('Wrong width')
  k,v=row
  if not k or k!=k.strip() or k in out:raise ValueError('Empty/padded/duplicate ID')
  if v not in ['0','1']:raise ValueError('Predicted must be literal integer 0 or 1; probabilities forbidden')
  out[k]=int(v)
 return out
def score(submission,answer,rule):
 r=dict(status='failed',valid=False,rawScore=None,metric='roc_auc_on_hard_predictions' if rule=='A' else 'accuracy',direction='maximize',error=None)
 try:
  p,y=table(submission),table(answer)
  if p.keys()!=y.keys():raise ValueError('Missing/extra IDs')
  npos=sum(y.values());nneg=len(y)-npos
  if not npos or not nneg:raise ValueError('Reference lacks a class: ROC AUC undefined; package requires both classes for both rules')
  tp=sum(y[k]==1 and p[k]==1 for k in y);tn=sum(y[k]==0 and p[k]==0 for k in y)
  s=.5*(tp/npos+tn/nneg) if rule=='A' else (tp+tn)/len(y)
  r.update(status='passed',valid=True,rawScore=s,diagnostics={'tp':tp,'tn':tn,'fp':nneg-tn,'fn':npos-tp,'n_positive':npos,'n_negative':nneg,'tie_credit':.5,'same_hard_predictions':True,'no_probability_auc':True,'equal_row_weights':True})
 except (OSError,ValueError,csv.Error) as e:r['error']=str(e)
 return r
def main(rule):
 p=argparse.ArgumentParser();p.add_argument('--submission',required=True);p.add_argument('--answer',required=True);a=p.parse_args();print(json.dumps(score(a.submission,a.answer,rule),allow_nan=False))
