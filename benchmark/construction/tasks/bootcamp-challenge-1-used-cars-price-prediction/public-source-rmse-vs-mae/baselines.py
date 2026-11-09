import os
os.environ['OMP_NUM_THREADS']='1'
import csv,json,sys,itertools
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer,TransformedTargetRegressor
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder,StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor,ExtraTreesRegressor,HistGradientBoostingRegressor
from sklearn.dummy import DummyRegressor
sys.dont_write_bytecode=True
from prepare import C,write,dump,sha,groupid
from grader import grade
from units import NUM,CAT,features
p=C/'packages-final';o=C/'experiments/baselines';o.mkdir(parents=True,exist_ok=False)
tr=list(csv.DictReader((p/'public/train.csv').open()));te=list(csv.DictReader((p/'public/test.csv').open()));membership={r['Id']:r for r in csv.DictReader((p/'researcher-only/membership.csv').open())}
x=pd.DataFrame([features(r) for r in tr]);z=pd.DataFrame([features(r) for r in te]);y=np.array([float(r['Price']) for r in tr]);fit=np.array([membership[r['Id']]['split']=='fit' for r in tr]);val=~fit
assert not ({membership[r['Id']]['group'] for i,r in enumerate(tr) if fit[i]}&{membership[r['Id']]['group'] for i,r in enumerate(tr) if val[i]});assert 'Price' not in x and 'Id' not in x

def pipeline(model):
 prep=ColumnTransformer([('numeric',make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler()),NUM),('categorical',make_pipeline(SimpleImputer(strategy='constant',fill_value='MISSING'),OneHotEncoder(handle_unknown='infrequent_if_exist',min_frequency=5,sparse_output=False)),CAT)])
 return make_pipeline(prep,model)
def check_preprocessing(model,xx):
 if hasattr(model,'named_steps'):
  pipe=model.named_steps['columntransformer'].named_transformers_['numeric'];imp=pipe.named_steps['simpleimputer'];sc=pipe.named_steps['standardscaler'];expected=np.nanmedian(xx[NUM].to_numpy(),axis=0);assert np.allclose(imp.statistics_,expected,equal_nan=True);assert sc.n_samples_seen_==len(xx)
models=[('constant_'+s,DummyRegressor(strategy=s)) for s in ['mean','median']]
for log in [False,True]:
 for a in [1,10,100]:
  m=Ridge(alpha=a);m=TransformedTargetRegressor(regressor=m,func=np.log1p,inverse_func=np.expm1) if log else m;models.append((f'ridge_{a}_log{log}',pipeline(m)))
 for family,cls in [('rf',RandomForestRegressor),('extra',ExtraTreesRegressor)]:
  for leaf in [1,5]:
   m=cls(n_estimators=100,min_samples_leaf=leaf,max_features=0.8,n_jobs=1,random_state=2026);m=TransformedTargetRegressor(regressor=m,func=np.log1p,inverse_func=np.expm1) if log else m;models.append((f'{family}_leaf{leaf}_log{log}',pipeline(m)))
 for loss in ['squared_error','absolute_error']:
  m=HistGradientBoostingRegressor(loss=loss,max_leaf_nodes=15,max_iter=100,l2_regularization=10,random_state=2026);m=TransformedTargetRegressor(regressor=m,func=np.log1p,inverse_func=np.expm1) if log else m;models.append((f'hgb_{loss}_log{log}',pipeline(m)))
plan={'candidates':[n for n,m in models],'fit_rows':int(fit.sum()),'validation_rows':int(val.sum()),'test_rows':len(te),'seed':2026,'features':list(x.columns),'targets':'Original INR-lakh Price; log1p training variants invert before scoring on unchanged prices.','selection':'Metric-minimizing validation selection then refit public train; test never tunes models.','preprocessing':'Only stateless row-level units parsing occurs before splitting; imputation, scaling and rare-category encoding fit within training stage only. Numeric medians and scaler sample counts asserted for every fitted pipeline. No target-derived imputation.','prediction_constraint':'Baseline outputs max(0,prediction) to meet shared contract; graders do not clip.','uncertainty':'Paired bootstrap of intact model/year/fuel/transmission groups.'};dump(o/'plan.json',plan)
vr=[r for i,r in enumerate(tr) if val[i]];write(o/'validation-answer.csv',['Id','Price'],[[r['Id'],r['Price']] for r in vr]);records=[]
for name,m in models:
 m.fit(x.loc[fit],y[fit]);check_preprocessing(m,x.loc[fit]);vp=np.maximum(0,m.predict(x.loc[val]));f=o/(name+'-validation.csv');write(f,['Id','Price'],[[r['Id'],float(a)] for r,a in zip(vr,vp)]);validation={r:grade(o/'validation-answer.csv',f,r) for r in ['A','B']}
 m.fit(x,y);check_preprocessing(m,x);pred=np.maximum(0,m.predict(z));f=o/(name+'-test.csv');write(f,['Id','Price'],[[r['Id'],float(a)] for r,a in zip(te,pred)]);test={r:grade(p/'private/test_answer.csv',f,r) for r in ['A','B']};assert all(v['valid'] for v in test.values());records.append({'name':name,'validation':validation,'test':test,'artifact_sha256':sha(f)})
selected={r:min(records,key=lambda v:(v['validation'][r]['rawScore'],v['name']))['name'] for r in ['A','B']};reversals=[];ties=[];common=[]
for a,b in itertools.combinations(records,2):
 da=a['test']['A']['rawScore']-b['test']['A']['rawScore'];db=a['test']['B']['rawScore']-b['test']['B']['rawScore'];item={'pair':[a['name'],b['name']],'delta_rmse':da,'delta_mae':db};(ties if abs(da)<1e-12 or abs(db)<1e-12 else reversals if da*db<0 else common).append(item)
truth=np.array([float(r['Price']) for r in csv.DictReader((p/'private/test_answer.csv').open())]);preds={r:np.array([float(v['Price']) for v in csv.DictReader((o/(selected[r]+'-test.csv')).open())]) for r in ['A','B']};rng=np.random.default_rng(2026);effects={};groups={}
for i,r in enumerate(te):groups.setdefault(groupid(r),[]).append(i)
blocks=[np.array(groups[g]) for g in sorted(groups)]
for rule in ['A','B']:
 ea=abs(preds['A']-truth);eb=abs(preds['B']-truth)
 def score(e):return np.sqrt(np.mean(e**2)) if rule=='A' else np.mean(e)
 means=[]
 for i in range(1000):
  ix=np.concatenate([blocks[j] for j in rng.integers(0,len(blocks),len(blocks))]);means.append(float(score(eb[ix])-score(ea[ix])))
 effects[rule]={'B_minus_A_score':float(score(eb)-score(ea)),'paired_group_bootstrap_95_interval':np.quantile(means,[.025,.975]).tolist()}
two_way=effects['A']['B_minus_A_score']>0 and effects['B']['B_minus_A_score']<0
dump(o/'consequences.json',{'candidate_count':len(records),'selected_on_validation':selected,'records':records,'heldout_pairwise_reversals':reversals,'ties':ties,'common_preferences':common,'selected_heldout_effects':effects,'two_way_point_gains':two_way,'preprocessing_fit_statistic_checks_passed':True,'human_reviewed':False,'versions':{'numpy':np.__version__,'pandas':pd.__version__,'sklearn':sklearn.__version__},'paid_runs':0});print(json.dumps({'selected':selected,'reversals':len(reversals),'ties':len(ties),'effects':effects,'two_way':two_way}))
