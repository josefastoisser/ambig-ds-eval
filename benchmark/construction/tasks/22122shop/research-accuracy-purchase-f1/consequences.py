import sys,os
sys.dont_write_bytecode=True
os.environ['OMP_NUM_THREADS']='2'
import json,time
import numpy as np,pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder,StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier,ExtraTreesClassifier,HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from prepare import PAIR,dump,write,sha
from grader import scores,evaluate
root=PAIR/'packages-final';out=PAIR/'experiments/baseline-v1'
if out.exists():raise SystemExit('Refusing existing experiment')
out.mkdir(parents=True);start=time.monotonic()
tr=pd.read_csv(root/'public/train.csv');va=pd.read_csv(root/'public/validation.csv');te=pd.read_csv(root/'public/test.csv')
features=[c for c in tr if c not in ['id','Revenue']];cats=['Month','VisitorType','Weekend','OperatingSystems','Browser','Region','TrafficType'];nums=[c for c in features if c not in cats]
prep=ColumnTransformer([('numeric',make_pipeline(SimpleImputer(strategy='median'),StandardScaler()),nums),('category',OneHotEncoder(handle_unknown='ignore',sparse_output=False),cats)])
x=prep.fit_transform(tr[features]);v=prep.transform(va[features]);t=prep.transform(te[features]);y=tr.Revenue.to_numpy()
models={'logistic':LogisticRegression(max_iter=500),'logistic_balanced':LogisticRegression(max_iter=500,class_weight='balanced'),'forest':RandomForestClassifier(n_estimators=120,min_samples_leaf=5,n_jobs=2,random_state=2026),'forest_balanced':RandomForestClassifier(n_estimators=120,min_samples_leaf=5,class_weight='balanced',n_jobs=2,random_state=2026),'extra':ExtraTreesClassifier(n_estimators=120,min_samples_leaf=3,n_jobs=2,random_state=2026),'boost':HistGradientBoostingClassifier(max_iter=150,max_leaf_nodes=15,random_state=2026)}
dump(out/'PLAN.json',{'models':{n:str(m) for n,m in models.items()},'threshold':.5,'threshold_tuning':False,'source_rows':12330,'seed':2026,'private_labels_read':False})
probs={'negative':(np.zeros(len(v)),np.zeros(len(t))),'positive':(np.ones(len(v)),np.ones(len(t)))}
for n,m in models.items():m.fit(x,y);probs[n]=(m.predict_proba(v)[:,1],m.predict_proba(t)[:,1])
probs['ensemble']=(np.mean([probs[n][0] for n in ['forest','extra','boost']],axis=0),np.mean([probs[n][1] for n in ['forest','extra','boost']],axis=0))
validation={};hashes={}
for n,(pv,pt) in probs.items():
 for split,frame,p in [('validation',va,pv),('heldout',te,pt)]:
  file=out/'predictions'/split/(n+'.csv');write(file,['id','Revenue'],zip(frame.id,(p>=.5).astype(int)));hashes[str(file.relative_to(out))]=sha(file)
  write(out/'probabilities'/split/(n+'.csv'),['id','probability'],zip(frame.id,p))
 validation[n]=scores(va.Revenue.tolist(),(pv>=.5).astype(int).tolist())[0]
selected={r:min(probs,key=lambda n:(-validation[n][r],n)) for r in ['A','B']}
dump(out/'selection-before-heldout.json',{'selected':selected,'validation':validation,'artifact_hashes':hashes,'private_labels_read':False})
truth=pd.read_csv(root/'private/test_answer.csv');held={}
for n in probs:
 rr={r:evaluate(root/'private/test_answer.csv',out/'predictions/heldout'/(n+'.csv'),r) for r in ['A','B']};assert all(v['valid'] for v in rr.values());held[n]={r:v['rawScore'] for r,v in rr.items()};dump(out/'dual-scores'/(n+'.json'),rr)
a,b=selected['A'],selected['B'];delta={'A':held[a]['A']-held[b]['A'],'B':held[b]['B']-held[a]['B']}
reversals=[]
for n in probs:
 for m in probs:
  if n<m and (held[n]['A']-held[m]['A'])*(held[n]['B']-held[m]['B'])<0:reversals.append([n,m])
rng=np.random.default_rng(2026);yy=truth.Revenue.to_numpy();pa=(probs[a][1]>=.5).astype(int);pb=(probs[b][1]>=.5).astype(int);boot={r:[] for r in ['A','B']}
for _ in range(1000):
 ix=rng.integers(0,len(yy),len(yy));sa=scores(yy[ix].tolist(),pa[ix].tolist())[0];sb=scores(yy[ix].tolist(),pb[ix].tolist())[0];boot['A'].append(sa['A']-sb['A']);boot['B'].append(sb['B']-sa['B'])
ci={r:np.quantile(z,[.025,.975]).tolist() for r,z in boot.items()};passed=all(delta[r]>=.01 and ci[r][0]>0 for r in ['A','B'])
report={'selected':selected,'validation_scores':validation,'heldout_scores':held,'heldout_selected_advantages':delta,'bootstrap_95':ci,'reversal_pairs':reversals,'consequence_measured':True,'consequence_validated':passed,'gate':'Bothheldoutadvantages>=.01 and positivepairedbootstraplowerbounds','common_winners':{r:[n for n in probs if held[n][r]==max(z[r] for z in held.values())] for r in ['A','B']},'threshold':.5,'threshold_tuning':False,'all_candidates_retained':True,'human_reviewed':False,'paid_agent_runs':0,'elapsed_seconds':time.monotonic()-start}
dump(out/'consequences.json',report);dump(root/'researcher-only/consequences.json',report);print(json.dumps(report,indent=2))
