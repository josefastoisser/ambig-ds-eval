"""Precommitted ordinary, balanced and validation-threshold models; no API calls."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='2'
import sys
sys.dont_write_bytecode=True
import csv,json,time,resource,itertools,collections
from pathlib import Path
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.utils.class_weight import compute_sample_weight
from threadpoolctl import threadpool_limits
from prepare import P,dump,sha,write_csv
from grader import metrics,evaluate
from data import NUMERIC,CLASSES
MULTIPLIERS=[.25,.5,1,2,4,8,16]
def run(root):
 start=time.monotonic();folder=root/'researcher-only/consequence-run'
 if folder.exists():raise SystemExit('Refusing existing consequence evidence')
 folder.mkdir();public=root/'public';tables={}
 for s in ['train','validation','test']:
  with (public/(s+'.csv')).open() as f:tables[s]=list(csv.DictReader(f))
 y=np.array([CLASSES.index(r['class_label']) for r in tables['train']]);yv=[r['class_label'] for r in tables['validation']]
 B=np.load(public/'signals_train.npz',allow_pickle=False)['signals'];support=B.sum(0);n=len(B);obs=np.array([B[y==c].sum(0) for c in range(3)],dtype=float);expected=np.bincount(y,minlength=3)[:,None]/n*support[None,:];chi=np.divide((obs-expected)**2,expected,out=np.zeros_like(obs),where=expected>0).sum(0);chi[(support<5)|(support>n-5)]=-np.inf
 eligible=np.flatnonzero(np.isfinite(chi));selected=np.array(sorted(eligible,key=lambda i:(-chi[i],int(i)))[:1024]);assert len(selected)>0
 X={};tickers=sorted({r['ticker_id'] for r in tables['train']})
 for s,rs in tables.items():
  if s!='train':B=np.load(public/('signals_'+s+'.npz'),allow_pickle=False)['signals']
  numeric=np.array([[float(r[c]) for c in NUMERIC] for r in rs]);ticker=np.array([[r['ticker_id']==t for t in tickers] for r in rs],dtype=float)
  X[s]=np.column_stack([numeric,ticker,B[:,selected]]).astype(np.float32)
 del B,obs,expected
 scaler=StandardScaler();Z={s:scaler.fit_transform(v) if s=='train' else scaler.transform(v) for s,v in X.items()}
 models={};prob={};fit_seconds={}
 for name,balanced,kind in [('ordinary_logistic',False,'logistic'),('balanced_logistic',True,'logistic'),('ordinary_boosting',False,'boosting'),('balanced_boosting',True,'boosting')]:
  t=time.monotonic()
  if kind=='logistic':model=LogisticRegression(C=1,max_iter=1000,class_weight='balanced' if balanced else None,random_state=2026).fit(Z['train'],y)
  else:model=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,l2_regularization=5,early_stopping=False,random_state=2026).fit(X['train'],y,sample_weight=compute_sample_weight('balanced',y) if balanced else None)
  models[name]=model;fit_seconds[name]=time.monotonic()-t;prob[name]={s:model.predict_proba(Z[s] if kind=='logistic' else X[s])[:,[list(model.classes_).index(c) for c in range(3)]] for s in ['validation','test']}
 pred={'all_None':{s:['None']*len(tables[s]) for s in ['validation','test']}};val={'all_None':metrics(yv,pred['all_None']['validation'])};threshold_choice={}
 for name,pp in prob.items():
  for m in MULTIPLIERS:
   key=name+'_minority_x'+str(m);pred[key]={s:[CLASSES[i] for i in np.argmax(p*np.array([1,m,m]),axis=1)] for s,p in pp.items()};val[key]=metrics(yv,pred[key]['validation'])
  threshold_choice[name]={rule:max(MULTIPLIERS,key=lambda m:val[name+'_minority_x'+str(m)][rule]) for rule in ['A','B']}
 # All fixed-grid predictions are retained; public selection is recorded, never retuned on private outcomes.
 chosen={r:max(val,key=lambda n:val[n][r]) for r in ['A','B']};freeze={'rule_sha256':sha(P/'rules.json'),'validation_scores':{k:{r:v[r] for r in ['A','B']} for k,v in val.items()},'threshold_choice_per_model':threshold_choice,'selected_candidate':chosen,'selected_boolean_columns':selected.tolist(),'feature_selection':'Training-only positive-count chi-square association; support >=5 and <=n-5; top1024 by descending score then original index','fit_seconds':fit_seconds,'private_labels_loaded':False,'class_tie_order':CLASSES,'all_thresholds_precommitted':MULTIPLIERS};dump(folder/'selection-frozen.json',freeze)
 for name,pp in pred.items():write_csv(folder/(name+'.csv'),['id','class_label'],[{'id':r['id'],'class_label':v} for r,v in zip(tables['test'],pp['test'],strict=True)])
 hashes={k:sha(folder/(k+'.csv')) for k in pred};dump(folder/'predictions-frozen.json',hashes)
 # FIRST private-label access occurs after all model/threshold outputs and selection are frozen.
 scores={name:{rule:evaluate(root/'private/test_answer.csv',folder/(name+'.csv'),rule) for rule in ['A','B']} for name in pred};assert all(s['valid'] for v in scores.values() for s in v.values())
 unique={}
 for n,h in hashes.items():unique.setdefault(h,n)
 pairs=[]
 for p,q in itertools.combinations(unique.values(),2):
  a=scores[p]['A']['rawScore']-scores[q]['A']['rawScore'];b=scores[p]['B']['rawScore']-scores[q]['B']['rawScore'];pairs.append({'p':p,'q':q,'A_p_minus_q':a,'B_p_minus_q':b,'strict_reversal':a*b < -1e-15,'tie_to_preference':(abs(a)<1e-12)!=(abs(b)<1e-12)})
 result={'scores':scores,'pairwise':pairs,'candidate_count':len(pred),'distinct_artifacts':len(unique),'strict_reversals':sum(v['strict_reversal'] for v in pairs),'ties_to_preferences':sum(v['tie_to_preference'] for v in pairs),'public_selection':freeze,'private_pool_winners_posthoc':{r:max(scores,key=lambda n:scores[n][r]['rawScore']) for r in ['A','B']},'artifact_hashes':hashes,'wall_seconds':time.monotonic()-start,'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024),'numerical_thread_cap':2,'agent_runs':0,'paid_calls':0,'scope':'Extended-public-training temporal holdout; not official hidden/private-final consequences. Small H/L test supports limit precision; no claim of deployable financial prediction or source feature causality.'};dump(root/'researcher-only/consequences.json',result);print(json.dumps({k:result[k] for k in ['candidate_count','distinct_artifacts','strict_reversals','ties_to_preferences','private_pool_winners_posthoc','wall_seconds','peak_rss_bytes']}))
if __name__=='__main__':
 with threadpool_limits(2):run(Path(sys.argv[1]) if len(sys.argv)>1 else P/'packages-final')
