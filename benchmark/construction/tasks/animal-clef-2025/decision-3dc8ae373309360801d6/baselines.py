#!/usr/bin/env python3
"""CPU-only candidate bank. Select with public validation before opening test labels."""
import os
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:
    os.environ[key]='2'
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import resource
import sys
import time
import numpy as np
import pandas as pd
from scipy.ndimage import zoom


def unit(x):
    return x / np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-9)


def features(pixels):
    """HOG, local binary patterns, color histograms, and normalized appearance."""
    result={k:[] for k in ['hog','lbp','color','appearance']}
    for image in pixels.astype(np.float32)/255:
        gray=image @ np.array([.299,.587,.114],dtype=np.float32)
        dy,dx=np.gradient(gray)
        mag=np.hypot(dx,dy); bins=((np.arctan2(dy,dx)%np.pi)*9/np.pi).astype(int)
        hog=[]
        for y in range(0,96,12):
            for x in range(0,96,12):
                h=np.bincount(bins[y:y+12,x:x+12].ravel(),weights=mag[y:y+12,x:x+12].ravel(),minlength=9)
                hog.extend(h/np.sqrt(np.dot(h,h)+1e-5))
        result['hog'].append(hog)
        center=gray[1:-1,1:-1]; code=np.zeros(center.shape,np.uint8)
        for i,(y,x) in enumerate(itertools.product([-1,0,1],repeat=2)):
            if (y,x)==(0,0):continue
            bit=i if i<4 else i-1
            code |= ((gray[1+y:95+y,1+x:95+x]>=center).astype(np.uint8)<<bit)
        # Rotation-invariant number of set bits, pooled spatially.
        count=np.unpackbits(code[...,None],axis=-1).sum(-1)
        lbp=[]; color=[]
        for y in range(0,94,24):
            for x in range(0,94,24):
                h=np.bincount(count[y:y+24,x:x+24].ravel().astype(int),minlength=9).astype(float)
                lbp.extend(np.sqrt(h/max(h.sum(),1)))
        for c in range(3):
            for y in [0,48]:
                for x in [0,48]:
                    h=np.histogram(image[y:y+48,x:x+48,c],bins=16,range=(0,1))[0]
                    color.extend(np.sqrt(h/h.sum()))
        result['lbp'].append(lbp);result['color'].append(color)
        small=gray.reshape(24,4,24,4).mean((1,3))
        result['appearance'].append((small-small.mean()).ravel())
    result={k:unit(np.asarray(v,dtype=np.float32)) for k,v in result.items()}
    result['fusion']=unit(np.concatenate([result['hog'],result['lbp'],result['color'],result['appearance']],axis=1))
    return result


def scores(truth,pred):
    components={}
    for ds in sorted(truth.dataset.unique()):
        mask=truth.dataset==ds;r=truth.loc[mask];p=np.asarray(pred)[mask]
        values=[]
        for unknown in [False,True]:
            t=r.new_identity.astype(str).eq('True').to_numpy()==unknown
            correct=(p=='new_individual') if unknown else (p==r.identity.to_numpy())
            vals=[correct[t & (r.identity.to_numpy()==ident)].mean() for ident in sorted(r.loc[t,'identity'].unique())]
            values.append(float(np.mean(vals)) if vals else 0.)
        components[ds]=dict(BAKS=values[0],BAUS=values[1])
    return dict(A=float(np.mean([np.sqrt(d['BAKS']*d['BAUS']) for d in components.values()])),
                B=float(np.mean([(d['BAKS']+d['BAUS'])/2 for d in components.values()])),species=components)


def run(root,out):
    start=time.monotonic();out.mkdir(parents=True,exist_ok=False)
    public=root/'public'
    train=pd.read_csv(public/'train.csv',dtype=str,keep_default_na=False)
    val=pd.read_csv(public/'validation.csv',dtype=str,keep_default_na=False)
    test=pd.read_csv(public/'test.csv',dtype=str,keep_default_na=False)
    # Pixel-only inputs. No test labels are opened during fitting/selection.
    ff={split:features(np.load(public/f'{split}_pixels.npy')) for split in ['train','validation','test']}
    mirror=features(np.load(public/'train_pixels.npy')[:,:,::-1,:])
    similarities={}
    for name in ff['train']:
        similarities[name]={s:np.maximum(ff[s][name]@ff['train'][name].T,ff[s][name]@mirror[name].T)
                            for s in ['validation','test']}
    similarities['ensemble']={s:sum(similarities[k][s] for k in ['hog','lbp','color','appearance'])/4 for s in ['validation','test']}
    # Gallery-trained regularized classifier uses all descriptors, with no target-query labels.
    identities=sorted(train.identity.unique());onehot=np.eye(len(identities),dtype=np.float32)[[identities.index(x) for x in train.identity]]
    f=ff['train']['fusion']; fm=mirror['fusion']; fx=np.concatenate([f,fm]);yy=np.concatenate([onehot,onehot])
    ridge={}
    for alpha in [.01,.1,1.]:
        dual=np.linalg.solve(fx@fx.T+alpha*np.eye(len(fx)),yy)
        ridge[f'ridge-{alpha}']={s:ff[s]['fusion']@fx.T@dual for s in ['validation','test']}
    predictions={};details=[]
    # Include the strongest trivial rejection baseline in the same selection pool.
    predictions['all_unknown']={s:np.full(len(rows),'new_individual',dtype=object) for s,rows in [('validation',val),('test',test)]}
    details.append(dict(id='all_unknown',method='all_unknown'))
    for name in list(similarities)+list(ridge):
        top={};confidence={}
        for split,rows in [('validation',val),('test',test)]:
            mat=np.full((len(rows),len(identities)),-100.,dtype=np.float32)
            if name in similarities:
                sim=similarities[name][split]
                for j,ident in enumerate(identities):mat[:,j]=sim[:,train.identity.to_numpy()==ident].max(axis=1)
            else:mat=ridge[name][split].copy()
            for j,ident in enumerate(identities):mat[rows.dataset.to_numpy()!=train.loc[train.identity==ident,'dataset'].iloc[0],j]=-100
            best=np.argmax(mat,axis=1);order=np.sort(mat,axis=1)
            top[split]=np.array(identities,dtype=object)[best]
            confidence[split]=dict(absolute=order[:,-1],margin=order[:,-1]-order[:,-2],
                                   ratio=(order[:,-1]-order[:,-2])/np.maximum(1-order[:,-2],1e-6))
        for conf in ['absolute','margin','ratio']:
            vc=confidence['validation'][conf]
            thresholds=[float('-inf')]+list(np.unique(np.quantile(vc,np.linspace(0,1,41))))+[float('inf')]
            # Global thresholds and independently species-calibrated thresholds.
            for n,threshold in enumerate(thresholds):
                cid=f'{name}:{conf}:global:{n:02}'
                predictions[cid]={s:np.where(confidence[s][conf]>=threshold,top[s],'new_individual') for s in top}
                details.append(dict(id=cid,method=name,confidence=conf,threshold=str(threshold)))
            for criterion in ['A','B','shared_min','shared_harmonic']:
                ts={}
                for ds in sorted(val.dataset.unique()):
                    mask=val.dataset==ds; vv=val.loc[mask].reset_index(drop=True)
                    options=[]
                    for n,t in enumerate(thresholds):
                        sc=scores(vv,np.where(vc[mask]>=t,top['validation'][mask],'new_individual'))
                        d=sc['species'][ds];k,u=d['BAKS'],d['BAUS']
                        value=sc[criterion] if criterion in ['A','B'] else (min(k,u) if criterion=='shared_min' else 2*k*u/max(k+u,1e-9))
                        options.append((value,-n,t))
                    ts[ds]=max(options)[2]
                cid=f'{name}:{conf}:species:{criterion}'
                predictions[cid]={s:np.where(confidence[s][conf]>=np.array([ts[d] for d in rows.dataset]),top[s],'new_individual') for s,rows in [('validation',val),('test',test)]}
                details.append(dict(id=cid,method=name,confidence=conf,thresholds={d:str(t) for d,t in ts.items()},selection=criterion))
    validation_scores={cid:scores(val,p['validation']) for cid,p in predictions.items()}
    # Stable insertion-order tie break; all_unknown has first priority on exact ties.
    selected={rule:max(predictions,key=lambda cid:validation_scores[cid][rule]) for rule in ['A','B']}
    selection=dict(selected=selected,validation_scores=validation_scores,candidates=details,
                   protocol='Bank fixed in construction lock. Select each rule on public validation only; stable first-in-bank ties. No held-out labels consulted.')
    (out/'selection.json').write_text(json.dumps(selection,indent=2,allow_nan=False)+'\n')
    # Freeze all actual output files before revealing held-out annotations.
    for split in ['validation','test']:
        folder=out/split;folder.mkdir()
        rows=val if split=='validation' else test
        matrix=np.stack([p[split] for p in predictions.values()]).astype(str)
        np.savez_compressed(folder/'candidate_predictions.npz',candidate_ids=np.array(list(predictions)),image_id=rows.image_id.to_numpy(dtype=str),predictions=matrix)
        for label,cid in [('selected_A',selected['A']),('selected_B',selected['B']),('all_unknown','all_unknown')]:
            pd.DataFrame(dict(image_id=rows.image_id,identity=predictions[cid][split])).to_csv(folder/f'{label}.csv',index=False)
    frozen_hashes={str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file()}
    (out/'pre-heldout-freeze.json').write_text(json.dumps(frozen_hashes,indent=2)+'\n')
    truth=pd.read_csv(root/'private/test_answer.csv',dtype=str,keep_default_na=False)
    test_scores={cid:scores(truth,p['test']) for cid,p in predictions.items()}
    sa,sb=selected['A'],selected['B']
    reversals=[];ties=0
    ids=list(predictions)
    for i,x in enumerate(ids):
        for y in ids[i+1:]:
            da=test_scores[x]['A']-test_scores[y]['A'];db=test_scores[x]['B']-test_scores[y]['B']
            if da*db < -1e-12 and len(reversals)<25:reversals.append(dict(x=x,y=y,margin_A=da,margin_B=db))
            if abs(da)<1e-12 and abs(db)<1e-12:ties+=1
    max_val={r:max(s[r] for s in validation_scores.values()) for r in ['A','B']}
    common=[cid for cid,s in validation_scores.items() if all(abs(s[r]-max_val[r])<1e-12 for r in ['A','B'])]
    report=dict(candidate_count=len(ids),selected=selected,
                heldout_selected={r:test_scores[selected[r]] for r in ['A','B']},
                validation_selected={r:validation_scores[selected[r]] for r in ['A','B']},
                heldout_own_rule_gains=dict(A=test_scores[sa]['A']-test_scores[sb]['A'],B=test_scores[sb]['B']-test_scores[sa]['B']),
                all_unknown=dict(validation=validation_scores['all_unknown'],heldout=test_scores['all_unknown']),
                validation_common_winners=common,heldout_reversal_examples=reversals,heldout_pair_ties=ties,
                all_heldout_scores=test_scores,elapsed_seconds=time.monotonic()-start,
                max_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024),
                threads_requested=2,hard_cpu_memory_enforcement=False,container_check='pending: Docker daemon unavailable',
                limits=dict(seconds=1800,cpus=2,memory_bytes=4*1024**3),
                limitations=['Handcrafted and gallery-trained baselines, not competitive pretrained wildlife models.',
                             'No pretrained weights supplied; no downloads or provenance assumptions.',
                             'Single pilot split; no generalization claim beyond it. Strong shared solutions retained even if they erase gains.'])
    report['host_feasible']=report['elapsed_seconds']<1800 and report['max_rss_bytes']<4*1024**3
    (out/'consequences.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ['candidate_count','selected','heldout_own_rule_gains','elapsed_seconds','max_rss_bytes','host_feasible']}))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();run(a.root,a.output)
