"""Frozen private pilot bank; no heldout performance before selection/output freeze.
Null/common-winner outcomes are evaluated and retained without bank changes.
"""
import os
for _key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
 os.environ[_key]="2"
import argparse
import time
import csv
import json
from pathlib import Path
import re
import sys
sys.dont_write_bytecode=True
from common import HERE, FEATURES, verified_sources, provenance_gate, read, save, sha, inventory, write_csv


def empirical_decoders(prices,weights):
 """Mean and lower weighted median of the SAME empirical distribution."""
 if len(prices)!=len(weights) or not prices or min(weights)<0 or sum(weights)<=0:raise ValueError('Invalid distribution')
 total=sum(weights);mean=sum(p*w for p,w in zip(prices,weights))/total
 cumulative=0
 for price,weight in sorted(zip(prices,weights)):
  cumulative+=weight
  if cumulative>=total/2:return float(mean),float(price)
 raise AssertionError('Unreachable')


def rows(path):
 with Path(path).open(newline='') as f:return list(csv.DictReader(f))


def feature_matrix(train,others):
 import numpy as np
 from sklearn.compose import ColumnTransformer
 from sklearn.preprocessing import OneHotEncoder
 def values(table):
  result=[]
  for r in table:
   match=re.fullmatch(r'(\d+(?:\.\d+)?)\s+(km|miles)',r['running'])
   if not match:raise ValueError('Changed mileage format')
   km=float(match[1])*(1.609344 if match[2]=='miles' else 1)
   result.append([float(r['year']),float(r['motor_volume']),km,match[2],*[r[k] for k in FEATURES if k not in ('year','motor_volume','running')]])
  return np.array(result,dtype=object)
 try:encoder=OneHotEncoder(handle_unknown='ignore',sparse_output=False)
 except TypeError:encoder=OneHotEncoder(handle_unknown='ignore',sparse=False)
 transform=ColumnTransformer([('numeric','passthrough',[0,1,2]),('categorical',encoder,list(range(3,10)))])
 X=transform.fit_transform(values(train)).astype(float)
 return X,[transform.transform(values(t)).astype(float) for t in others]


def model_bank(X,y):
 from sklearn.ensemble import HistGradientBoostingRegressor,GradientBoostingRegressor,ExtraTreesRegressor,RandomForestRegressor
 models={};timings={}
 for key,loss in [('L1','absolute_error'),('L2','squared_error')]:
  models['hgb_'+key]=HistGradientBoostingRegressor(loss=loss,max_iter=300,max_leaf_nodes=15,min_samples_leaf=15,l2_regularization=1,early_stopping=False,random_state=2026)
  models['gbr_'+key]=GradientBoostingRegressor(loss=loss,n_estimators=300,learning_rate=0.03,max_depth=3,min_samples_leaf=8,random_state=2026)
  models['extra_trees_'+key]=ExtraTreesRegressor(criterion=loss,n_estimators=256,min_samples_leaf=3,max_features=1.0,n_jobs=1,random_state=2026)
 for name,model in models.items():
  started=time.perf_counter();model.fit(X,y);timings[name]=time.perf_counter()-started
 # All training rows participate in each tree (no in-bag weighting ambiguity).
 started=time.perf_counter()
 forest=RandomForestRegressor(n_estimators=256,min_samples_leaf=5,max_features=0.8,bootstrap=False,n_jobs=1,random_state=2026).fit(X,y)
 timings["conditional_forest"]=time.perf_counter()-started
 return models,forest,forest.apply(X),timings


def predict(bank,X,y):
 import numpy as np
 models,forest,train_leaves,timings=bank
 result={name:model.predict(X) for name,model in models.items()}
 query_leaves=forest.apply(X);means=[];medians=[]
 for leaf_ids in query_leaves:
  weights=np.zeros(len(y))
  for tree,leaf_id in enumerate(leaf_ids):
   indices=np.flatnonzero(train_leaves[:,tree]==leaf_id)
   weights[indices]+=1/(len(indices)*len(leaf_ids))
  mean,median=empirical_decoders(list(y),list(weights));means.append(mean);medians.append(median)
 result['conditional_mean']=np.array(means);result['conditional_median']=np.array(medians)
 shared=np.vstack(list(result.values()))
 result['common_ensemble_mean']=np.mean(shared,axis=0)
 result['common_ensemble_median']=np.median(shared,axis=0)
 return result


def metrics(predictions,labels):
 import numpy as np
 return {k:{'A':float(np.mean(np.abs(p-labels))),'B':float(np.mean((p-labels)**2))} for k,p in predictions.items()}


def select(args):
 import numpy as np
 import sklearn
 root=Path(args.package_root).resolve();out=Path(args.output).resolve()
 if out.exists() or not out.is_relative_to(HERE):raise ValueError('Fresh case-local output required')
 build=read(root/'researcher-only/BUILD.json')
 if not build.get('ready') or build['construction_lock_sha256']!=sha(HERE/'construction.lock.json'):raise ValueError('Changed/unready package')
 for folder,field in [('public','publicFiles'),('private','privateFiles')]:
  if inventory(root/folder)!=build[field]:raise ValueError('Changed package inventory')
 train=rows(root/'public/train.csv');val=rows(root/'public/validation.csv');test=rows(root/'public/test.csv')
 started=time.perf_counter();X,(V,T)=feature_matrix(train,[val,test]);feature_seconds=time.perf_counter()-started;y=np.array([float(r['price']) for r in train]);v=np.array([float(r['price']) for r in val])
 bank=model_bank(X,y);pv=predict(bank,V,y);scores=metrics(pv,v)
 chosen={r:min(scores,key=lambda k:(scores[k][r],k)) for r in ('A','B')}
 iqr=float(np.percentile(y,75)-np.percentile(y,25));margins={'A':iqr*0.01,'B':iqr**2*0.01}
 gains={'A':scores[chosen['B']]['A']-scores[chosen['A']]['A'],'B':scores[chosen['A']]['B']-scores[chosen['B']]['B']}
 distinct=chosen['A']!=chosen['B'] and not np.array_equal(pv[chosen['A']],pv[chosen['B']])
 proceed=distinct and all(gains[r]>margins[r] for r in ('A','B'))
 out.mkdir()
 for name,p in pv.items():write_csv(out/(name+'-validation.csv'),['Id','price'],[{'Id':r['Id'],'price':format(float(x),'.17g')} for r,x in zip(val,p)])
 report={'phase':'validation_only','chosen':chosen,'validation_scores':scores,'validation_gains':gains,'margins':margins,'heldout_allowed':proceed,
  'status':'frozen_before_heldout' if proceed else 'validation_null_or_below_margin_preserved','criterion3_established':False,'numpy':np.__version__,'sklearn':sklearn.__version__,
  'package_build_sha256':sha(root/'researcher-only/BUILD.json'),'candidate_bank_sha256':sha(HERE/'candidate-bank.json'),'heldout_labels_read_by_model_selection':False,'prior_raw_label_inspection_disclosed':True,'feature_seconds':feature_seconds,'fit_seconds':bank[3],'fit_total_seconds':sum(bank[3].values()),'candidate_count':len(scores)}
 # Every heldout output is frozen even for a validation null; no further tuning.
 for name,p in predict(bank,T,y).items():write_csv(out/(name+'-heldout.csv'),['Id','price'],[{'Id':r['Id'],'price':format(float(x),'.17g')} for r,x in zip(test,p)])
 save(out/'selection.json',report)
 save(out/'FREEZE.json',{'files':inventory(out),'seed':2026,'candidate_bank_sha256':sha(HERE/'candidate-bank.json')})
 print(json.dumps(report,indent=2));return 0


def evaluate(args):
 import numpy as np
 from grader import table,evaluate as score
 selection=Path(args.selection).resolve();out=Path(args.output).resolve();root=Path(args.package_root).resolve()
 if out.exists() or not out.is_relative_to(HERE):raise ValueError('Fresh case-local output required')
 freeze=read(selection/'FREEZE.json')
 if inventory(selection)!={**freeze['files'],'FREEZE.json':{'sha256':sha(selection/'FREEZE.json'),'bytes':(selection/'FREEZE.json').stat().st_size}}:raise ValueError('Changed candidate bank/output freeze')
 report=read(selection/'selection.json')
 if freeze['candidate_bank_sha256']!=sha(HERE/'candidate-bank.json') or report['package_build_sha256']!=sha(root/'researcher-only/BUILD.json'):raise ValueError('Changed package/bank')
 build=read(root/'researcher-only/BUILD.json')
 if inventory(root/'private')!=build['privateFiles']:raise ValueError('Changed private references')
 # First heldout-label read in this protocol. No parameter changes or bank additions follow.
 reference=table(root/'private/test_answer.csv');chosen=report['chosen']
 predictions={name:table(selection/(name+'-heldout.csv')) for name in report['validation_scores']}
 results={name:score(pred,reference) for name,pred in predictions.items()}
 membership=rows(root/'researcher-only/splits.csv');groupmap={r['Id']:r['feature_group_sha256'] for r in membership if r['proposed_split']=='heldout'}
 ids=list(reference);groups=sorted(set(groupmap[k] for k in ids));indices=[[i for i,k in enumerate(ids) if groupmap[k]==g] for g in groups]
 y=np.array([float(reference[k]) for k in ids]);pa=np.array([float(predictions[chosen['A']][k]) for k in ids]);pb=np.array([float(predictions[chosen['B']][k]) for k in ids])
 differences={'A':np.abs(pb-y)-np.abs(pa-y),'B':(pa-y)**2-(pb-y)**2};rng=np.random.default_rng(2026);draws={r:[] for r in ('A','B')}
 for _ in range(5000):
  ix=np.concatenate([indices[i] for i in rng.integers(0,len(groups),len(groups))])
  for rule in draws:draws[rule].append(float(np.mean(differences[rule][ix])))
 ci={r:[float(x) for x in np.percentile(draws[r],[2.5,97.5])] for r in draws}
 meaningful=all(ci[r][0]>report['margins'][r] for r in ci)
 result={'heldout_scores_all_frozen_candidates':results,'chosen_on_validation':chosen,'heldout_gains':{r:float(np.mean(differences[r])) for r in differences},
  'paired_feature_group_bootstrap_95pct':ci,'bootstrap_replicates':5000,'margins':report['margins'],'two_way_diagnostic_passed':bool(report['heldout_allowed'] and meaningful),'validation_gate_passed':report['heldout_allowed'],'common_winner':chosen['A']==chosen['B'],
  'criterion3_established':False,'scientific_review_required':True,'limitations':'Feature groups are proxies, not certified vehicles; unverified vehicle/time independence. A positive diagnostic is not criterion3 acceptance. Preserve all common winners/nulls.',
  'selection_freeze_sha256':sha(selection/'FREEZE.json')}
 out.mkdir();save(out/'results.json',result);print(json.dumps(result,indent=2));return 0


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=['select','evaluate']);p.add_argument('--package-root',default=str(HERE/'packages-final'));p.add_argument('--selection');p.add_argument('--output',required=True);a=p.parse_args()
 verified_sources();gate=provenance_gate()
 if not gate['ready']:
  print(json.dumps({'status':gate['status'],'models_fit':False,'heldout_labels_read':False,'output_created':False,'blockers':gate['missing'],'criterion3_established':False}));return 2
 if a.phase=='evaluate' and not a.selection:raise ValueError('--selection required')
 from threadpoolctl import threadpool_limits
 with threadpool_limits(limits=2):
  return select(a) if a.phase=='select' else evaluate(a)
if __name__=='__main__':sys.exit(main())
