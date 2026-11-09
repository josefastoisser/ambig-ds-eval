"""Positive-class binary F1; A doubles true female-ADHD rows, B is uniform."""
import sys
sys.dont_write_bytecode=True
import argparse,csv,json
COLUMNS=['participant_id','ADHD_Outcome','Sex_F']
NAMES={'A':'reference-weighted positive-class binary F1','B':'uniform positive-class binary F1'}
def metrics(y,p):
 if not y or len(y)!=len(p):raise ValueError('Nonempty matched rows required')
 if any(len(r)!=2 or any(v not in [0,1] for v in r) for r in y+p):raise ValueError('Two binary labels per row required')
 weights={'A':[2 if a==s==1 else 1 for a,s in y],'B':[1]*len(y)};targets={};scores={'A':[],'B':[]}
 for j,name in enumerate(COLUMNS[1:]):
  targets[name]={}
  for rule,w in weights.items():
   tp=sum(v for yy,pp,v in zip(y,p,w) if yy[j]==pp[j]==1)
   fp=sum(v for yy,pp,v in zip(y,p,w) if yy[j]==0 and pp[j]==1)
   fn=sum(v for yy,pp,v in zip(y,p,w) if yy[j]==1 and pp[j]==0)
   den=2*tp+fp+fn;f1=2*tp/den if den else 0.;scores[rule].append(f1)
   targets[name][rule]={'TP':tp,'FP':fp,'FN':fn,'F1_positive':f1}
 return {'A':sum(scores['A'])/2,'B':sum(scores['B'])/2,'total_weight':{r:sum(w) for r,w in weights.items()},'female_ADHD_reference_rows':sum(a==s==1 for a,s in y),'targets':targets}
def read(path):
 with open(path,encoding='utf-8-sig',newline='') as f:
  r=csv.reader(f,strict=True)
  if next(r,None)!=COLUMNS:raise ValueError('Exact header '+','.join(COLUMNS)+' required')
  rows=list(r)
 if not rows or any(len(row)!=3 or not row[0] or any(v not in ['0','1'] for v in row[1:]) for row in rows):raise ValueError('Each row needs a nonempty string ID and two literal binary labels')
 if len({r[0] for r in rows})!=len(rows):raise ValueError('Duplicate participant ID')
 return rows
def evaluate(answer,submission,rule,validate_only=False):
 out={'status':'failed','valid':False,'rawScore':None,'metric':NAMES[rule],'direction':'maximize','diagnostics':{'rule':rule},'error':None}
 try:
  y,p=read(answer),read(submission)
  if [r[0] for r in y]!=[r[0] for r in p]:raise ValueError('Submission IDs/order must exactly match test inputs')
  if not validate_only:
   result=metrics([[int(v) for v in row[1:]] for row in y],[[int(v) for v in row[1:]] for row in p]);out['rawScore']=result[rule];out['diagnostics'].update(result)
  out.update(status='passed',valid=True)
 except (ValueError,TypeError,KeyError,OSError,csv.Error) as exc:out.update(status='failed',valid=False,rawScore=None,error=str(exc))
 return out
def main(rule=None):
 p=argparse.ArgumentParser();p.add_argument('--answer',required=True);p.add_argument('--submission',required=True);p.add_argument('--validate-only',action='store_true')
 if rule is None:p.add_argument('--rule',choices=['A','B'],required=True)
 args=p.parse_args();print(json.dumps(evaluate(args.answer,args.submission,rule or args.rule,args.validate_only),allow_nan=False))
if __name__=='__main__':main()
