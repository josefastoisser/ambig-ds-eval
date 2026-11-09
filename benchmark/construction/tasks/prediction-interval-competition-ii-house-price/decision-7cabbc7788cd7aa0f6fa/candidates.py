"""Frozen modest local interval bank; public selection, private evaluation last."""
import os
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='2'
import argparse
import itertools
import json
import math
import sys
import time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits,threadpool_info
sys.dont_write_bytecode=True
from prepare import PAIR,dump,sha,write_csv
from data import property_groups,bucket
from grader import evaluate

def qhat(scores,coverage):
    rank=min(len(scores),int(np.ceil((len(scores)+1)*coverage)))
    assert rank>0
    return float(np.partition(scores,rank-1)[rank-1])

def loss_vector(y,b):return b[:,1]-b[:,0]+20*np.maximum(b[:,0]-y,0)+20*np.maximum(y-b[:,1],0)

def assess(y,b,h):
    w=loss_vector(y,b);cover=(b[:,0]<=y)&(y<=b[:,1])
    def summary(mask):return dict(n=int(mask.sum()),mean_winkler_loss=float(w[mask].mean()),empirical_coverage=float(cover[mask].mean()))
    return dict(A=float(w.mean()),B=float(w[h].mean()),direction='minimize',strata={'all':summary(np.ones(len(y),dtype=bool)),'historical':summary(h),'newer':summary(~h)})

def bootstrap(deltas,groups,h,seed,stratified_blocks=False):
    """Whole-group resampling, with fixed original stratum shares in each statistic."""
    unique,inverse=np.unique(groups,return_inverse=True);g=len(unique)
    hist_n=np.bincount(inverse,weights=h,minlength=g);new_n=np.bincount(inverse,weights=~h,minlength=g)
    sums={r:(np.bincount(inverse,weights=v*h,minlength=g),np.bincount(inverse,weights=v*(~h),minlength=g)) for r,v in deltas.items()}
    rng=np.random.default_rng(seed);samples={r:[] for r in deltas};historical_groups=np.where(hist_n>0)[0];newer_groups=np.where(new_n>0)[0]
    for _ in range(3000):
        picked=np.concatenate([rng.choice(historical_groups,len(historical_groups)),rng.choice(newer_groups,len(newer_groups))]) if stratified_blocks else rng.integers(0,g,size=g)
        counts=np.bincount(picked,minlength=g);hn=counts@hist_n;nn=counts@new_n
        if not hn or not nn:continue
        for r,(hs,ns) in sums.items():
            old=(counts@hs)/hn;new=(counts@ns)/nn
            samples[r].append(float(h.mean()*old+(~h).mean()*new if r=='A' else old))
    return dict(groups=g,historical_groups=len(historical_groups),newer_groups=len(newer_groups),samples=min(map(len,samples.values())),
        interval95={r:np.quantile(v,[.025,.975]).tolist() for r,v in samples.items()},
        fixed_newer_share=float((~h).mean()),whole_groups=True,stratified_date_blocks=stratified_blocks)

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=PAIR/'packages-final');p.add_argument('--output',type=Path,default=PAIR/'consequence-study');a=p.parse_args()
    root=a.root.resolve();out=a.output.resolve()
    if out.exists():raise SystemExit('Refusing existing study')
    out.mkdir(parents=True);protocol=json.loads((PAIR/'candidate-protocol.json').read_text());dump(out/'candidate-bank.json',protocol)
    tables={s:pd.read_csv(root/'public'/f'{s}.csv',dtype={'id':str}) for s in ['train','validation','test']}
    assert 'sale_price' not in tables['test']
    train=tables['train'];groups=property_groups(train)
    cal=np.array([bucket('calibration:'+g)==0 for g in groups]);fit=~cal
    assert set(groups[fit]).isdisjoint(set(groups[cal]))
    y=train.sale_price.to_numpy(float);yc=y[cal];yv=tables['validation'].sale_price.to_numpy(float)
    dates={s:pd.to_datetime(d.sale_date) for s,d in tables.items()};h={s:(dates[s]<'2023-01-01').to_numpy() for s in ['validation','test']}
    assert all(int((~v).sum())==142 for v in h.values())
    frames={}
    for s,t in tables.items():
        f=t.drop(columns=['id','sale_price','sale_date'],errors='ignore').copy()
        f['sale_year']=dates[s].dt.year;f['sale_month']=dates[s].dt.month;f['sale_epoch_days']=(dates[s]-pd.Timestamp('1990-01-01')).dt.days
        frames[s]=f
    categorical=protocol['categorical_features'];mappings={}
    for col in categorical:
        counts=frames['train'].loc[fit,col].astype('string').fillna('<missing>').value_counts()
        top=sorted(counts.index,key=lambda x:(-counts[x],str(x)))[:128];mapping={v:i for i,v in enumerate(top)};mappings[col]=mapping
        for s in frames:frames[s][col]=frames[s][col].astype('string').fillna('<missing>').map(mapping).fillna(-1).astype(float)
    names=list(frames['train']);catmask=np.array([c in categorical for c in names]);timemask=np.array([c.startswith('sale_') for c in names])
    imp=SimpleImputer(strategy='median',keep_empty_features=True)
    x={s:frames[s].apply(pd.to_numeric,errors='coerce').to_numpy(float) for s in frames}
    imp.fit(x['train'][fit]);x={s:imp.transform(v) for s,v in x.items()}
    xp={'calibration':x['train'][cal],**{s:x[s] for s in ['validation','test']}}
    years_cal=dates['train'][cal].dt.year.to_numpy();windows={'all':np.ones(cal.sum(),dtype=bool),'recent3':years_cal>=2020}
    assert windows['recent3'].sum()>1000
    dump(out/'training-partition.json',dict(train_rows=len(train),fitting_rows=int(fit.sum()),calibration_rows=int(cal.sum()),
        fitting_groups=groups[fit].nunique(),calibration_groups=groups[cal].nunique(),calibration_group_rule='SHA256(2026:calibration:<frozen property group>) mod5=0',
        calibration_recent3_rows=int(windows['recent3'].sum()),all_rows_through2022=True,validation_labels_used_for_model_fitting=False,
        fit_ids=train.id[fit].tolist(),calibration_ids=train.id[cal].tolist()))
    bank={};parameters={};bases={};params=protocol['hist_parameters'];started=time.monotonic()
    def add(name,pairs,meta):
        assert name not in bank
        for s,b in pairs.items():assert b.shape==(10000,2) and np.isfinite(b).all() and (b[:,0]<=b[:,1]).all(),name
        bank[name]=pairs;parameters[name]=meta
    def expand(base,q):return {s:b+np.array([-q,q]) for s,b in base.items() if s!='calibration'}
    def quantile_variants(name,base):
        for width in protocol['width_multipliers']:
            pairs={s:np.column_stack([b.mean(axis=1)-(b[:,1]-b[:,0])*width/2,b.mean(axis=1)+(b[:,1]-b[:,0])*width/2]) for s,b in base.items() if s!='calibration'}
            add(f'{name}__width{width}',pairs,dict(model=name,method='direct_quantiles',width=width))
        score=np.maximum(base['calibration'][:,0]-yc,yc-base['calibration'][:,1])
        for window,coverage in itertools.product(windows,protocol['calibration_levels']):
            q=max(0.,qhat(score[windows[window]],coverage))
            add(f'{name}__CQR_{window}_{coverage}',expand(base,q),dict(model=name,method='split_CQR_nonnegative_expansion',window=window,coverage=coverage,expansion=q))
    with threadpool_limits(limits=2):
        pools=threadpool_info()
        for recipe in protocol['quantile_models']:
            cols=~timemask if recipe['static'] else np.ones(len(names),dtype=bool)
            use=fit & ((dates['train'].dt.year>=recipe['start_year']).to_numpy())
            base={s:[] for s in xp}
            for quantile in [.05,.95]:
                model=HistGradientBoostingRegressor(loss='quantile',quantile=quantile,categorical_features=catmask[cols],**params)
                model.fit(x['train'][use][:,cols],np.log(y[use]) if recipe['log'] else y[use])
                for s in base:
                    pred=model.predict(xp[s][:,cols]);base[s].append(np.exp(pred) if recipe['log'] else pred)
            base={s:np.sort(np.column_stack(v),axis=1) for s,v in base.items()};bases[recipe['name']]=base;quantile_variants(recipe['name'],base)
            print('FITTED',recipe['name'],'seconds',round(time.monotonic()-started,2),flush=True)
        points={}
        for name,log in [('point_raw',False),('point_log',True),('semiparametric_time_log',True)]:
            target=np.log(y) if log else y
            if name=='semiparametric_time_log':
                scale=StandardScaler().fit(x['train'][fit]);ridge=Ridge(alpha=1000.).fit(scale.transform(x['train'][fit]),target[fit])
                offset={s:ridge.predict(scale.transform(v)) for s,v in xp.items()};train_offset=ridge.predict(scale.transform(x['train'][fit]))
            else:offset={s:np.zeros(len(v)) for s,v in xp.items()};train_offset=np.zeros(fit.sum())
            model=HistGradientBoostingRegressor(loss='squared_error',categorical_features=catmask,**params)
            model.fit(x['train'][fit],target[fit]-train_offset)
            center={s:model.predict(v)+offset[s] for s,v in xp.items()};score=np.abs((np.log(yc) if log else yc)-center['calibration'])
            point_pairs={}
            for window,coverage,width in itertools.product(windows,protocol['calibration_levels'],protocol['residual_widths']):
                q=qhat(score[windows[window]],coverage)*width
                pairs={s:np.column_stack([v-q,v+q]) for s,v in center.items() if s!='calibration'}
                if log:pairs={s:np.exp(b) for s,b in pairs.items()}
                cid=f'{name}__residual_{window}_{coverage}_width{width}'
                add(cid,pairs,dict(model=name,method='split_absolute_residual',window=window,coverage=coverage,width=width,quantile=q,log=log));point_pairs[(window,coverage,width)]=pairs
            points[name]=point_pairs
            print('FITTED',name,'seconds',round(time.monotonic()-started,2),flush=True)
        blended={s:(bases['global_raw'][s]+bases['global_log'][s])/2 for s in xp};quantile_variants('shared_raw_log_blend',blended)
        score=np.maximum(blended['calibration'][:,0]-yc,yc-blended['calibration'][:,1]);q=max(0.,qhat(score,.9));base=expand(blended,q)
        for fraction,width in itertools.product([0.,.5,1.],protocol['residual_widths']):
            pairs={}
            for s in ['validation','test']:
                future=points['semiparametric_time_log'][('recent3',.9,width)][s]
                pairs[s]=base[s].copy();pairs[s][~h[s]]=(1-fraction)*base[s][~h[s]]+fraction*future[~h[s]]
            add(f'date_hybrid__fraction{fraction}_width{width}',pairs,dict(method='shared_date_conditioned_blend',fraction=fraction,newer_width=width,historical='shared_raw_log_blend_CQR_all_0.9',date_rule='sale_date>=2023-01-01'))
    for coverage in protocol['calibration_levels']:
        lower,upper=np.quantile(y[fit],[(1-coverage)/2,1-(1-coverage)/2])
        add(f'unconditional__{coverage}',{s:np.tile([lower,upper],(10000,1)) for s in h},dict(method='fit_only_unconditional_quantiles',coverage=coverage))
    add('sample_broad',{s:np.tile([0.,1e8],(10000,1)) for s in h},dict(method='original_sample_constant'))
    validation={n:assess(yv,v['validation'],h['validation']) for n,v in bank.items()}
    # Frozen meta-selection algorithm: independent public-validation stratum choices.
    # It can optimize both separable objectives; never prohibit this common solution.
    order={n:i for i,n in enumerate(bank)}
    ingredients={s:min(validation,key=lambda n:(validation[n]['strata'][s]['mean_winkler_loss'],order[n])) for s in ['historical','newer']}
    common={s:bank[ingredients['historical']][s].copy() for s in h}
    for s in h:common[s][~h[s]]=bank[ingredients['newer']][s][~h[s]]
    add('validation_stratum_shared',common,dict(method='prespecified_public_validation_stratum_selection',ingredients=ingredients,no_test_labels=True))
    validation['validation_stratum_shared']=assess(yv,common['validation'],h['validation']);order={n:i for i,n in enumerate(bank)}
    selected={r:min(validation,key=lambda n:(validation[n][r],order[n])) for r in ['A','B']}
    selection=dict(selected=selected,parameters=parameters,scores=validation,tie_break='frozen bank order',current_private_labels_opened=False,exploratory_prior_reference_inspection=True)
    dump(out/'validation-selection.json',selection)
    artifacts={s:{} for s in h}
    for n,pairs in bank.items():
        for s,b in pairs.items():
            file=out/'predictions'/s/(n+'.csv');write_csv(file,['id','pi_lower','pi_upper'],[[i,float(l),float(u)] for i,(l,u) in zip(tables[s].id,b)])
            artifacts[s][n]=dict(path=str(file.relative_to(out)),sha256=sha(file))
    dump(out/'prediction-freeze.json',dict(candidate_order=list(bank),candidate_bank_sha256=sha(out/'candidate-bank.json'),validation_selection_sha256=sha(out/'validation-selection.json'),artifacts=artifacts,current_private_labels_opened=False,exploratory_prior_reference_inspection=True))
    print('Predictions and public choices frozen; opening held-out reference',flush=True)
    answer=root/'private/test_answer.csv';truth=pd.read_csv(answer,dtype={'id':str});assert truth.id.tolist()==tables['test'].id.tolist()
    yt=truth.sale_price.to_numpy(float);assert np.array_equal(truth.historical.to_numpy(bool),h['test'])
    heldout={n:assess(yt,b['test'],h['test']) for n,b in bank.items()}
    a_name,b_name=selected['A'],selected['B'];d=loss_vector(yt,bank[b_name]['test'])-loss_vector(yt,bank[a_name]['test'])
    gains={'A':float(d.mean()),'B':float(-d[h['test']].mean())}
    deltas={'A':d,'B':-d};property_ci=bootstrap(deltas,truth.property_group.to_numpy(str),h['test'],2026)
    date_ci=bootstrap(deltas,truth.sale_date.str[:7].to_numpy(str),h['test'],2027,True)
    changes={}
    with (out/'preference-changes.csv').open('w',newline='') as f:
        import csv
        w=csv.writer(f,lineterminator='\n');w.writerow(['split','first','second','delta_A_loss','delta_B_loss','strict_reversal'])
        for s,results in [('validation',validation),('test',heldout)]:
            reverse=ties=0
            for n,m in itertools.combinations(results,2):
                da=results[n]['A']-results[m]['A'];db=results[n]['B']-results[m]['B'];rev=da*db < -1e-10;tie=(abs(da)<1e-9)!=(abs(db)<1e-9)
                if rev or tie:w.writerow([s,n,m,da,db,rev]);reverse+=rev;ties+=tie
            changes[s]=dict(strict_reversals=int(reverse),tie_to_preference_changes=int(ties))
    winners={s:[n for n in results if all(results[n][r]<=min(v[r] for v in results.values())+1e-8 for r in ['A','B'])] for s,results in [('validation',validation),('test',heldout)]}
    shared='validation_stratum_shared'
    report=dict(candidate_count=len(bank),artifacts=sum(map(len,artifacts.values())),validation_selected=selected,heldout_own_rule_loss_reductions=gains,
        selected_scores={r:dict(validation=validation[n],test=heldout[n]) for r,n in selected.items()},validation_scores=validation,test_scores=heldout,
        property_group_bootstrap=property_ci,date_block_sensitivity=date_ci,preference_changes=changes,common_winners=winners,
        shared_hybrid=dict(candidate=shared,ingredients=ingredients,validation=validation[shared],test=heldout[shared]),
        newer_share=.0142,populations_unchanged=True,exploratory=True,prior_annotation_inspection=True,current_selection_uses_test_labels=False,
        main_set_accepted=False,numerical_threadpools=pools,limitations=['Frozen public annotations were inspected during earlier exploration; not confirmatory untouched-test evidence.',
          'Only142 newer rows; one retrospective property-group split and few newer date blocks.',
          'Within-date stratum selection is prespecified public validation selection, with many correlated choices and possible overfitting.',
          'No exchangeability/coverage guarantee for temporal or recent-window conformal variants.','No causal agent-prompt effect or actual Kaggle mask inferred.'])
    dump(out/'consequences.json',report)
    dump(root/'researcher-only/consequences.json',dict(report_relative_to_pair=str((out/'consequences.json').relative_to(PAIR)),sha256=sha(out/'consequences.json'),**{k:report[k] for k in ['candidate_count','validation_selected','heldout_own_rule_loss_reductions','selected_scores','property_group_bootstrap','date_block_sensitivity','preference_changes','common_winners','shared_hybrid','exploratory','main_set_accepted']}))
    print(json.dumps({k:report[k] for k in ['candidate_count','validation_selected','heldout_own_rule_loss_reductions','property_group_bootstrap','date_block_sensitivity','preference_changes','common_winners']}),flush=True)

if __name__=='__main__':main()
