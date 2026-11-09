"""Precommitted model bank, public calibration/selection, then private dual scoring."""
import os
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:
    os.environ[name]='2'
import argparse
import csv
import itertools
import json
from pathlib import Path
import resource
import sys
import time
sys.dont_write_bytecode=True
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from lightgbm import LGBMRegressor
from prepare import HERE,dump,sha
from metric import affine_fit,affine_apply,scores


def score(y,p):
    y=np.asarray(y,dtype=np.float64);p=np.asarray(p,dtype=np.float64)
    if not np.isfinite(p).all() or np.ptp(p)==0: return {'A':None,'B':None}
    yc=y-y.mean();pc=p-p.mean();sst=np.dot(yc,yc)
    return {'A':float(np.dot(yc,pc)/np.sqrt(sst*np.dot(pc,pc))),
            'B':float(1-np.dot(y-p,y-p)/sst)}


def csv_predictions(path,ids,p):
    with path.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['ID','prediction']);w.writerows(zip(ids,p))


def run(root,output):
    if output.exists():raise ValueError('Refusing existing consequence results')
    output.mkdir(parents=True)
    start=time.monotonic();frames={k:pd.read_csv(root/'public'/f'{k}.csv') for k in ['train','calibration','validation','test']}
    features=[c for c in frames['train'] if c not in ['ID','timestamp','label']]
    imputer=SimpleImputer(strategy='median');train=imputer.fit_transform(frames['train'][features]);scale=StandardScaler().fit(train)
    xs={k:imputer.transform(v[features]) for k,v in frames.items()};zs={k:scale.transform(x) for k,x in xs.items()}
    y=frames['train'].label.to_numpy();cal_y=frames['calibration'].label.to_numpy();sel_y=frames['validation'].label.to_numpy()
    card=json.loads((HERE/'case-card.json').read_text());params=card['candidate_plan']['boosting_parameters']
    models={f'ridge_{str(a).replace(".","_")}':Ridge(alpha=a) for a in [.1,10,1000]}
    for objective in ['regression_l2','regression_l1','huber']:
        models['lgbm_'+objective]=LGBMRegressor(objective=objective,verbosity=-1,**params)
    base={};fit=[]
    for name,model in models.items():
        begin=time.monotonic();data=zs if name.startswith('ridge') else xs
        model.fit(data['train'],y)
        base[name]={k:model.predict(data[k]) for k in ['calibration','validation','test']}
        fit.append({'model':name,'seconds':time.monotonic()-begin,'params':model.get_params()})
        print('fit',name,round(fit[-1]['seconds'],2),flush=True)
    for left,right in itertools.combinations(list(models),2):
        base[f'blend_{left}__{right}']={k:(base[left][k]+base[right][k])*.5 for k in ['calibration','validation','test']}
    candidates={};calibration={}
    for name,pred in base.items():
        candidates[name+'__raw']=pred
        # Decimal fit uses public calibration labels only. Parameters apply unchanged elsewhere.
        a,b=affine_fit(pred['calibration'],cal_y)
        calibration[name]={'intercept':str(a),'slope':str(b),'partition':'calibration'}
        candidates[name+'__affine']={k:np.asarray(affine_apply(v,a,b),dtype=np.float64) for k,v in pred.items()}
    validation={n:score(sel_y,p['validation']) for n,p in candidates.items()}
    selected={}
    for rule in ['A','B']:
        best=max(v[rule] for v in validation.values() if v[rule] is not None)
        selected[rule]=sorted(n for n,v in validation.items() if v[rule] is not None and best-v[rule]<=1e-12)[0]
    # Freeze every candidate output and its digest before accessing private labels.
    for name,preds in candidates.items():
        folder=output/'predictions'/name;folder.mkdir(parents=True)
        for part,p in preds.items():csv_predictions(folder/f'{part}.csv',frames[part].ID,p)
    hashes={str(f.relative_to(output)):sha(f) for f in (output/'predictions').rglob('*.csv')}
    dump(output/'selection.json',{'selection_partition':'public validation','selected':selected,
         'tie_tolerance':1e-12,'validation_scores':validation,'candidate_names':sorted(candidates),
         'calibration_fits':calibration,'fit':fit,'selection_frozen_before_private_labels_loaded':True,
         'prediction_sha256':hashes,'prediction_files_frozen_before_private_labels_loaded':True})
    # First access to private references happens after the selection record is frozen.
    answer=pd.read_csv(root/'private/test_answer.csv').set_index('ID')
    test_y=answer.loc[frames['test'].ID,'prediction'].to_numpy()
    private_scores={n:score(test_y,p['test']) for n,p in candidates.items()}
    # Independent retained grader computes both selected output scores.
    exact={name:{k:float(v) for k,v in scores(test_y,candidates[name]['test']).items()} for name in set(selected.values())}
    for name,v in exact.items():
        for k in ['A','B']:assert abs(v[k]-private_scores[name][k])<1e-10
    A,B=selected['A'],selected['B']
    delta={'A':private_scores[A]['A']-private_scores[B]['A'],
           'B':private_scores[B]['B']-private_scores[A]['B']}
    pairs=[]
    for a,b in itertools.combinations(sorted(candidates),2):
        if any(private_scores[n][r] is None for n in [a,b] for r in ['A','B']):continue
        da=private_scores[a]['A']-private_scores[b]['A'];db=private_scores[a]['B']-private_scores[b]['B']
        if da*db<0 and min(abs(da),abs(db))>1e-12:pairs.append({'left':a,'right':b,'margin_A':da,'margin_B':db})
    best={r:max(v[r] for v in private_scores.values() if v[r] is not None) for r in ['A','B']}
    winners={r:[n for n,v in private_scores.items() if v[r] is not None and best[r]-v[r]<=1e-12] for r in ['A','B']}
    blocks=pd.to_datetime(frames['test'].timestamp).dt.strftime('%Y-%m-%d').to_numpy();days=np.unique(blocks)
    block_rows=[np.flatnonzero(blocks==d) for d in days];rng=np.random.default_rng(2026);boot=[]
    for _ in range(1000):
        ix=np.concatenate([block_rows[i] for i in rng.integers(0,len(days),len(days))])
        sa=score(test_y[ix],candidates[A]['test'][ix]);sb=score(test_y[ix],candidates[B]['test'][ix])
        boot.append([sa['A']-sb['A'],sb['B']-sa['B']])
    confidence={r:[float(v) for v in np.quantile(np.asarray(boot)[:,i],[.025,.975])] for i,r in enumerate(['A','B'])}
    assert hashes=={str(f.relative_to(output)):sha(f) for f in (output/'predictions').rglob('*.csv')}
    elapsed=time.monotonic()-start;rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss_mib=rss/(1024*1024) if sys.platform=='darwin' else rss/1024
    result={'status':'fixed_candidates_evaluated','candidate_count':len(candidates),'base_models':len(models),
       'candidate_outputs_per_split':len(candidates),'distinct_test_outputs':len({hashlib_bytes(p['test']) for p in candidates.values()}),
       'public_selection':selected,'selected_scores':{r:private_scores[n] for r,n in selected.items()},
       'heldout_delta':delta,'both_selected_gains_positive':all(v>1e-12 for v in delta.values()),
       'private_scores':private_scores,'retrospective_pair_reversals':pairs,'private_component_winners':winners,
       'private_shared_winners':sorted(set(winners['A'])&set(winners['B'])),
       'confidence_95_percent':confidence,'bootstrap':{'resamples':1000,'unit':'UTC calendar day','blocks':len(days),'selected_solutions_fixed':True,'training_variability_included':False},
       'selection_used_private_labels':False,'prediction_files_frozen_before_private_labels_loaded':True,
       'calibration_partition':'public calibration, preceding public selection',
       'seconds':elapsed,'peak_rss_mib':rss_mib,'threads':2,
       'resource_feasible':elapsed<=1620 and rss_mib<=4096,
       'resource_caveat':'Host CPU timings, two-thread libraries; not a Docker agent runtime measurement.',
       'historical_ambiguity_verified':False,'event_classification':'researcher_intervention',
       'interpretation':'Positive fixed-output reversals do not prove positive agent R/G; shared calibrated winners remain in the pool.',
       'prediction_sha256':hashes,'build_sha256':sha(root/'researcher-only/BUILD.json')}
    dump(output/'results.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ['private_scores','retrospective_pair_reversals','prediction_sha256']},indent=2))
    return result


def hashlib_bytes(x):
    import hashlib
    return hashlib.sha256(np.asarray(x,dtype=np.float64).tobytes()).hexdigest()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--package',type=Path,default=HERE/'packages-final');p.add_argument('--output',type=Path,default=HERE/'consequence-study-v2');a=p.parse_args();run(a.package,a.output)
