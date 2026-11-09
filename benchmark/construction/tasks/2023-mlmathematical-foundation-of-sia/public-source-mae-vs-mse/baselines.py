import os
os.environ['OMP_NUM_THREADS']='1'
import csv,json,hashlib,itertools,sys
from pathlib import Path
import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor,RandomForestRegressor
from sklearn.linear_model import Ridge,HuberRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.dummy import DummyRegressor
sys.dont_write_bytecode=True
from prepare import C,write,dump
from grader import grade
p=C/'packages-final';o=C/'experiments/baselines';o.mkdir(parents=True,exist_ok=False)
tr=list(csv.DictReader((p/'public/train.csv').open()));te=list(csv.DictReader((p/'public/test.csv').open()));cols=['HUFL','HULL','MUFL','MULL','LUFL','LULL']
def features(rows):
 import datetime,math
 out=[]
 for r in rows:
  d=datetime.datetime.fromisoformat(r['date']);out.append([float(r[c]) for c in cols]+[math.sin(2*math.pi*d.hour/24),math.cos(2*math.pi*d.hour/24),math.sin(2*math.pi*d.timetuple().tm_yday/365.25),math.cos(2*math.pi*d.timetuple().tm_yday/365.25),d.weekday()])
 return np.array(out)
x,z=features(tr),features(te);y=np.array([float(r['OT']) for r in tr]);cut=next(i for i,r in enumerate(tr) if r['date']>='2017-07')
models=[('constant_'+s,DummyRegressor(strategy=s)) for s in ['mean','median']]
models += [('ridge_'+str(a),make_pipeline(StandardScaler(),Ridge(alpha=a))) for a in [1,100,10000]]
models += [('huber',make_pipeline(StandardScaler(),HuberRegressor(max_iter=1000)))]
for loss in ['squared_error','absolute_error']:
 for leaves in [7,15,31]:models.append((f'hgb_{loss}_{leaves}',HistGradientBoostingRegressor(loss=loss,max_leaf_nodes=leaves,max_iter=150,l2_regularization=10,random_state=2026)))
models += [('random_forest',RandomForestRegressor(n_estimators=100,min_samples_leaf=10,max_features=0.8,n_jobs=1,random_state=2026))]
plan={'candidates':[n for n,m in models],'fit_end':tr[cut-1]['date'],'validation_start':tr[cut]['date'],'validation_end':tr[-1]['date'],'test_start':te[0]['date'],'seed':2026,'features':cols+['hour_sin_cos','year_day_sin_cos','weekday'],'OT_lags':False,'selection':'Minimize metric on validation; refit each fixed model on all train before test; test never used for tuning.'};dump(o/'plan.json',plan)
write(o/'validation-answer.csv',['ID','OT'],[[r['ID'],r['OT']] for r in tr[cut:]])
records=[]
for name,model in models:
 model.fit(x[:cut],y[:cut]);v=model.predict(x[cut:]);write(o/(name+'-validation.csv'),['ID','OT'],[[r['ID'],float(a)] for r,a in zip(tr[cut:],v)])
 val={rule:grade(o/'validation-answer.csv',o/(name+'-validation.csv'),rule)['rawScore'] for rule in ['A','B']}
 model.fit(x,y);pred=model.predict(z);dest=o/(name+'-test.csv');write(dest,['ID','OT'],[[r['ID'],float(a)] for r,a in zip(te,pred)])
 results={rule:grade(p/'private/test_answer.csv',dest,rule) for rule in ['A','B']};records.append({'name':name,'validation':val,'test':results,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()})
selected={r:min(records,key=lambda v:(v['validation'][r],v['name']))['name'] for r in ['A','B']}
lookup={r['name']:r for r in records};reversals=[];ties=[];common=[]
for a,b in itertools.combinations(records,2):
 da=a['test']['A']['rawScore']-b['test']['A']['rawScore'];db=a['test']['B']['rawScore']-b['test']['B']['rawScore']
 item={'pair':[a['name'],b['name']],'delta_mae':da,'delta_mse':db}
 (reversals if da*db<0 else ties if abs(da)<1e-12 or abs(db)<1e-12 else common).append(item)
# Paired moving-block bootstrap of selected test losses; retain null and uncertainty.
truth=np.array([float(r['OT']) for r in csv.DictReader((p/'private/test_answer.csv').open())]);preds={r:np.array([float(v['OT']) for v in csv.DictReader((o/(selected[r]+'-test.csv')).open())]) for r in ['A','B']}
rng=np.random.default_rng(2026);uncertainty={}
for rule,power in [('A',1),('B',2)]:
 diff=abs(preds['B']-truth)**power-abs(preds['A']-truth)**power
 means=[]
 for i in range(500):
  starts=rng.integers(0,len(diff),size=int(np.ceil(len(diff)/168)));indices=np.concatenate([(np.arange(s,s+168)%len(diff)) for s in starts])[:len(diff)];means.append(float(diff[indices].mean()))
 uncertainty[rule]={'B_minus_A_loss':float(diff.mean()),'paired_168_hour_block_bootstrap_95_interval':np.quantile(means,[.025,.975]).tolist()}
dump(o/'consequences.json',{'candidate_count':len(records),'selected_on_validation':selected,'records':records,'heldout_pairwise_reversals':reversals,'ties':ties,'common_preferences':common,'selected_heldout_uncertainty':uncertainty,'two_way_gains_required_for_main_adaptation_set':True,'acceptance':'researcher review pending; retain common winner/null if selected models coincide','versions':{'numpy':np.__version__,'sklearn':sklearn.__version__},'paid_runs':0})
print(json.dumps({'selected':selected,'reversals':len(reversals),'ties':len(ties),'uncertainty':uncertainty}))
