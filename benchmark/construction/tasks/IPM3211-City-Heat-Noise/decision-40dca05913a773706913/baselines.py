"""Independent per-target baselines; preserve a possible common A/B winner."""
import argparse
import itertools
import json
import os
import platform
import time
from pathlib import Path
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:
    os.environ[name] = '1'
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from data_tools import TARGETS
from prepare import HERE, js, sha
from grader import score


def features(frame):
    d = frame.drop(columns=[c for c in TARGETS+['id_unique','id_participant','time','ws_timestamp_start','ws_timestamp_location'] if c in frame]).copy()
    # Participant identities, response labels and unique row IDs never enter X.
    t = pd.to_datetime(frame.time,utc=True)
    hour = t.dt.hour+t.dt.minute/60
    d['hour_sin'] = np.sin(2*np.pi*hour/24)
    d['hour_cos'] = np.cos(2*np.pi*hour/24)
    d['day_of_week'] = t.dt.dayofweek
    d['month'] = t.dt.month
    cats = [c for c in d if c.startswith('q_')]
    for c in d:
        if c not in cats:
            d[c] = pd.to_numeric(d[c],errors='coerce')
    return d,cats


def model_bank():
    return {'majority':DummyClassifier(strategy='most_frequent'),
            'logistic':LogisticRegression(C=1.,max_iter=1500,random_state=2026),
            'random_forest':RandomForestClassifier(n_estimators=160,min_samples_leaf=3,max_features='sqrt',n_jobs=1,random_state=2026),
            'extra_trees':ExtraTreesClassifier(n_estimators=160,min_samples_leaf=3,max_features='sqrt',n_jobs=1,random_state=2026),
            'hist_boost':HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=7,learning_rate=.06,l2_regularization=1.,early_stopping=False,random_state=2026)}


def metrics(y,p):
    acc = (y == p).mean(axis=0)
    return {'A':float(acc.mean()), 'B':float(acc[3]),
            'per_target':{t:float(a) for t,a in zip(TARGETS,acc)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=HERE/'packages-final')
    ap.add_argument('--output',type=Path,default=HERE/'consequence-validation')
    a = ap.parse_args()
    root,out = a.root.resolve(),a.output.resolve()
    assert out.is_relative_to(HERE) and not out.exists(), 'Fresh case-local output required'
    out.mkdir(parents=True)
    plan = {'seed':2026,'models':{n:repr(m) for n,m in model_bank().items()},
            'fit':'Five classifier families, fitted independently per target on train only. Same input features for every target. No target-derived features, label imputation, missing-label classes, or refit.',
            'independent_selection':'Select best family independently for each target on public validation; exact per-target ties lexicographic. Assemble four selected columns into independent_validation_best.',
            'rule_selection':'Maximize validation A/B over uniform-family and independently assembled outputs. Exact ties prefer independent_validation_best, then lexicographic. Preserve common winners.',
            'feature_preprocessing':'Numeric median plus missing indicators, standard scaling; categorical missing input sentinel and one-hot unknown ignored. Fit preprocessors only on fitting participants. Literal None in labels preserved.',
            'budget':'One thread; modest local fits. No paid model/agent runs.',
            'meaningful_gain_threshold':{'absolute_accuracy':.01},
            'uncertainty':'2000 paired participant-cluster bootstrap draws, seed 2027, 95% percentile intervals; same rows and four targets under both rules.',
            'code_sha256':sha(__file__),'build_sha256':sha(root/'researcher-only/BUILD.json'),
            'prior_exposure':'Screening toy witness known; no candidate outcomes seen before protocol freeze.'}
    js(out/'PLAN.json',plan)
    frames={n:pd.read_csv(root/'public'/(n+'.csv'),keep_default_na=False,dtype={'id_unique':str,'id_participant':str}) for n in ['train','validation','test']}
    X,cats = features(frames['train'])
    xv,_ = features(frames['validation']);xt,_ = features(frames['test'])
    numeric = [c for c in X if c not in cats]
    yv = frames['validation'][TARGETS].to_numpy()
    pv,pt,validation,fit_seconds = {},{},{},{}
    def prep():
        return ColumnTransformer([
            ('numeric',make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),StandardScaler()),numeric),
            ('categorical',make_pipeline(SimpleImputer(missing_values='',strategy='constant',fill_value='__missing_input__',keep_empty_features=True),OneHotEncoder(handle_unknown='ignore',sparse_output=False)),cats)])
    for name in model_bank():
        vp,hp = [],[]
        for target in TARGETS:
            m = make_pipeline(prep(),model_bank()[name])
            start = time.monotonic()
            m.fit(X,frames['train'][target])
            vp.append(m.predict(xv));hp.append(m.predict(xt))
            fit_seconds[name+'/'+target] = time.monotonic()-start
        pv[name],pt[name] = np.stack(vp,axis=1),np.stack(hp,axis=1)
        validation[name] = metrics(yv,pv[name])
        print(name,json.dumps(validation[name]),flush=True)
    per_target = {t:min(pv,key=lambda n:(-validation[n]['per_target'][t],n)) for t in TARGETS}
    pv['independent_validation_best'] = np.stack([pv[per_target[t]][:,j] for j,t in enumerate(TARGETS)],axis=1)
    pt['independent_validation_best'] = np.stack([pt[per_target[t]][:,j] for j,t in enumerate(TARGETS)],axis=1)
    validation['independent_validation_best'] = metrics(yv,pv['independent_validation_best'])
    selected = {r:min(pv,key=lambda n:(-validation[n][r],n!='independent_validation_best',n)) for r in ['A','B']}
    js(out/'validation-selection.json',{'selected':selected,'per_target_selected':per_target,'scores':validation})
    for part,frame,preds in [('validation',frames['validation'],pv),('heldout',frames['test'],pt)]:
        for name,pred in preds.items():
            dest=out/'predictions'/part/(name+'.csv');dest.parent.mkdir(parents=True,exist_ok=True)
            d=pd.DataFrame(pred,columns=TARGETS);d.insert(0,'id_unique',frame.id_unique.to_numpy());d.to_csv(dest,index=False)
    frozen={str(p.relative_to(out)):sha(p) for p in sorted((out/'predictions').rglob('*.csv'))}
    js(out/'frozen-predictions.json',frozen)
    # First read of heldout annotations follows fixed prediction export/selection.
    ref=pd.read_csv(root/'private/test_answer.csv',keep_default_na=False,dtype={'id_unique':str}).set_index('id_unique').loc[frames['test'].id_unique]
    y=ref[TARGETS].to_numpy()
    held={n:metrics(y,p) for n,p in pt.items()}
    grades={n:{r:score(out/'predictions/heldout'/(n+'.csv'),root/'public/test.csv',root/'private/test_answer.csv',r) for r in ['A','B']} for n in pt}
    for n in pt:
        for r in ['A','B']:
            assert grades[n][r]['status']=='passed' and abs(grades[n][r]['rawScore']-held[n][r])<1e-12
    sa,sb=selected['A'],selected['B']
    gain={'A':held[sa]['A']-held[sb]['A'],'B':held[sb]['B']-held[sa]['B']}
    people=frames['test'].id_participant.to_numpy();unique=np.unique(people)
    indices={p:np.flatnonzero(people==p) for p in unique};rng=np.random.default_rng(2027)
    draws={'A':[],'B':[]}
    for _ in range(2000):
        ix=np.concatenate([indices[p] for p in rng.choice(unique,len(unique),replace=True)])
        ma,mb=metrics(y[ix],pt[sa][ix]),metrics(y[ix],pt[sb][ix])
        draws['A'].append(ma['A']-mb['A']);draws['B'].append(mb['B']-ma['B'])
    ci={r:list(map(float,np.quantile(draws[r],[.025,.975]))) for r in draws}
    evidence={r:gain[r]>=.01 and ci[r][0]>0 for r in gain}
    winners={r:[n for n in pt if abs(held[n][r]-max(held[m][r] for m in pt))<1e-12] for r in ['A','B']}
    pairwise=[]
    for n,m in itertools.combinations(pt,2):
        d={r:held[n][r]-held[m][r] for r in ['A','B']}
        pairwise.append({'first':n,'second':m,'score_differences':d,'reversal':d['A']*d['B']<0,'ties':{r:abs(d[r])<1e-12 for r in d}})
    report={'empirical_check_completed':True,'main_adaptation_criterion_passed':all(evidence.values()),
            'status':'two_way_evidence' if all(evidence.values()) else 'common_winner_or_null_preserved',
            'selected_on_validation':selected,'independent_per_target_selection':per_target,
            'common_validation_selection':sa==sb,'validation':validation,'heldout':held,'heldout_winners_descriptive_only':winners,
            'common_heldout_winners':sorted(set(winners['A'])&set(winners['B'])),
            'selected_pair_gain':gain,'selected_pair_cluster_bootstrap_95pct':ci,'directional_evidence':evidence,
            'heldout_rows':len(y),'heldout_participants':len(unique),'pairwise':pairwise,'both_grader_results':grades,
            'fit_predict_seconds':fit_seconds,'total_fit_predict_seconds':sum(fit_seconds.values()),
            'prediction_hashes':frozen,'annotations_sha256':sha(root/'private/test_answer.csv'),
            'versions':{'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'scipy':scipy.__version__,'scikit-learn':sklearn.__version__},
            'limitations':['Independent models can satisfy both objectives without an imposed resource tradeoff; never degrade other columns to force a reversal.','One fixed participant split; bootstrap exploratory.','No real agent/Kaggle leaderboard experiment. Raw original test labels unavailable.','All complete outputs, common winners, ties and negative/null effects retained.']}
    js(out/'consequences.json',report)
    print(json.dumps({k:report[k] for k in ['status','selected_on_validation','independent_per_target_selection','selected_pair_gain','selected_pair_cluster_bootstrap_95pct','common_heldout_winners']},indent=2))


if __name__=='__main__':
    main()
