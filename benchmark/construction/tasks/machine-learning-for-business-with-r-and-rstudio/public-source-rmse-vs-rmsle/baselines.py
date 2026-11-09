import os
os.environ['OMP_NUM_THREADS']='1'
import csv,json,hashlib,sys,itertools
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
from prepare import C,write,dump
from grader import grade
p=C/'packages-final';o=C/'experiments/baselines';o.mkdir(parents=True,exist_ok=False)
tr=pd.read_csv(p/'public/train.csv');te=pd.read_csv(p/'public/test.csv');y=tr.SalePrice.to_numpy();x=tr.drop(columns=['Id','SalePrice']);z=te.drop(columns=['Id']);num=x.select_dtypes(include='number').columns.tolist();cat=[k for k in x if k not in num]
def pipeline(model):
 prep=ColumnTransformer([('numeric',make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler()),num),('categorical',make_pipeline(SimpleImputer(strategy='constant',fill_value='MISSING'),OneHotEncoder(handle_unknown='ignore',sparse_output=False)),cat)])
 return make_pipeline(prep,model)
models=[('constant_'+s,DummyRegressor(strategy=s)) for s in ['mean','median']]
for log in [False,True]:
 for a in [1,10,100]:
  m=Ridge(alpha=a);m=TransformedTargetRegressor(regressor=m,func=np.log1p,inverse_func=np.expm1) if log else m;models.append((f'ridge_{a}_log{log}',pipeline(m)))
 for family,cls in [('rf',RandomForestRegressor),('extra',ExtraTreesRegressor)]:
  for leaf in [1,5]:
   m=cls(n_estimators=150,min_samples_leaf=leaf,max_features=0.8,n_jobs=1,random_state=2026);m=TransformedTargetRegressor(regressor=m,func=np.log1p,inverse_func=np.expm1) if log else m;models.append((f'{family}_leaf{leaf}_log{log}',pipeline(m)))
 for leaves in [7,15]:
  m=HistGradientBoostingRegressor(max_leaf_nodes=leaves,max_iter=150,l2_regularization=10,random_state=2026);m=TransformedTargetRegressor(regressor=m,func=np.log1p,inverse_func=np.expm1) if log else m;models.append((f'hgb_{leaves}_log{log}',pipeline(m)))
plan={'candidates':[n for n,m in models],'fit_rows':934,'validation_rows':234,'test_rows':292,'seed':2026,'features':list(x.columns),'id_excluded':True,'targets':'Original dollar targets unchanged; log1p training variants invert back to dollars for both graders.','selection':'Minimize metric on fixed validation; refit each fixed model on all public train; test never tunes a model.','preprocessing':'Median imputation/scaling and categorical fill/one-hot fit within each training stage only.','prediction_constraint':'Baseline outputs max(0,prediction) to meet shared contract; graders never clip.'};dump(o/'plan.json',plan)
write(o/'validation-answer.csv',['Id','SalePrice'],[[int(i),float(a)] for i,a in zip(tr.Id.iloc[934:],y[934:])]);records=[]
for name,m in models:
 m.fit(x.iloc[:934],y[:934]);val=np.maximum(0,m.predict(x.iloc[934:]));f=o/(name+'-validation.csv');write(f,['Id','SalePrice'],[[int(i),float(a)] for i,a in zip(tr.Id.iloc[934:],val)])
 validation={r:grade(o/'validation-answer.csv',f,r) for r in ['A','B']}
 m.fit(x,y);pred=np.maximum(0,m.predict(z));f=o/(name+'-test.csv');write(f,['Id','SalePrice'],[[int(i),float(a)] for i,a in zip(te.Id,pred)])
 test={r:grade(p/'private/test_answer.csv',f,r) for r in ['A','B']};assert all(v['valid'] for v in test.values());records.append({'name':name,'validation':validation,'test':test,'artifact_sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
selected={r:min(records,key=lambda v:(v['validation'][r]['rawScore'],v['name']))['name'] for r in ['A','B']};reversals=[];ties=[];common=[]
for a,b in itertools.combinations(records,2):
 da=a['test']['A']['rawScore']-b['test']['A']['rawScore'];db=a['test']['B']['rawScore']-b['test']['B']['rawScore'];item={'pair':[a['name'],b['name']],'delta_rmse':da,'delta_rmsle':db}
 (ties if abs(da)<1e-12 or abs(db)<1e-12 else reversals if da*db<0 else common).append(item)
truth=np.array([float(r['SalePrice']) for r in csv.DictReader((p/'private/test_answer.csv').open())]);preds={r:np.array([float(v['SalePrice']) for v in csv.DictReader((o/(selected[r]+'-test.csv')).open())]) for r in ['A','B']};rng=np.random.default_rng(2026);effects={}
for rule in ['A','B']:
 yt=truth if rule=='A' else np.log1p(truth);pa=preds['A'] if rule=='A' else np.log1p(preds['A']);pb=preds['B'] if rule=='A' else np.log1p(preds['B']);ea=(pa-yt)**2;eb=(pb-yt)**2;means=[]
 for i in range(2000):
  idx=rng.integers(0,len(truth),len(truth));means.append(float(np.sqrt(eb[idx].mean())-np.sqrt(ea[idx].mean())))
 effects[rule]={'B_minus_A_score':float(np.sqrt(eb.mean())-np.sqrt(ea.mean())),'paired_row_bootstrap_95_interval':np.quantile(means,[.025,.975]).tolist()}
two_way=effects['A']['B_minus_A_score']>0 and effects['B']['B_minus_A_score']<0
dump(o/'consequences.json',{'candidate_count':len(records),'selected_on_validation':selected,'records':records,'heldout_pairwise_reversals':reversals,'ties':ties,'common_preferences':common,'selected_heldout_effects':effects,'two_way_point_gains':two_way,'human_reviewed':False,'versions':{'numpy':np.__version__,'pandas':pd.__version__,'sklearn':sklearn.__version__},'paid_runs':0});print(json.dumps({'selected':selected,'reversals':len(reversals),'ties':len(ties),'effects':effects,'two_way':two_way}))
