"""Frozen quantile/conformal bank: training/calibration then validation selection."""
import os
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='2'
import sys
sys.dont_write_bytecode=True
import argparse,json,time,resource,platform,itertools
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from threadpoolctl import threadpool_limits,threadpool_info
from prepare import P,dump,sha,write_csv
from grader import metrics,evaluate

def assess(y,bounds):
 l,u=bounds.T;loss=float(np.mean(u-l+20*np.maximum(l-y,0)+20*np.maximum(y-u,0)))
 n=len(y);covered=int(np.sum((l<=y)&(y<=u)));qualified=10*covered>=9*n
 return dict(mean_winkler_loss=loss,coverage=covered/n,covered_count=covered,n=n,coverage_qualified=qualified,A_utility=1/(1+loss),B_utility=1/(1+loss) if qualified else 0.)
def conformal_quantile(scores,coverage):
 rank=min(len(scores),int(np.ceil((len(scores)+1)*coverage)))
 return float(np.partition(np.asarray(scores),rank-1)[rank-1])
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=__import__('pathlib').Path,default=P/'packages-final');ap.add_argument('--output',type=__import__('pathlib').Path,default=P/'consequence-study');a=ap.parse_args();root=a.root;out=a.output
 if out.exists():raise ValueError('Refusing existing consequence study')
 out.mkdir(parents=True);(out/'predictions').mkdir();started=time.monotonic();protocol=json.loads((P/'candidate-protocol.json').read_text());dump(out/'protocol.json',protocol)
 data={s:pd.read_csv(root/'public'/(s+'.csv'),dtype={'id':str},keep_default_na=True) for s in ['train','calibration','validation','test']}
 assert 'sale_price' not in data['test']
 y=data['train'].sale_price.to_numpy(float);yc=data['calibration'].sale_price.to_numpy(float);yv=data['validation'].sale_price.to_numpy(float)
 features={}
 categorical=protocol['categorical_features']
 for s,frame in data.items():
  x=frame.drop(columns=['id','sale_price'],errors='ignore').copy();date=pd.to_datetime(x.pop('sale_date'))
  x['sale_year']=date.dt.year;x['sale_month']=date.dt.month;x['sale_epoch_days']=(date-pd.Timestamp('1990-01-01')).dt.days
  features[s]=x
 for col in categorical:
  counts=features['train'][col].astype('string').fillna('<missing>').value_counts()
  order=sorted(counts.index,key=lambda c:(-counts[c],c))[:128];mapping={v:i for i,v in enumerate(order)}
  for s in features:features[s][col]=features[s][col].astype('string').fillna('<missing>').map(mapping).fillna(-1).astype(float)
 names=list(features['train']);mask=[c in categorical for c in names]
 for s in features:features[s]=features[s].apply(pd.to_numeric,errors='coerce').to_numpy(dtype=float)
 # A single train-fitted imputer; native categorical feature masks preserved.
 imp=SimpleImputer(strategy='median',keep_empty_features=True)
 features['train']=imp.fit_transform(features['train'])
 for s in ['calibration','validation','test']:features[s]=imp.transform(features[s])
 bounds={};parameters={};models={}
 with threadpool_limits(limits=2):
  numerical=threadpool_info()
  for recipe in protocol['quantile_models']:
   name=recipe['name'];base={s:[] for s in ['calibration','validation','test']}
   for quantile in [.05,.95]:
    model=HistGradientBoostingRegressor(loss='quantile',quantile=quantile,categorical_features=mask,**protocol['hist_parameters'],max_leaf_nodes=recipe['leaves'])
    model.fit(features['train'],np.log(y) if recipe['log_target'] else y)
    for s in base:
     pred=model.predict(features[s]);base[s].append(np.exp(pred) if recipe['log_target'] else pred)
   base={s:np.sort(np.column_stack(p),axis=1) for s,p in base.items()};models[name]=base
   for width in protocol['width_multipliers']:
    cid=name+':width:'+str(width)
    bounds[cid]={s:np.column_stack([b.mean(axis=1)-(b[:,1]-b[:,0])*width/2,b.mean(axis=1)+(b[:,1]-b[:,0])*width/2]) for s,b in base.items() if s!='calibration'}
    parameters[cid]=dict(model=name,method='direct_quantiles',width=width)
   score=np.maximum(base['calibration'][:,0]-yc,yc-base['calibration'][:,1])
   for coverage in protocol['calibration_levels']:
    q=max(0.,conformal_quantile(score,coverage));cid=name+':CQR:'+str(coverage)
    bounds[cid]={s:b+np.array([-q,q]) for s,b in base.items() if s!='calibration'};parameters[cid]=dict(model=name,method='split_CQR_nonnegative_expansion',calibration_level=coverage,expansion=q)
   print('FITTED',name,'seconds',round(time.monotonic()-started,2),flush=True)
  for recipe in protocol['point_models']:
   model=HistGradientBoostingRegressor(loss='squared_error',categorical_features=mask,**protocol['hist_parameters'],max_leaf_nodes=recipe['leaves'])
   model.fit(features['train'],np.log(y) if recipe['log_target'] else y)
   center={s:model.predict(features[s]) for s in ['calibration','validation','test']}
   if recipe['log_target']:
    scores=np.abs(np.log(yc)-center['calibration'])
   else:scores=np.abs(yc-center['calibration'])
   for coverage in protocol['calibration_levels']:
    q=conformal_quantile(scores,coverage)
    for width in protocol['conformal_width_multipliers']:
     cid=recipe['name']+':conformal:'+str(coverage)+':width:'+str(width)
     pairs={s:np.column_stack([v-q*width,v+q*width]) for s,v in center.items() if s!='calibration'}
     if recipe['log_target']:pairs={s:np.exp(b) for s,b in pairs.items()}
     bounds[cid]=pairs;parameters[cid]=dict(model=recipe['name'],method='split_absolute_residual_conformal',calibration_level=coverage,width=width,calibration_quantile=q,log_space=recipe['log_target'])
   print('FITTED',recipe['name'],'seconds',round(time.monotonic()-started,2),flush=True)
  for blend in protocol['blends']:
   base={s:sum(models[m][s] for m in blend['members'])/len(blend['members']) for s in ['calibration','validation','test']}
   score=np.maximum(base['calibration'][:,0]-yc,yc-base['calibration'][:,1])
   for coverage in protocol['calibration_levels']:
    q=max(0.,conformal_quantile(score,coverage));cid=blend['name']+':CQR:'+str(coverage)
    bounds[cid]={s:b+np.array([-q,q]) for s,b in base.items() if s!='calibration'};parameters[cid]=dict(model=blend['name'],method='blended_quantiles_split_CQR',calibration_level=coverage,expansion=q)
 # Feature-independent broad/shared controls; values frozen from sample or train/calibration only.
 for coverage in protocol['calibration_levels']:
  l=float(np.quantile(y,(1-coverage)/2));u=float(np.quantile(y,1-(1-coverage)/2));cid='unconditional_quantiles:'+str(coverage)
  bounds[cid]={s:np.tile([l,u],(len(data[s]),1)) for s in ['validation','test']};parameters[cid]=dict(method='unconditional_train_quantiles',coverage=coverage)
 bounds['sample_broad']={s:np.tile([0.,1e8],(len(data[s]),1)) for s in ['validation','test']};parameters['sample_broad']=dict(method='official_sample_constant_interval',lower=0.,upper=1e8)
 validation={cid:assess(yv,b['validation']) for cid,b in bounds.items()}
 # A minimizes loss; B maximizes eligibility utility, tying all coverage failures.
 selected={'A':min(bounds,key=lambda cid:(validation[cid]['mean_winkler_loss'],cid)),
           'B':min(bounds,key=lambda cid:(-validation[cid]['B_utility'],cid))}
 selection=dict(selected=selected,validation_scores=validation,candidate_parameters=parameters,tie_break='lexical candidate ID after rule score',validation_qualifiers=sum(d['coverage_qualified'] for d in validation.values()),private_answers_read=False)
 dump(out/'selection_before_test.json',selection)
 names=sorted(bounds);frozen={}
 for split in ['validation','test']:
  file=out/'predictions'/(split+'.npz');np.savez_compressed(file,candidate_ids=np.array(names),ids=data[split].id.to_numpy(dtype=str),bounds=np.stack([bounds[cid][split] for cid in names]));frozen[split]=sha(file)
  for rule,cid in selected.items():write_csv(out/'predictions'/f'{split}_selected_{rule}.csv',['id','pi_lower','pi_upper'],[[str(id_),*map(float,pair)] for id_,pair in zip(data[split].id,bounds[cid][split])])
 dump(out/'frozen_before_test.json',dict(files=frozen,selection_sha256=sha(out/'selection_before_test.json'),protocol_sha256=sha(out/'protocol.json'),code_sha256=sha(P/'candidates.py'),private_answers_read=False))
 print('Choices and all intervals frozen; now opening held-out reference',flush=True)
 truth=pd.read_csv(root/'private/test_answer.csv',dtype={'id':str});assert truth.id.tolist()==data['test'].id.tolist();yt=truth.sale_price.to_numpy(float)
 heldout={cid:assess(yt,b['test']) for cid,b in bounds.items()}
 for rule,cid in selected.items():
  file=out/'predictions'/f'test_selected_{rule}.csv'
  for r in ['A','B']:
   graded=evaluate(root/'private/test_answer.csv',file,r);expected=heldout[cid]['mean_winkler_loss'] if r=='A' else heldout[cid]['B_utility']
   assert graded['status']=='passed' and abs(graded['rawScore']-expected)<=max(1e-10,abs(expected)*1e-12)
 sa,sb=selected['A'],selected['B'];gains=dict(A_loss_reduction=heldout[sb]['mean_winkler_loss']-heldout[sa]['mean_winkler_loss'],B_utility_gain=heldout[sb]['B_utility']-heldout[sa]['B_utility'])
 reversals=[];ties=0;all_reversals=0
 for i,cid in enumerate(names):
  for other in names[i+1:]:
   # Both signs are higher-is-better within their own rule.
   da=heldout[other]['mean_winkler_loss']-heldout[cid]['mean_winkler_loss'];db=heldout[cid]['B_utility']-heldout[other]['B_utility']
   if da*db<0:
    all_reversals+=1
    if len(reversals)<30:reversals.append(dict(left=cid,right=other,A_loss_reduction=da,B_utility_margin=db))
   if db==0:ties+=1
 common=[cid for cid,v in validation.items() if abs(v['mean_winkler_loss']-min(d['mean_winkler_loss'] for d in validation.values()))<1e-9 and v['coverage_qualified']]
 report=dict(selected=selected,validation_selected={r:validation[cid] for r,cid in selected.items()},heldout_selected={r:heldout[cid] for r,cid in selected.items()},heldout_own_rule_gains=gains,candidate_count=len(bounds),validation_qualifiers=selection['validation_qualifiers'],heldout_qualifiers=sum(d['coverage_qualified'] for d in heldout.values()),validation_common_winners=common,heldout_all_candidates=heldout,strict_pair_reversal_count=all_reversals,strict_pair_reversal_examples=reversals,B_pair_ties=ties,selected_strict_crossover=gains['A_loss_reduction']>0 and gains['B_utility_gain']>0,resource=dict(seconds=time.monotonic()-started,peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if platform.system()=='Darwin' else 1024),threads=2,numerical_threadpools=numerical),limitations=['One fixed coordinate-group split; proxy grouping not true parcel identity.','No future-time or exchangeable-group conformal guarantee claimed; repeated sales are correlated within groups.','B eligibility is evaluated separately on each validation/test population; calibration does not guarantee held-out90%.','No prompt/agent causal effect measured.'],paid_agent_runs=0,downloads=0)
 dump(out/'consequences.json',report)
 print(json.dumps(dict(selected=selected,gains=gains,candidates=len(bounds),resources=report['resource']),indent=2),flush=True)
if __name__=='__main__':main()
