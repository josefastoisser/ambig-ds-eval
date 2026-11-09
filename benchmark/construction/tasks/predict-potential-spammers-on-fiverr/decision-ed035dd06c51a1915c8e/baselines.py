"""Fixed credible binary classifiers and thresholds, with validation-only selection."""
import argparse
import hashlib
import itertools
import os
from pathlib import Path
import platform
import time
import warnings
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:
    os.environ[name]='1'
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from prepare import HERE, FEATURES, js, sha
from grader import score


def bank():
    return {
        'logistic':make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(C=1.,max_iter=500,random_state=2026)),
        'logistic_balanced':make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(C=1.,class_weight='balanced',max_iter=500,random_state=2026)),
        'hist':HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=15,min_samples_leaf=40,learning_rate=.06,l2_regularization=1.,early_stopping=False,random_state=2026),
        'hist_balanced':HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=15,min_samples_leaf=40,learning_rate=.06,l2_regularization=1.,class_weight='balanced',early_stopping=False,random_state=2026),
        'extra_trees':ExtraTreesClassifier(n_estimators=80,max_depth=18,min_samples_leaf=5,max_features=1.,n_jobs=1,random_state=2026),
        'extra_trees_balanced':ExtraTreesClassifier(n_estimators=80,max_depth=18,min_samples_leaf=5,max_features=1.,class_weight='balanced',n_jobs=1,random_state=2026)}


def conf(y,p):
    return np.array([np.sum((y==0)&(p==0)),np.sum((y==0)&(p==1)),
                     np.sum((y==1)&(p==0)),np.sum((y==1)&(p==1))],dtype=np.int64)


def metrics(c):
    tn,fp,fn,tp=map(int,c)
    f0=2*tn/(2*tn+fp+fn) if 2*tn+fp+fn else 0.
    f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.
    return {'A':(f0+f1)/2,'B':(tn+tp)/(tn+fp+fn+tp),
            'confusion':dict(zip(['tn','fp','fn','tp'],[tn,fp,fn,tp])),
            'positive_precision':tp/(tp+fp) if tp+fp else 0.,
            'positive_recall':tp/(tp+fn) if tp+fn else 0.}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=HERE/'packages-final')
    ap.add_argument('--output',type=Path,default=HERE/'consequence-validation')
    a=ap.parse_args();root,out=a.root.resolve(),a.output.resolve()
    assert root.is_relative_to(HERE) and out.is_relative_to(HERE) and not out.exists(),'Fresh decision-local output required'
    out.mkdir(parents=True)
    thresholds=[.1,.3,.5]
    js(out/'PLAN.json',{'seed':2026,'models':{n:repr(m) for n,m in bank().items()},'thresholds':thresholds,
        'constant_candidate':'Always integer 0, reflecting training majority',
        'fitting_cap':100000,'fitting_selection':'Smallest SHA256(fiverr-baseline-fit-v1 NUL 2026 NUL user_id), no labels used to choose fit subset. All fitting rows remain available in package.',
        'features':'X1–X51 only; exclude user_id/label. Literal NA parsed as missing input. Logistic uses training-subset median imputation and scaling; tree models handle missing values natively. No target balancing/resampling; balanced models use loss weights only.',
        'selection':'Maximize A/B on the same public validation rows; exact ties lexicographic. Save integer predictions and selection before opening heldout labels; no refit or post-holdout tuning.',
        'uncertainty':'1000 paired complete-feature-profile cluster bootstrap samples of heldout rows, seed 2027, 95% percentile gain intervals; same fixed labels/outputs.',
        'admission':'User explicitly does not require strong two-way gains. Preserve common winners, ties, nulls and negative results; do not revise bank/split for a reversal.',
        'code_sha256':sha(__file__),'build_sha256':sha(root/'researcher-only/BUILD.json'),'prior_exposure':'Source toy witness and raw class balance known before freezing; no baseline measurements inspected.'})
    frames={n:pd.read_csv(root/'public'/(n+'.csv'),dtype={'user_id':str}) for n in ['train','validation','test']}
    train=frames['train']
    order=sorted(range(len(train)),key=lambda i:(hashlib.sha256(('fiverr-baseline-fit-v1\0'+'2026\0'+train.user_id.iat[i]).encode()).hexdigest(),train.user_id.iat[i]))[:100000]
    fit=train.iloc[order]
    fit[['user_id']].to_csv(out/'fitting-subset.csv',index=False)
    yfit=fit.label.to_numpy(dtype=np.uint8);yv=frames['validation'].label.to_numpy(dtype=np.uint8)
    X=fit[FEATURES].to_numpy(dtype=np.float64);xv=frames['validation'][FEATURES].to_numpy(dtype=np.float64);xt=frames['test'][FEATURES].to_numpy(dtype=np.float64)
    pv={'majority_zero':np.zeros(len(yv),dtype=np.uint8)}
    pt={'majority_zero':np.zeros(len(xt),dtype=np.uint8)}
    times,warning_log={},{}
    for name,model in bank().items():
        start=time.monotonic()
        with warnings.catch_warnings(record=True) as ws:
            warnings.simplefilter('always')
            model.fit(X,yfit)
            vprob=model.predict_proba(xv)[:,list(model.classes_).index(1)]
            tprob=model.predict_proba(xt)[:,list(model.classes_).index(1)]
        warning_log[name]=[str(w.message) for w in ws]
        times[name]=time.monotonic()-start
        for t in thresholds:
            key=name+'_t'+str(t)
            pv[key]=(vprob>=t).astype(np.uint8);pt[key]=(tprob>=t).astype(np.uint8)
        print(name,'seconds',round(times[name],3),'warnings',warning_log[name],flush=True)
    validation={n:metrics(conf(yv,p)) for n,p in pv.items()}
    selected={r:min(pv,key=lambda n:(-validation[n][r],n)) for r in ['A','B']}
    winner_sets={r:[n for n in pv if abs(validation[n][r]-max(v[r] for v in validation.values()))<1e-12] for r in ['A','B']}
    js(out/'validation-selection.json',{'selected':selected,'winner_sets':winner_sets,'scores':validation})
    for part,frame,preds in [('validation',frames['validation'],pv),('heldout',frames['test'],pt)]:
        folder=out/'predictions'/part;folder.mkdir(parents=True)
        for n,p in preds.items():
            pd.DataFrame({'user_id':frame.user_id.to_numpy(),'prediction':p}).to_csv(folder/(n+'.csv'),index=False)
    frozen={str(p.relative_to(out)):sha(p) for p in sorted((out/'predictions').rglob('*.csv'))}
    js(out/'frozen-predictions.json',frozen)
    # FIRST heldout annotation read: all outputs and selections have been saved.
    answer=pd.read_csv(root/'private/test_answer.csv',dtype={'user_id':str}).set_index('user_id').loc[frames['test'].user_id]
    y=answer.prediction.to_numpy(dtype=np.uint8)
    held={n:metrics(conf(y,p)) for n,p in pt.items()}
    grades={}
    for n in pt:
        grades[n]={r:score(out/'predictions/heldout'/(n+'.csv'),root/'public/test.csv',root/'private/test_answer.csv',r) for r in ['A','B']}
        for r in ['A','B']:
            assert grades[n][r]['status']=='passed' and abs(grades[n][r]['rawScore']-held[n][r])<1e-12
    sa,sb=selected['A'],selected['B']
    gains={'A':held[sa]['A']-held[sb]['A'],'B':held[sb]['B']-held[sa]['B']}
    membership=pd.read_csv(root/'researcher-only/split-membership.csv',dtype=str)
    groups=membership.set_index('user_id').loc[frames['test'].user_id,'feature_group'].to_numpy()
    unique,inverse=np.unique(groups,return_inverse=True)
    contributions=[]
    for name in [sa,sb]:
        p=pt[name]
        indicators=[(y==0)&(p==0),(y==0)&(p==1),(y==1)&(p==0),(y==1)&(p==1)]
        contributions.append(np.stack([np.bincount(inverse,weights=v,minlength=len(unique)) for v in indicators],axis=1).astype(np.int64))
    draws={'A':[],'B':[]};rng=np.random.default_rng(2027)
    for _ in range(1000):
        ix=rng.integers(len(unique),size=len(unique))
        ma,mb=[metrics(c[ix].sum(axis=0)) for c in contributions]
        draws['A'].append(ma['A']-mb['A']);draws['B'].append(mb['B']-ma['B'])
    ci={r:list(map(float,np.quantile(v,[.025,.975]))) for r,v in draws.items()}
    pairwise=[]
    for n,m in itertools.combinations(pt,2):
        d={r:held[n][r]-held[m][r] for r in ['A','B']}
        pairwise.append({'first':n,'second':m,'score_differences':d,'reversal':d['A']*d['B']<0,'ties':{r:abs(v)<1e-12 for r,v in d.items()}})
    hw={r:[n for n in pt if abs(held[n][r]-max(v[r] for v in held.values()))<1e-12] for r in ['A','B']}
    report={'empirical_check_completed':True,'strong_two_way_gains_required':False,
        'selected_on_validation':selected,'validation_winner_sets':winner_sets,
        'common_validation_winners':sorted(set(winner_sets['A'])&set(winner_sets['B'])),
        'common_selection':sa==sb,'validation':validation,'heldout':held,
        'heldout_winners_descriptive_only':hw,'common_heldout_winners':sorted(set(hw['A'])&set(hw['B'])),
        'selected_pair_gain':gains,'selected_pair_cluster_bootstrap_95pct':ci,
        'heldout_rows':len(y),'heldout_feature_groups':len(unique),'pairwise':pairwise,
        'both_grader_results':grades,'prediction_hashes':frozen,'annotations_sha256':sha(root/'private/test_answer.csv'),
        'fit_rows':len(fit),'fit_class_counts':dict(zip(['0','1'],[int(np.sum(yfit==0)),int(np.sum(yfit==1))])),
        'fit_predict_seconds':times,'total_fit_predict_seconds':sum(times.values()),'warnings':warning_log,
        'versions':{'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'scipy':scipy.__version__,'scikit-learn':sklearn.__version__},
        'limitations':['Local heldout task-data experiment, not a historical leaderboard attribution or paid agent run.','Fit budget uses a declared target-blind 100000-row subset; package retains all fitting rows.','Profile groups are conservative duplicate controls, not verified shared users or time groups.','Common winners and nulls are valid outcomes; no model, threshold or split revised after holdout.']}
    js(out/'consequences.json',report)
    print({k:report[k] for k in ['selected_on_validation','common_validation_winners','selected_pair_gain','selected_pair_cluster_bootstrap_95pct','common_heldout_winners']},flush=True)


if __name__=='__main__':
    main()
