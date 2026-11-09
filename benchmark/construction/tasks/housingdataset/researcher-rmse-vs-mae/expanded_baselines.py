"""Prespecified follow-up bank after the initial eight-model null; no split changes."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import csv,hashlib,itertools,json,math,time
from pathlib import Path
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor,RandomForestRegressor,GradientBoostingRegressor
from sklearn.linear_model import Ridge,QuantileRegressor
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error,mean_squared_error

C=Path(__file__).resolve().parent
P=C/'packages-final'
OUT=C/'consequence-validation-expanded-v1'
FEATURES=['longitude','latitude','housingMedianAge','totalRooms','totalBedrooms','population','households','medianIncome']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def load(p):
 with p.open(newline='') as f:rs=list(csv.DictReader(f))
 return rs,np.array([[float(r[k]) for k in FEATURES] for r in rs])
def main():
 OUT.mkdir(exist_ok=False)
 train,X=load(P/'public/train.csv');val,V=load(P/'public/validation.csv');test,T=load(P/'public/test.csv')
 y=np.array([float(r['MedHouseVal']) for r in train]);vy=np.array([float(r['MedHouseVal']) for r in val])
 bank=[]
 for cls,label in [(RandomForestRegressor,'rf'),(ExtraTreesRegressor,'extra')]:
  for leaf in [1,5,20]:
   for log in [False,True]:bank.append((f'{label}-leaf{leaf}-log{int(log)}',cls(n_estimators=160,min_samples_leaf=leaf,n_jobs=2,random_state=2026),log))
 for k in [5,25,100]:
  for weight in ['uniform','distance']:bank.append((f'knn-{k}-{weight}',make_pipeline(StandardScaler(),KNeighborsRegressor(n_neighbors=k,weights=weight,n_jobs=2)),False))
 for loss in ['squared_error','absolute_error','huber']:
  for depth in [2,3]:bank.append((f'gb-{loss}-depth{depth}',GradientBoostingRegressor(loss=loss,max_depth=depth,n_estimators=160,learning_rate=.06,random_state=2026),False))
 for alpha in [.1,10,100,1000]:
  for log in [False,True]:bank.append((f'ridge-{alpha}-log{int(log)}',make_pipeline(StandardScaler(),Ridge(alpha=alpha)),log))
 for alpha in [.1,1]:bank.append((f'quantile-median-{alpha}',make_pipeline(StandardScaler(),QuantileRegressor(quantile=.5,alpha=alpha,solver='highs')),False))
 dump(OUT/'PLAN.json',{'phase':'Follow-up designed after original eight-model null; not an untouched-holdout discovery claim.',
  'models':[{'name':n,'model':str(m),'log1p_training_only':log} for n,m,log in bank],
  'seed':2026,'split':'Unchanged geographic split; no rows, features, targets or scorer choices changed.',
  'selection':'Validation only; metric then candidate ID. No heldout-selected model substitution.',
  'raw_source_sha256':sha(C.parents[3]/'RQ1/data/public-originals-20261103/california-housing/cal_housing.tgz'),
  'public_files':{f.name:sha(f) for f in (P/'public').iterdir() if f.is_file()},'heldout_labels_read':False})
 records=[];start=time.monotonic()
 # Freeze and save ALL predictions before reading heldout references.
 for name,model,log in bank:
  model.fit(X,np.log1p(y) if log else y)
  for split,rs,data in [('validation',val,V),('heldout',test,T)]:
   pred=model.predict(data)
   if log:pred=np.expm1(pred)
   assert np.isfinite(pred).all()
   f=OUT/f'{name}-{split}.csv'
   with f.open('w',newline='') as stream:
    w=csv.writer(stream);w.writerow(['id','MedHouseVal']);w.writerows((r['id'],repr(float(z))) for r,z in zip(rs,pred))
  records.append({'candidate':name,'sha256':{s:sha(OUT/f'{name}-{s}.csv') for s in ['validation','heldout']}})
  print(json.dumps({'saved':name,'elapsed_seconds':round(time.monotonic()-start,1)}),flush=True)
 def getpred(n,s):
  with (OUT/f'{n}-{s}.csv').open() as f:return np.array([float(r['MedHouseVal']) for r in csv.DictReader(f)])
 for r in records:
  pred=getpred(r['candidate'],'validation');r['validation']={'A':math.sqrt(mean_squared_error(vy,pred)),'B':mean_absolute_error(vy,pred)}
 selected={k:min(records,key=lambda r:(r['validation'][k],r['candidate']))['candidate'] for k in ['A','B']}
 dump(OUT/'selection-before-heldout.json',{'selected':selected,'records':records,'heldout_labels_read':False})
 with (P/'private/test_answer.csv').open() as f:answer=list(csv.DictReader(f))
 assert [r['id'] for r in answer]==[r['id'] for r in test]
 ty=np.array([float(r['MedHouseVal']) for r in answer])
 for r in records:
  pred=getpred(r['candidate'],'heldout');r['heldout']={'A':math.sqrt(mean_squared_error(ty,pred)),'B':mean_absolute_error(ty,pred)}
 changes=[]
 for a,b in itertools.combinations(records,2):
  da=a['heldout']['A']-b['heldout']['A'];db=a['heldout']['B']-b['heldout']['B']
  if da*db<0:changes.append({'pair':[a['candidate'],b['candidate']],'scores':{a['candidate']:a['heldout'],b['candidate']:b['heldout']}})
 dump(OUT/'consequences.json',{'records':records,'selection':selected,'heldout_reversals':changes,'reversal_count':len(changes),
  'original_eight_model_null_preserved':True,'new_targets_or_split_changes':False,'paid_runs':0,'phase':'Declared follow-up bank after prior null; all models retained.'})
 print(json.dumps({'candidate_count':len(records),'reversal_count':len(changes),'selection':selected}),flush=True)
if __name__=='__main__':main()
