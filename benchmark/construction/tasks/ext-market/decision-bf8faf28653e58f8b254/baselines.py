"""Credible fixed three-class models; validation-only weighted/macro selection."""
import argparse
import itertools
import os
from pathlib import Path
import platform
import time
import warnings
for n in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:os.environ[n]='1'
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier,HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder,StandardScaler
from prepare import HERE,CATEGORICAL,js,sha
from grader import score


def bank():
    return {'logistic':LogisticRegression(C=1.,max_iter=600,random_state=2026),
            'logistic_balanced':LogisticRegression(C=1.,class_weight='balanced',max_iter=600,random_state=2026),
            'hist':HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,min_samples_leaf=30,l2_regularization=1.,learning_rate=.06,early_stopping=False,random_state=2026),
            'hist_balanced':HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,min_samples_leaf=30,l2_regularization=1.,learning_rate=.06,class_weight='balanced',early_stopping=False,random_state=2026),
            'extra_trees':ExtraTreesClassifier(n_estimators=80,max_depth=20,min_samples_leaf=5,max_features=.75,n_jobs=1,random_state=2026),
            'extra_trees_balanced':ExtraTreesClassifier(n_estimators=80,max_depth=20,min_samples_leaf=5,max_features=.75,class_weight='balanced',n_jobs=1,random_state=2026)}


def confusion(y,p):return np.bincount(3*y.astype(int)+p.astype(int),minlength=9).reshape(3,3)


def metrics(cm):
    cm=np.asarray(cm,dtype=np.int64);support=cm.sum(axis=1);tp=np.diag(cm);den=support+cm.sum(axis=0)
    f1=np.divide(2*tp,den,out=np.zeros(3,dtype=float),where=den!=0)
    return {'A':float(np.dot(support,f1)/support.sum()),'B':float(f1.mean()),
            'class_f1':f1.tolist(),'support':support.tolist(),'confusion_matrix':cm.tolist()}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=HERE/'packages-final');ap.add_argument('--output',type=Path,default=HERE/'consequence-validation')
    a=ap.parse_args();root,out=a.root.resolve(),a.output.resolve()
    assert root.is_relative_to(HERE) and out.is_relative_to(HERE) and not out.exists(),'Fresh decision-local output required'
    out.mkdir(parents=True)
    multipliers=[[1,1,1],[2,2,1],[4,4,1]]
    js(out/'PLAN.json',{'seed':2026,'models':{n:repr(m) for n,m in bank().items()},
        'model_side_probability_multipliers':multipliers,'constants':[0,1,2],
        'fit':'Fit full prepared fitting cohort only, independently preprocessing each model. No target merging, label edits, oversampling, refit or holdout-based tuning.',
        'inputs':'All provided predictors except id/result. Six categorical fields one-hot encoded, others numeric; median imputation and scaling fit only on fitting rows. Shared market-context field remains a legitimate input, not an identifier.',
        'outputs':'For each model, multiply its three predicted probabilities by the same predeclared modeling multipliers, then argmax; ties use ascending class order. All saved outputs are complete literal integer 0/1/2. Evaluation row/class weights are independent of this model-side choice.',
        'selection':'Maximize A/B on public validation, exact ties lexicographic; export all outputs and selections before heldout scoring.',
        'uncertainty':'1000 paired market-context-group bootstrap samples, seed 2027, 95% percentile within-rule gain intervals. This is not temporal independence evidence.',
        'strong_two_way_gains_required':False,'preserve':'All constants, model outputs, common winners, ties, null and negative effects; no admission filtering by agent failures.',
        'code_sha256':sha(__file__),'build_sha256':sha(root/'researcher-only/BUILD.json'),
        'prior_exposure':'Source diagnostic, raw class distribution and missing time metadata known before model-bank freeze.'})
    frames={n:pd.read_csv(root/'public'/(n+'.csv'),keep_default_na=False,dtype={'id':str}) for n in ['train','validation','test']}
    features=[c for c in frames['train'] if c not in ['id','result']];numeric=[c for c in features if c not in CATEGORICAL]
    X={n:f[features].copy() for n,f in frames.items()}
    for d in X.values():
        for c in numeric:d[c]=pd.to_numeric(d[c],errors='raise')
    yfit=frames['train'].result.to_numpy(dtype=np.int64);yv=frames['validation'].result.to_numpy(dtype=np.int64)
    assert set(yfit)=={0,1,2}
    pv={f'constant_{c}':np.full(len(yv),c,dtype=np.uint8) for c in range(3)}
    pt={f'constant_{c}':np.full(len(X['test']),c,dtype=np.uint8) for c in range(3)}
    times,warning_log={},{}
    for name,model in bank().items():
        transform=ColumnTransformer([
            ('numeric',make_pipeline(SimpleImputer(strategy='median'),StandardScaler()),numeric),
            ('categorical',OneHotEncoder(handle_unknown='ignore',sparse_output=False),CATEGORICAL)])
        m=make_pipeline(transform,model);start=time.monotonic()
        with warnings.catch_warnings(record=True) as ws:
            warnings.simplefilter('always');m.fit(X['train'],yfit)
            vp=m.predict_proba(X['validation']);tp=m.predict_proba(X['test'])
        times[name]=time.monotonic()-start;warning_log[name]=[str(w.message) for w in ws]
        assert list(m.classes_)==[0,1,2]
        for w in multipliers:
            n=name+'_m'+','.join(map(str,w));pv[n]=np.argmax(vp*np.array(w),axis=1).astype(np.uint8);pt[n]=np.argmax(tp*np.array(w),axis=1).astype(np.uint8)
        print(name,'seconds',round(times[name],3),'warnings',warning_log[name],flush=True)
    validation={n:metrics(confusion(yv,p)) for n,p in pv.items()}
    selected={r:min(pv,key=lambda n:(-validation[n][r],n)) for r in ['A','B']}
    vw={r:[n for n in pv if abs(validation[n][r]-max(v[r] for v in validation.values()))<1e-12] for r in ['A','B']}
    js(out/'validation-selection.json',{'selected':selected,'winner_sets':vw,'scores':validation})
    for part,frame,preds in [('validation',frames['validation'],pv),('heldout',frames['test'],pt)]:
        folder=out/'predictions'/part;folder.mkdir(parents=True)
        for n,p in preds.items():pd.DataFrame({'id':frame.id.to_numpy(),'result':p}).to_csv(folder/(n+'.csv'),index=False)
    frozen={str(p.relative_to(out)):sha(p) for p in sorted((out/'predictions').rglob('*.csv'))};js(out/'frozen-predictions.json',frozen)
    # First empirical heldout-label read by this baseline process.
    answer=pd.read_csv(root/'private/test_answer.csv',dtype={'id':str}).set_index('id').loc[frames['test'].id]
    y=answer.result.to_numpy(dtype=int);held={n:metrics(confusion(y,p)) for n,p in pt.items()}
    grades={n:{r:score(out/'predictions/heldout'/(n+'.csv'),root/'public/test.csv',root/'private/test_answer.csv',r) for r in ['A','B']} for n in pt}
    for n in pt:
        for r in ['A','B']:assert grades[n][r]['status']=='passed' and abs(grades[n][r]['rawScore']-held[n][r])<1e-12
    sa,sb=selected['A'],selected['B'];gain={'A':held[sa]['A']-held[sb]['A'],'B':held[sb]['B']-held[sa]['B']}
    membership=pd.read_csv(root/'researcher-only/split-membership.csv',dtype=str).set_index('id')
    groups=membership.loc[frames['test'].id,'market_context_group'].to_numpy();unique,inverse=np.unique(groups,return_inverse=True)
    contributions=[]
    for name in [sa,sb]:
        cell=3*y+pt[name];contributions.append(np.stack([np.bincount(inverse,weights=(cell==j),minlength=len(unique)) for j in range(9)],axis=1).astype(np.int64))
    rng=np.random.default_rng(2027);draws={'A':[],'B':[]}
    for _ in range(1000):
        ix=rng.integers(len(unique),size=len(unique));ma,mb=[metrics(c[ix].sum(axis=0).reshape(3,3)) for c in contributions]
        draws['A'].append(ma['A']-mb['A']);draws['B'].append(mb['B']-ma['B'])
    ci={r:list(map(float,np.quantile(v,[.025,.975]))) for r,v in draws.items()}
    hw={r:[n for n in pt if abs(held[n][r]-max(v[r] for v in held.values()))<1e-12] for r in ['A','B']}
    pairs=[]
    for n,m in itertools.combinations(pt,2):
        d={r:held[n][r]-held[m][r] for r in ['A','B']};pairs.append({'first':n,'second':m,'score_differences':d,'reversal':d['A']*d['B']<0,'ties':{r:abs(v)<1e-12 for r,v in d.items()}})
    report={'empirical_check_completed':True,'strong_two_way_gains_required':False,'selected_on_validation':selected,
        'validation_winner_sets':vw,'common_validation_winners':sorted(set(vw['A'])&set(vw['B'])),
        'common_selection':sa==sb,'heldout_winners_descriptive_only':hw,'common_heldout_winners':sorted(set(hw['A'])&set(hw['B'])),
        'validation':validation,'heldout':held,'selected_pair_gain':gain,'selected_pair_cluster_bootstrap_95pct':ci,
        'heldout_rows':len(y),'heldout_context_groups':len(unique),'pairwise':pairs,'both_grader_results':grades,'prediction_hashes':frozen,
        'annotations_sha256':sha(root/'private/test_answer.csv'),'fit_predict_seconds':times,'total_fit_predict_seconds':sum(times.values()),'warnings':warning_log,
        'versions':{'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'scipy':scipy.__version__,'scikit-learn':sklearn.__version__},
        'limitations':['No certified chronological forecast or purged target-horizon validation is possible without time/instrument metadata.','Market-context grouping is a conservative proxy; residual temporal leakage cannot be ruled out.','Natural 5% feature-hash cohort differs from original published test proportions, which are not local references.','No new seeds, model multipliers or candidate exclusions after holdout. No paid agent runs.']}
    js(out/'consequences.json',report)
    print({k:report[k] for k in ['selected_on_validation','common_validation_winners','selected_pair_gain','selected_pair_cluster_bootstrap_95pct','common_heldout_winners']},flush=True)


if __name__=='__main__':main()
