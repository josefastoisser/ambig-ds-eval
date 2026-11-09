import os
os.environ.setdefault('OMP_NUM_THREADS','2');os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import csv,json,hashlib
from pathlib import Path
import numpy as np,sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score,roc_auc_score,balanced_accuracy_score
from prepare import HERE,FEATURES,write,sha,js
from grader import score,table
P=HERE/'packages-final';OUT=HERE/'consequence-validation'
def read(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def features(rs):return np.array([[int(r[k]=='Present') if k=='famhist' else float(r[k]) for k in FEATURES] for r in rs])
def main():
 OUT.mkdir(exist_ok=False)
 train,val,test=[read(P/'public'/f'{k}.csv') for k in ['train','validation','test']];X,V,T=map(features,[train,val,test]);y=np.array([int(r['chd']) for r in train])
 va=OUT/'validation-answer.csv';write(va,['id','Predicted'],[{'id':r['id'],'Predicted':r['chd']} for r in val]);models={}
 for c in [.1,1,10]:
  for weight in [None,'balanced']:models[f'logistic-C{c}-{weight}']=make_pipeline(StandardScaler(),LogisticRegression(C=c,class_weight=weight,max_iter=1000,random_state=2026))
 for weight in [None,'balanced']:models[f'forest-{weight}']=RandomForestClassifier(n_estimators=200,min_samples_leaf=5,max_features='sqrt',class_weight=weight,random_state=2026,n_jobs=2)
 js(OUT/'bank.json',{'model_names':list(models),'thresholds':[.25,.35,.5,.65],'constants':[0,1],'selection':'validation only, metric then lexicographic ID','refit':False,'seed':2026,'training_resampling':False})
 candidates=[]
 def save(name,probs,threshold=None):
  scores={};hashes={}
  for split,rs in [('validation',val),('heldout',test)]:
   hard=np.asarray(probs[split],dtype=int) if threshold is None else (probs[split]>=threshold).astype(int)
   file=OUT/f'{name}-{split}.csv';write(file,['id','Predicted'],[{'id':r['id'],'Predicted':str(int(z))} for r,z in zip(rs,hard)])
   answer=va if split=='validation' else P/'private/test_answer.csv';scores[split]={k:score(file,answer,k) for k in ['A','B']};hashes[split]=sha(file)
   assert all(x['valid'] for x in scores[split].values())
   ref=table(answer);yy=np.array([ref[r['id']] for r in rs])
   assert abs(roc_auc_score(yy,hard)-scores[split]['A']['rawScore'])<1e-12
   assert abs(balanced_accuracy_score(yy,hard)-scores[split]['A']['rawScore'])<1e-12
   assert abs(accuracy_score(yy,hard)-scores[split]['B']['rawScore'])<1e-12
  candidates.append({'candidate':name,'scores':scores,'sha256':hashes})
 for constant in [0,1]:save(f'constant-{constant}',{'validation':np.full(len(val),constant),'heldout':np.full(len(test),constant)})
 for name,model in models.items():
  model.fit(X,y);probs={'validation':model.predict_proba(V)[:,1],'heldout':model.predict_proba(T)[:,1]}
  for threshold in [.25,.35,.5,.65]:save(f'{name}-t{threshold}',probs,threshold)
 selected={k:sorted(candidates,key=lambda r:(-r['scores']['validation'][k]['rawScore'],r['candidate']))[0]['candidate'] for k in ['A','B']}
 a,b=[next(r for r in candidates if r['candidate']==selected[k]) for k in ['A','B']];ties={k:[r['candidate'] for r in candidates if r['scores']['validation'][k]['rawScore']==next(r for r in candidates if r['candidate']==selected[k])['scores']['validation'][k]['rawScore']] for k in ['A','B']}
 ref=table(P/'private/test_answer.csv');yy=np.array([ref[r['id']] for r in test]);pa,pb=[table(OUT/f"{r['candidate']}-heldout.csv") for r in [a,b]];pa,pb=[np.array([p[r['id']] for r in test]) for p in [pa,pb]]
 rng=np.random.default_rng(2026);neg=np.flatnonzero(yy==0);pos=np.flatnonzero(yy==1);boot=[]
 for _ in range(2000):
  ni=rng.choice(neg,size=len(neg),replace=True);pi=rng.choice(pos,size=len(pos),replace=True);ix=np.r_[ni,pi]
  ga=.5*(np.mean(pa[pi]-pb[pi])+np.mean(pb[ni]-pa[ni]));gb=np.mean((pb[ix]==yy[ix]).astype(float)-(pa[ix]==yy[ix]).astype(float));boot.append([ga,gb])
 gains={k:(a if k=='A' else b)['scores']['heldout'][k]['rawScore']-(b if k=='A' else a)['scores']['heldout'][k]['rawScore'] for k in ['A','B']}
 ci=np.quantile(np.array(boot),[.025,.975],axis=0).tolist()
 report={'candidates':candidates,'selection':selected,'validation_ties':ties,'common_validation_optima':sorted(set(ties['A'])&set(ties['B'])),'selected_heldout_gains':gains,'bootstrap_columns':['A hard ROC AUC gain of A selection','B accuracy gain of B selection'],'stratified_patient_bootstrap_95pct':ci,'bootstrap_replicates':2000,'common_selected_winner':selected['A']==selected['B'],'two_way_positive_point_gains':all(v>0 for v in gains.values()),'two_way_positive_interval_lower_bounds':all(v>0 for v in ci[0]),'independent_sklearn_cross_scoring_passed':True,'holdout_reselection':False,'probability_rank_auc_used':False,'sklearn':sklearn.__version__,'numpy':np.__version__,'paid_runs':0}
 js(OUT/'consequences.json',report);print(json.dumps({k:report[k] for k in ['selection','validation_ties','common_validation_optima','selected_heldout_gains','stratified_patient_bootstrap_95pct']}))
if __name__=='__main__':main()
