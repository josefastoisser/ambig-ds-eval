"""Frozen cheap image-model/decoder bank. All selection precedes private scoring."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='2'
import argparse,csv,hashlib,json,time
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image
from sklearn.ensemble import RandomForestClassifier,ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from prepare import PAIR,dump,sha,write_csv
from grader import distance,evaluate

def rows(p):return list(csv.DictReader(p.open()))
def features(p):
    with Image.open(p) as im:
        w,h=im.size;rgb=np.asarray(im.convert('RGB').resize((64,64),Image.Resampling.BILINEAR),dtype=float)/255
        hsv=np.asarray(im.convert('HSV').resize((64,64),Image.Resampling.BILINEAR),dtype=float)/255
    gray=rgb@np.array([.299,.587,.114]);color=[]
    for a in [rgb,hsv]:
        for k in range(3):color.extend(np.histogram(a[:,:,k],bins=16,range=(0,1),density=False)[0]/4096)
        cells=a.reshape(4,16,4,16,3);color.extend(cells.mean(axis=(1,3)).ravel());color.extend(cells.std(axis=(1,3)).ravel())
    color.extend([np.log1p(w),np.log1p(h),np.log(w/h)]);color=np.array(color)
    gy,gx=np.gradient(gray);m=np.hypot(gx,gy);bins=np.floor((np.arctan2(gy,gx)%np.pi)/np.pi*9).astype(int).clip(0,8)
    hist=np.stack([np.where(bins==k,m,0).reshape(8,8,8,8).sum(axis=(1,3)) for k in range(9)],axis=-1)
    blocks=[]
    for a in range(7):
        for b in range(7):
            v=hist[a:a+2,b:b+2].ravel();v=v/np.sqrt(v@v+1e-8);v=np.minimum(v,.2);blocks.extend(v/np.sqrt(v@v+1e-8))
    center=gray[1:-1,1:-1];lbp=np.zeros(center.shape,dtype=np.uint8)
    for k,(dy,dx) in enumerate([(-1,-1),(-1,0),(-1,1),(0,1),(1,1),(1,0),(1,-1),(0,-1)]):lbp|=((gray[1+dy:63+dy,1+dx:63+dx]>=center).astype(np.uint8)<<k)
    texture=np.r_[blocks,np.bincount(lbp.ravel(),minlength=256)/lbp.size,gray.reshape(8,8,8,8).mean(axis=(1,3)).ravel()]
    return color,texture

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=PAIR/'packages-final');p.add_argument('--output',type=Path,default=PAIR/'consequence-study');a=p.parse_args();root=a.root;out=a.output
    if out.exists():raise SystemExit('Refusing existing candidate study')
    out.mkdir();start=time.monotonic();datasets={s:rows(root/'public'/f'{s}.csv') for s in ['train','validation','test']};o=json.loads((root/'public/taxonomy.json').read_text());e=json.loads((root/'public/taxonomy-extended.json').read_text());labels=sorted(o);extended=sorted(e);li={n:i for i,n in enumerate(labels)};y=np.array([li[r['concept_name']] for r in datasets['train']]);val_y=np.array([li[r['concept_name']] for r in datasets['validation']]);dA=np.array([[distance(x,z,e) for z in labels] for x in labels]);dB=np.array([[distance(x,z,e) for z in extended] for x in labels]);dAm=np.array([[distance(x,z,e) if z in o else 12 for z in extended] for x in labels]);models={};timings={};X={};featstart=time.monotonic()
    for part,rs in datasets.items():
        feats=[features(root/'public'/r['crop_path']) for r in rs];X[part]={'color':np.array([v[0] for v in feats]),'texture':np.array([v[1] for v in feats])};X[part]['combined']=np.c_[X[part]['color'],X[part]['texture']]
    timings['feature_seconds']=time.monotonic()-featstart
    for kind in ['color','texture','combined']:
        scaler=StandardScaler().fit(X['train'][kind])
        for part in X:X[part][kind+'_scaled']=scaler.transform(X[part][kind])
    specifications=[('rf_color','color',RandomForestClassifier(n_estimators=160,min_samples_leaf=2,max_features=.7,n_jobs=1,random_state=2026)),('rf_texture','texture',RandomForestClassifier(n_estimators=160,min_samples_leaf=2,max_features='sqrt',n_jobs=1,random_state=2026)),('rf_combined','combined',RandomForestClassifier(n_estimators=192,min_samples_leaf=1,max_features='sqrt',n_jobs=1,random_state=2026)),('extra_combined','combined',ExtraTreesClassifier(n_estimators=192,min_samples_leaf=2,max_features='sqrt',n_jobs=1,random_state=2026))]
    for C in [.1,1]:specifications.append((f'logistic_{C}','combined_scaled',LogisticRegression(C=C,max_iter=600,tol=1e-4)))
    for k in [5,15]:specifications.append((f'knn_{k}','combined_scaled',KNeighborsClassifier(n_neighbors=k,weights='distance',n_jobs=1)))
    with threadpool_limits(limits=2):
        for name,kind,model in specifications:
            st=time.monotonic();model.fit(X['train'][kind],y);models[name]={}
            for part in ['validation','test']:
                pr=np.zeros((len(datasets[part]),79));pr[:,model.classes_.astype(int)]=model.predict_proba(X[part][kind]);models[name][part]=pr
            timings[name]=time.monotonic()-st
        prior=(np.bincount(y,minlength=79)+.25)/(len(y)+79*.25);models['train_prior']={part:np.tile(prior,(len(datasets[part]),1)) for part in ['validation','test']}
        # Direct coarse-rank probabilities offer support to unseen fine-grained targets.
        coarse={}
        for rank in ['Phylum','Class','Order']:
            names=[o[labels[i]][rank] or '<null>' for i in y];clf=RandomForestClassifier(n_estimators=128,min_samples_leaf=3,n_jobs=1,random_state=2026);clf.fit(X['train']['combined'],names);coarse[rank]=(clf,{part:clf.predict_proba(X[part]['combined']) for part in ['validation','test']})
        models['hierarchical']={}
        for part in ['validation','test']:
            pr=np.tile(np.power(prior,.25),(len(datasets[part]),1))
            for rank,(clf,probs) in coarse.items():
                lookup={n:i for i,n in enumerate(clf.classes_)}
                for j,name in enumerate(labels):
                    k=lookup.get(o[name][rank] or '<null>');pr[:,j]*=(probs[part][:,k] if k is not None else np.zeros(len(pr)))+.01
            pr/=pr.sum(axis=1,keepdims=True);models['hierarchical'][part]=pr
    models['shared_ensemble']={part:sum(models[n][part] for n in ['rf_color','rf_texture','rf_combined','extra_combined','logistic_1','hierarchical'])/6 for part in ['validation','test']}
    predictions={};bank=[]
    def add(name,pred,description):predictions[name]=pred;bank.append(dict(name=name,description=description))
    ranks=['Kingdom','Phylum','Class','Order','Family','Genus','Species']
    original_index={name:extended.index(name) for name in labels}
    for model,parts in models.items():
        decoders={'map':lambda pr:np.array(labels)[np.argmax(pr,axis=1)],'expected_A':lambda pr:np.array(labels)[np.argmin(pr@dA,axis=1)],'expected_B':lambda pr:np.array(extended)[np.argmin(pr@dB,axis=1)]}
        for mix in [.25,.5,.75]:decoders[f'mixed_{mix}']=lambda pr,t=mix:np.array(extended)[np.argmin(pr@(t*dAm+(1-t)*dB),axis=1)]
        # Each posterior supplies strong solutions constrained to the common79 set.
        for decoder,fn in decoders.items():add(model+'__'+decoder,{part:list(fn(pr)) for part,pr in parts.items()},f'{model}, {decoder}; fitted on training only')
        for eligibility in ['original','extended']:
            allowed=o if eligibility=='original' else e
            for threshold in [.4,.6,.8,.95]:
                result={}
                for part,pr in parts.items():
                    preds=[]
                    for row in pr:
                        leaf=labels[int(np.argmax(row))];chain=[leaf]+[o[leaf][r] for r in reversed(ranks) if o[leaf][r] is not None];choice=leaf
                        for node in dict.fromkeys(chain):
                            if node not in allowed:continue
                            descendants=[j for j,n in enumerate(labels) if all(v is None or o[n][rank]==v for rank,v in e[node].items())]
                            choice=node
                            if sum(row[descendants])>=threshold:break
                        preds.append(choice)
                    result[part]=preds
                add(f'{model}__backoff_{eligibility}_{threshold}',result,f'MAP lineage backoff within {eligibility} names; posterior descendant mass >= {threshold}; fallback coarsest eligible lineage')
    majority=labels[int(np.bincount(y,minlength=79).argmax())]
    for name,value in [('majority',majority),('all_unknown',''),('root_Animalia','Animalia')]:add(name,{part:[value]*len(datasets[part]) for part in ['validation','test']},'Fixed control '+name)
    dump(out/'candidate-bank.json',dict(construction_sha256=sha(PAIR/'construction.lock.json'),seed=2026,candidates=bank,n_candidates=len(bank),models=[dict(name=n,features=k,parameters=m.get_params()) for n,k,m in specifications],hierarchical='Train-only Phylum/Class/Order forests, smoothed product with training prior^.25',selection='Minimize public-validation mean loss for each rule; fixed name order resolves ties; shared minimizes worst(A,B) validation loss among same-output-on-both original-only candidates.',test_labels_read=False))
    # Persist every output before reading private labels, including both fixed selections.
    for part,rs in datasets.items():
        if part=='train':continue
        for name,pred in predictions.items():write_csv(out/'predictions'/part/(name+'.csv'),['annotation_id','concept_name'],[[r['annotation_id'],v] for r,v in zip(rs,pred[part])])
    def score(yvals,pred,rule):
        costs=dAm if rule=='A' else dB
        return float(np.mean([costs[yidx,extended.index(v)] if v in e else 12 for yidx,v in zip(yvals,pred)]))
    val_scores={n:{rule:score(val_y,p['validation'],rule) for rule in ['A','B']} for n,p in predictions.items()}
    selected={rule:min(predictions,key=lambda n:(val_scores[n][rule],n)) for rule in ['A','B']};common=[n for n,p in predictions.items() if all(v in o for v in p['validation']+p['test'])];shared=min(common,key=lambda n:(max(val_scores[n].values()),n));dump(out/'selection-before-private-scoring.json',dict(validation_selected=selected,shared_choice=shared,validation_scores=val_scores,test_labels_read=False,prediction_sha256={part:{n:sha(out/'predictions'/part/(n+'.csv')) for n in predictions} for part in ['validation','test']},selection_time_seconds=time.monotonic()-start))
    # First private annotation read in this program. Existing exploratory exposure disclosed.
    test=rows(root/'private/test_answer.csv');assert [r['annotation_id'] for r in test]==[r['annotation_id'] for r in datasets['test']];yt=np.array([li[r['concept_name']] for r in test]);test_scores={n:{rule:score(yt,p['test'],rule) for rule in ['A','B']} for n,p in predictions.items()};details={n:{rule:evaluate(root/'private/test_answer.csv',out/'predictions/test'/(n+'.csv'),rule) for rule in ['A','B']} for n in set([*selected.values(),shared,'majority','all_unknown','root_Animalia'])}
    groups=sorted({r['group'] for r in test});gi={g:np.array([i for i,r in enumerate(test) if r['group']==g]) for g in groups};rng=np.random.default_rng(2026);draws=rng.integers(len(groups),size=(5000,len(groups)));gains={}
    for rule,other in [('A','B'),('B','A')]:
        own=selected[rule];opp=selected[other];costs=dAm if rule=='A' else dB
        dif=np.array([(costs[y,extended.index(v)] if v in e else 12)-(costs[y,extended.index(w)] if w in e else 12) for y,v,w in zip(yt,predictions[opp]['test'],predictions[own]['test'])]);totals=np.array([dif[gi[g]].sum() for g in groups]);sizes=np.array([len(gi[g]) for g in groups]);boots=totals[draws].sum(axis=1)/sizes[draws].sum(axis=1);gains[rule]=dict(own=own,other=opp,loss_reduction=float(dif.mean()),utility_gain=float(dif.mean()/12),group_bootstrap_95_percentile=list(np.quantile(boots,[.025,.975])),bootstrap_groups=len(groups),bootstrap_draws=5000)
    names=list(predictions);reversed_pairs=ties_broken=0;largest=0
    for i,n in enumerate(names):
        for m in names[i+1:]:
            da=test_scores[n]['A']-test_scores[m]['A'];db=test_scores[n]['B']-test_scores[m]['B']
            if da*db < -1e-12:reversed_pairs+=1;largest=max(largest,min(abs(da),abs(db)))
            if (abs(da)<1e-12)!=(abs(db)<1e-12):ties_broken+=1
    result=dict(exploratory=True,prior_annotation_inspection_disclosed=True,historical_leaderboard_replay=False,validation_selected=selected,shared_choice=shared,validation_scores=val_scores,test_scores=test_scores,selected_diagnostics=details,own_rule_gains=gains,ranking=dict(reversed_pairs=reversed_pairs,ties_broken=ties_broken,max_min_two_rule_reversal_margin=largest,total_pairs=len(names)*(len(names)-1)//2,includes_duplicate_prediction_vectors=True,unique_test_prediction_vectors=len({tuple(p['test']) for p in predictions.values()})),unseen_test_targets=dict(Counter(r['concept_name'] for r in test if r['concept_name'] not in {r['concept_name'] for r in datasets['train']})),retained_test_rows=len(test),models_fit=len(specifications)+3,feature_dimensions={k:X['train'][k].shape[1] for k in ['color','texture','combined']},timings=timings,wall_seconds=time.monotonic()-start,no_downloads=True,agent_launched=False,criterion3_accepted=False,human_reviewed=False)
    dump(out/'consequences.json',result);dump(root/'researcher-only/consequences.json',result);print(json.dumps(dict(candidates=len(bank),validation_selected=selected,shared_choice=shared,own_rule_gains=gains,ranking=result['ranking'],wall_seconds=result['wall_seconds'])))
if __name__=='__main__':main()
