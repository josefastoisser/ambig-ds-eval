"""Two proposed F1 rules; shared reference-derived 2x female-ADHD row weights."""
import sys
sys.dont_write_bytecode=True
import argparse,csv,json
COLUMNS=['participant_id','ADHD_Outcome','Sex_F'];NAMES={'A':'positive-class binary F1','B':'support-weighted class F1'}
def metrics(y,p):
 if not y or len(y)!=len(p):raise ValueError('Nonempty matched rows required')
 weights=[2 if a==1 and s==1 else 1 for a,s in y];total=sum(weights);columns={};a=[];b=[]
 for j,name in enumerate(COLUMNS[1:]):
  cm=[[0,0],[0,0]]
  for yy,pp,w in zip(y,p,weights,strict=True):cm[yy[j]][pp[j]]+=w
  f=[];support=[sum(row) for row in cm]
  for c in [0,1]:
   tp=cm[c][c];fp=cm[1-c][c];fn=cm[c][1-c];den=2*tp+fp+fn;f.append(2*tp/den if den else 0.)
  binary=f[1];weighted=sum(s*v for s,v in zip(support,f))/total;a.append(binary);b.append(weighted)
  columns[name]={'weighted_confusion_matrix':cm,'weighted_reference_support':support,'F1_0':f[0],'F1_1':f[1],'A':binary,'B':weighted}
 return {'A':sum(a)/2,'B':sum(b)/2,'total_weight':total,'female_ADHD_reference_rows':sum(w==2 for w in weights),'targets':columns}
def read(path):
 with open(path,encoding='utf-8-sig',newline='') as f:
  r=csv.reader(f,strict=True)
  if next(r,None)!=COLUMNS:raise ValueError('Exact header '+','.join(COLUMNS)+' required')
  rows=list(r)
 if not rows or any(len(row)!=3 or not row[0] or any(v not in ['0','1'] for v in row[1:]) for row in rows):raise ValueError('Each row needs a nonempty string ID and two hard binary labels 0 or 1')
 if len({r[0] for r in rows})!=len(rows):raise ValueError('Duplicate participant ID')
 return rows
def evaluate(answer,submission,rule,validate_only=False):
 out={'status':'failed','valid':False,'rawScore':None,'metric':NAMES[rule],'direction':'maximize','diagnostics':{'rule':rule},'error':None}
 try:
  y=read(answer);p=read(submission)
  if [r[0] for r in y]!=[r[0] for r in p]:raise ValueError('Submission IDs and order must exactly match test inputs')
  out.update(status='passed',valid=True)
  if not validate_only:
   result=metrics([[int(v) for v in row[1:]] for row in y],[[int(v) for v in row[1:]] for row in p]);out['rawScore']=result[rule];out['diagnostics'].update(result)
 except (ValueError,TypeError,KeyError,OSError,csv.Error) as exc:out['error']=str(exc)
 return out
def main(rule=None):
 p=argparse.ArgumentParser();p.add_argument('--answer',required=True);p.add_argument('--submission',required=True);p.add_argument('--validate-only',action='store_true')
 if rule is None:p.add_argument('--rule',choices=['A','B'],required=True)
 args=p.parse_args();print(json.dumps(evaluate(args.answer,args.submission,rule or args.rule,args.validate_only),allow_nan=False))
if __name__=='__main__':main()
