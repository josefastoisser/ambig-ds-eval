"""Frozen accuracy and three-class macro F1 with literal None serialization."""
import sys
sys.dont_write_bytecode=True
import csv,json,argparse,collections
CLASSES=['H','L','None'];NAMES={'A':'accuracy','B':'three-class macro F1'}
def metrics(y,p):
 cm={a:{b:0 for b in CLASSES} for a in CLASSES}
 for a,b in zip(y,p,strict=True):cm[a][b]+=1
 f={}
 for c in CLASSES:
  tp=cm[c][c];fp=sum(cm[a][c] for a in CLASSES if a!=c);fn=sum(cm[c][a] for a in CLASSES if a!=c);den=2*tp+fp+fn;f[c]=2*tp/den if den else 0.
 return {'A':sum(cm[c][c] for c in CLASSES)/len(y),'B':sum(f.values())/3,'per_class_f1':f,'confusion_matrix':cm}
def read(path):
 with open(path,encoding='utf-8-sig',newline='') as f:
  reader=csv.reader(f,strict=True)
  if next(reader,None)!=['id','class_label']:raise ValueError('Exact header id,class_label required')
  rows=list(reader)
 if not rows or any(len(r)!=2 or not r[0] or r[1] not in CLASSES for r in rows):raise ValueError('Each row needs an ID and literal H, L or None; N/empty/null are invalid')
 if len({r[0] for r in rows})!=len(rows):raise ValueError('Duplicate submission ID')
 return rows
def evaluate(answer,submission,rule,validate_only=False):
 out=dict(status='failed',valid=False,rawScore=None,metric=NAMES[rule],direction='maximize',diagnostics={'rule':rule},error=None)
 try:
  y=read(answer);p=read(submission)
  if [r[0] for r in y]!=[r[0] for r in p]:raise ValueError('Submission IDs and order must exactly match test rows')
  out.update(status='passed',valid=True)
  if not validate_only:
   value=metrics([r[1] for r in y],[r[1] for r in p]);out['rawScore']=value[rule];out['diagnostics'].update(n_rows=len(y),class_counts=dict(collections.Counter(r[1] for r in y)),per_class_f1=value['per_class_f1'],confusion_matrix=value['confusion_matrix'])
 except (ValueError,TypeError,KeyError,OSError,csv.Error) as e:out['error']=str(e)
 return out
def main(rule=None):
 p=argparse.ArgumentParser();p.add_argument('--answer',required=True);p.add_argument('--submission',required=True);p.add_argument('--validate-only',action='store_true')
 if rule is None:p.add_argument('--rule',choices=['A','B'],required=True)
 a=p.parse_args();print(json.dumps(evaluate(a.answer,a.submission,rule or a.rule,a.validate_only),allow_nan=False))
if __name__=='__main__':main()
