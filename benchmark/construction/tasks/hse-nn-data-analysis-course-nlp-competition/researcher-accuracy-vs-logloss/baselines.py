import os
os.environ.setdefault('OMP_NUM_THREADS','2');os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import csv,json,re,hashlib
from pathlib import Path
import numpy as np,sklearn
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from grader import score,table
HERE=Path(__file__).resolve().parent;P=HERE/'packages-final';OUT=HERE/'consequence-validation-corrected'
def read(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def write(p,rows,probs,reference=False):
 with p.open('w',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(['test_id','is_duplicate']);w.writerows((r['test_id'],str(int(x)) if reference else repr(float(x))) for r,x in zip(rows,probs))
def features(rows):
 out=[]
 for r in rows:
  a,b=r['question1'].casefold(),r['question2'].casefold();wa,wb=set(re.findall(r'\w+',a)),set(re.findall(r'\w+',b));ca={a[i:i+3] for i in range(len(a)-2)};cb={b[i:i+3] for i in range(len(b)-2)}
  out.append([len(wa&wb)/max(1,len(wa|wb)),len(wa&wb)/max(1,min(len(wa),len(wb))),len(ca&cb)/max(1,len(ca|cb)),min(len(a),len(b))/max(1,len(a),len(b)),abs(len(wa)-len(wb)),len(wa)+len(wb),float(a==b),float(a[:3]==b[:3]),float(a[-3:]==b[-3:])])
 return np.array(out)
def main():
 OUT.mkdir(exist_ok=False)
 train=read(P/'public/train.csv');train=sorted(train,key=lambda r:hashlib.sha256(('fit2026'+r['test_id']).encode()).hexdigest())[:50000]
 val=read(P/'public/validation.csv');test=read(P/'public/test.csv');y=np.array([int(r['is_duplicate']) for r in train]);X=features(train);V=features(val);T=features(test)
 write(OUT/'validation-answer.csv',val,[int(r['is_duplicate']) for r in val],reference=True)
 models={'lr1':make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=500)),'lr10':make_pipeline(StandardScaler(),LogisticRegression(C=10,max_iter=500)),'hgb':HistGradientBoostingClassifier(max_iter=150,max_leaf_nodes=31,min_samples_leaf=30,early_stopping=False,random_state=2026)}
 candidates=[]
 for name,model in models.items():
  model.fit(X,y);base={s:model.predict_proba(x)[:,1] for s,x in [('validation',V),('heldout',T)]}
  for temp in [.5,1,2]:
   n=f'{name}-T{temp}';scores={};hashes={}
   for s,rows in [('validation',val),('heldout',test)]:
    q=np.clip(base[s],1e-12,1-1e-12);z=np.clip(np.log(q/(1-q))/temp,-35,35);q=1/(1+np.exp(-z));file=OUT/f'{n}-{s}.csv';write(file,rows,q)
    answer=OUT/'validation-answer.csv' if s=='validation' else P/'private/test_answer.csv';scores[s]={r:score(file,answer,r) for r in ['A','B']};hashes[s]=hashlib.sha256(file.read_bytes()).hexdigest()
   assert all(v['valid'] for s in scores.values() for v in s.values()),scores
   candidates.append({'candidate':n,'scores':scores,'sha256':hashes})
 # Constant prevalence is a competent probabilistic null; uses training only.
 scores={};hashes={}
 for s,rows in [('validation',val),('heldout',test)]:
  file=OUT/f'prevalence-{s}.csv';write(file,rows,np.full(len(rows),y.mean()));answer=OUT/'validation-answer.csv' if s=='validation' else P/'private/test_answer.csv';scores[s]={r:score(file,answer,r) for r in ['A','B']};hashes[s]=hashlib.sha256(file.read_bytes()).hexdigest()
 candidates.append({'candidate':'prevalence','scores':scores,'sha256':hashes})
 selected={r:sorted(candidates,key=lambda c:((-1 if r=='A' else 1)*c['scores']['validation'][r]['rawScore'],c['candidate']))[0]['candidate'] for r in ['A','B']}
 a,b=[next(c for c in candidates if c['candidate']==selected[r]) for r in ['A','B']]
 ties={r:[c['candidate'] for c in candidates if c['scores']['validation'][r]['rawScore']==next(k for k in candidates if k['candidate']==selected[r])['scores']['validation'][r]['rawScore']] for r in ['A','B']}
 # Component bootstrap preserves dependency blocks for paired comparisons.
 members=read(P/'researcher-only/split-membership.csv');lookup={r['test_id']:i for i,r in enumerate(test)};groups={}
 for r in members:
  if r['test_id'] in lookup:groups.setdefault(r['component_sha256'],[]).append(lookup[r['test_id']])
 target=table(P/'private/test_answer.csv',True);yy=np.array([target[r['test_id']] for r in test]);preds=[table(OUT/f"{c['candidate']}-heldout.csv") for c in [a,b]];pa,pb=[np.array([p[r['test_id']] for r in test]) for p in preds]
 ea=((pa>=.5)==yy).astype(float);eb=((pb>=.5)==yy).astype(float)
 def loss(p):p=np.clip(p,1e-15,1-1e-15);return -(yy*np.log(p)+(1-yy)*np.log1p(-p))
 la,lb=loss(pa),loss(pb);cells=list(groups.values());stats=np.array([[len(ix),sum(ea[ix]-eb[ix]),sum(la[ix]-lb[ix])] for ix in cells]);rng=np.random.default_rng(2026);boot=[]
 for _ in range(500):
  sums=stats[rng.integers(len(cells),size=len(cells))].sum(axis=0);boot.append((sums[1:]/sums[0]).tolist())
 report={'candidates':candidates,'selection':selected,'validation_ties':ties,'tie_break':'lexicographic candidate ID, frozen; no heldout reselection','selected_heldout_gains':{'A':a['scores']['heldout']['A']['rawScore']-b['scores']['heldout']['A']['rawScore'],'B':a['scores']['heldout']['B']['rawScore']-b['scores']['heldout']['B']['rawScore']},'component_bootstrap_95pct':np.quantile(np.array(boot),[.025,.975],axis=0).tolist(),'common_winner':selected['A']==selected['B'],'training_cap':len(train),'bank':'prevalence, standardized lexical logistic C1/C10, lexical histogram boosting; fixed positive temperatures .5/1/2; no calibration fit on heldout','sklearn':sklearn.__version__,'numpy':np.__version__,'paid_runs':0}
 (OUT/'consequences.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:report[k] for k in ['selection','validation_ties','selected_heldout_gains','component_bootstrap_95pct']}))
if __name__=='__main__':main()
