import json,csv,itertools,io,zipfile
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.metrics import f1_score,accuracy_score
from prepare import PAIR,RAW,dump,write,inv
from grader import scores,evaluate

def verify(root):
 b=json.loads((root/'researcher-only/BUILD.json').read_text())
 for name,key in [('public','publicFiles'),('private','privateFiles')]:assert inv(root/name)==b[key]
 for y in [[0,1],[0,0,1,1],[0,0,0,1]]:
  for p in itertools.product([0,1],repeat=len(y)):
   s,_=scores(y,p);assert s['A']==f1_score(y,p,zero_division=0) and s['B']==accuracy_score(y,p)
 splits=json.loads((root/'researcher-only/splits.json').read_text());assert sum(map(len,splits.values()))==12330
 with zipfile.ZipFile(RAW) as z:d=pd.read_csv(z.open('online_shoppers_intention.csv'),dtype=str)
 features=[c for c in d if c!='Revenue'];seen=set();groups=set()
 for name,ix in splits.items():
  assert not seen&set(ix);seen|=set(ix)
  sig={tuple(r) for r in d.iloc[ix][features].to_numpy()};assert not sig&groups;groups|=sig
  p=pd.read_csv(root/'public'/('test.csv' if name=='heldout' else name+'.csv'),dtype=str)
  assert p[features].to_numpy().tolist()==d.iloc[ix][features].to_numpy().tolist()
  if name!='heldout':assert p.Revenue.tolist()==['1' if v=='TRUE' else '0' for v in d.iloc[ix].Revenue]
  else:assert 'Revenue' not in p
 ans=list(csv.reader((root/'private/test_answer.csv').open()));ids=[r[0] for r in ans[1:]];y=[int(r[1]) for r in ans[1:]]
 assert y==[int(v=='TRUE') for v in d.iloc[splits['heldout']].Revenue]
 for name,pred in [('perfect',y),('zero',[1-v for v in y])]:write(root/'researcher-only'/(name+'.csv'),['id','Revenue'],zip(ids,pred))
 refs={n:{r:evaluate(root/'private/test_answer.csv',root/f,r) for r in ['A','B']} for n,f in [('sample','public/sample_submission.csv'),('perfect','researcher-only/perfect.csv'),('zero','researcher-only/zero.csv')]}
 bad={};base=list(csv.reader((root/'public/sample_submission.csv').open()))
 for name,mut in [('missing',lambda a:a.pop()),('duplicate',lambda a:a.__setitem__(2,a[1][:])),('probability',lambda a:a[1].__setitem__(1,'.5')),('nan',lambda a:a[1].__setitem__(1,'NaN')),('header',lambda a:a[0].__setitem__(1,'wrong'))]:
  rows=[r[:] for r in base];mut(rows);f=root/'researcher-only/validation-fixtures'/name/'bad.csv';write(f,rows[0],rows[1:]);bad[name]=1
  for rule in ['A','B']:assert evaluate(root/'private/test_answer.csv',f,rule)['rawScore'] is None
 dump(root/'researcher-only/checks.json',{'ok':True,'all12330_sessions_retained':True,'duplicate_groups_disjoint':True,'labels_unchanged':True,'threshold':.5,'independent_sklearn_checks':True,'reference_scores':refs,'invalid_submissions_rejected':list(bad)})
if __name__=='__main__':verify(PAIR/'packages-run-ready-20261103-v2')
