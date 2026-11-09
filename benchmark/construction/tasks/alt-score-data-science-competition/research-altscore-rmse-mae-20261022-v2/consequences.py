"""Fixed genuine H3-index prediction bank; no GPS-to-H3 modeling claim."""
import argparse,collections,math,os,resource,time
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
from common import *
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor,RandomForestRegressor,HistGradientBoostingRegressor,GradientBoostingRegressor
from threadpoolctl import threadpool_limits
def scores(y,p):return {'A':float(np.sqrt(np.mean((y-p)**2))),'B':float(np.mean(np.abs(y-p)))}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',type=pathlib.Path,default=HERE/'consequence-study');args=ap.parse_args();out=args.output
 if out.exists():raise FileExistsError(out)
 out.mkdir();start=time.monotonic();assets=read(HERE/'sources/assets.json');source=rows(assets['train.csv']['path']);groups=read(HERE/'feature-cache/split-membership.json');membership={r['hex_id']:r for r in groups['members']};ff=rows(HERE/'feature-cache/cell_features.csv');feat={r['hex_id']:[float(r[c]) for c in ff[0] if c!='hex_id'] for r in ff};splits={p:sorted([r for r in source if membership[r['hex_id']]['partition']==p],key=lambda r:r['hex_id']) for p in ['train','validation','heldout']}
 # Feature/source-label integrity audits have already exposed aggregate properties.
 # Heldout target vectors are not read into model selection; source table is split by ID.
 tr=splits['train'];va=splits['validation'];te=splits['heldout'];y=np.array([float(r['cost_of_living']) for r in tr]);yv=np.array([float(r['cost_of_living']) for r in va]);x=np.array([feat[r['hex_id']] for r in tr]);xv=np.array([feat[r['hex_id']] for r in va]);xt=np.array([feat[r['hex_id']] for r in te]);preds={};timings={}
 def add(name,pv,pt):
  pv=np.clip(np.asarray(pv,float),0,1);pt=np.clip(np.asarray(pt,float),0,1);assert np.isfinite(pv).all() and np.isfinite(pt).all();preds[name]=(pv,pt)
 add('global_mean',np.repeat(y.mean(),len(va)),np.repeat(y.mean(),len(te)));add('global_median',np.repeat(np.median(y),len(va)),np.repeat(np.median(y),len(te)))
 # Hierarchical smoothing uses real shared prefixes, never invented centres or adjacency.
 for depth in [2,3,4]:
  groups_train=collections.defaultdict(list)
  for r,t in zip(tr,y):groups_train[parent(r['hex_id'],depth)].append(t)
  for prior in [1,5,20]:
   for stat in ['mean','median']:
    def f(rr):
     values=[]
     for r in rr:
      ts=groups_train.get(parent(r['hex_id'],depth),[]);center=float(np.mean(ts) if stat=='mean' else np.median(ts)) if ts else float(y.mean() if stat=='mean' else np.median(y));global_center=float(y.mean() if stat=='mean' else np.median(y));values.append((len(ts)*center+prior*global_center)/(len(ts)+prior))
     return values
    add(f'prefix{depth}_{stat}_prior{prior}',f(va),f(te))
 models={}
 for leaf in [3,8]:
  models[f'extra_squared_leaf{leaf}']=ExtraTreesRegressor(n_estimators=200,min_samples_leaf=leaf,max_features=1.,random_state=2026,n_jobs=2)
  for criterion in ['squared_error','absolute_error']:models[f'forest_{criterion}_leaf{leaf}']=RandomForestRegressor(n_estimators=200,min_samples_leaf=leaf,criterion=criterion,random_state=2026,n_jobs=2)
 for loss in ['squared_error','absolute_error']:
  for leaf in [7,15]:models[f'hist_{loss}_leaf{leaf}']=HistGradientBoostingRegressor(loss=loss,max_iter=150,max_leaf_nodes=leaf,min_samples_leaf=10,l2_regularization=1,learning_rate=.05,random_state=2026,early_stopping=False)
 with threadpool_limits(limits=2):
  for name,model in models.items():
   s=time.monotonic();model.fit(x,y);add(name,model.predict(xv),model.predict(xt));timings[name]=time.monotonic()-s
 # Same conditional empirical distribution, genuine weighted mean/median decoders.
 forest=ExtraTreesRegressor(n_estimators=150,min_samples_leaf=5,random_state=2026,n_jobs=2);forest.fit(x,y);leaves=forest.apply(x)
 for role,xx in [('validation',xv),('heldout',xt)]:
  query=forest.apply(xx);w=np.zeros((len(xx),len(y)))
  for t in range(leaves.shape[1]):
   same=query[:,t,None]==leaves[None,:,t];w+=same/np.maximum(1,same.sum(axis=1,keepdims=True))
  w/=leaves.shape[1];order=np.argsort(y);means=w@y;medians=y[order][(np.cumsum(w[:,order],axis=1)>=.5).argmax(axis=1)]
  if role=='validation':vmean,vmedian=means,medians
  else:add('conditional_forest_mean',vmean,means);add('conditional_forest_median',vmedian,medians)
 fixed=['extra_squared_leaf3','forest_squared_error_leaf3','forest_absolute_error_leaf3','hist_squared_error_leaf7','hist_absolute_error_leaf7']
 add('strong_common_average',np.mean([preds[k][0] for k in fixed],axis=0),np.mean([preds[k][1] for k in fixed],axis=0));add('strong_common_median',np.median([preds[k][0] for k in fixed],axis=0),np.median([preds[k][1] for k in fixed],axis=0))
 val={k:scores(yv,p[0]) for k,p in preds.items()};selected={r:min(val,key=lambda k:(val[k][r],k)) for r in ['A','B']}
 for role,rr,idx in [('validation',va,0),('heldout',te,1)]:
  (out/role).mkdir()
  for k,p in sorted(preds.items()):csvout(out/role/(k+'.csv'),['hex_id','cost_of_living'],[[r['hex_id'],format(v,'.17g')] for r,v in zip(rr,p[idx])])
 freeze={'code_sha256':sha(pathlib.Path(__file__)),'features_sha256':sha(HERE/'feature-cache/cell_features.csv'),'split_sha256':sha(HERE/'feature-cache/split-membership.json'),'selected':selected,'validation_scores':val,'all_prediction_hashes':{role:inventory(out/role) for role in ['validation','heldout']},'bank_revision_after_evaluation':False,'frozen_before_heldout_scoring':True,'scientific_scope':'Hierarchy-only bank; GPS-H3 joined mobility model absent. Existing source-label integrity/group audit exposure disclosed. No historical untouched test claim.','bank_model_parameters':{k:m.get_params() for k,m in models.items()},'cpu_cores':2}
 save(out/'selection.json',freeze)
 # Only AFTER freeze now read heldout labels for policy performance.
 yt=np.array([float(r['cost_of_living']) for r in te]);ss={r:scores(yt,preds[selected[r]][1]) for r in ['A','B']};gain={'A':ss['B']['A']-ss['A']['A'],'B':ss['A']['B']-ss['B']['B']};group=np.array([membership[r['hex_id']]['parent5'] for r in te]);names=np.unique(group);rng=np.random.default_rng(2026);bootstrap={'A':[],'B':[]}
 for _ in range(5000):
  chosen=rng.choice(names,len(names),replace=True);ids=np.concatenate([np.flatnonzero(group==k) for k in chosen]);aa=scores(yt[ids],preds[selected['A']][1][ids]);bb=scores(yt[ids],preds[selected['B']][1][ids]);bootstrap['A'].append(bb['A']-aa['A']);bootstrap['B'].append(aa['B']-bb['B'])
 ci={r:np.quantile(v,[.025,.975]).tolist() for r,v in bootstrap.items()};numeric=all(gain[r]>.005 and gain[r]>.02*ss['B' if r=='A' else 'A'][r] and ci[r][0]>0 for r in ['A','B'])
 result={'selected':selected,'scores':ss,'own_rule_gains':gain,'paired_parent5_bootstrap_95':ci,'heldout_parent_groups':len(names),'both_numerical_practical_gates_pass':bool(numeric),'criterion3_scientific_mainset_established':False,'reason':'Exploratory static H3-prefix study; unknown spatial/target dependence and absence of GPS-H3 mobility-conditioned bank remain. Do not convert exploratory numerical gains into main-set admission.','common_winner':selected['A']==selected['B'],'candidate_count':len(preds),'seconds_full_bank':time.monotonic()-start,'fit_seconds':timings,'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'threads':2,'numpy':np.__version__,'no_external_models':True,'no_posthoc_bank_or_seed_change':True}
 save(out/'evaluation.json',result);print(json.dumps(result,indent=2),flush=True)
if __name__=='__main__':main()
