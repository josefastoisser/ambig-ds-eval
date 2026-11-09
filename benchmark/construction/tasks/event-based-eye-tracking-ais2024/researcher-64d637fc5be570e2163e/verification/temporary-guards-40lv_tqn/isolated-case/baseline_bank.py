#!/usr/bin/env python3
"""Modest fixed shared baseline bank; no hidden-label tuning or claimed strong-model admission."""
import os
for n in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:os.environ[n]='1'
import sys
sys.dont_write_bytecode=True
import argparse,csv,hashlib,json,math,platform,resource,time
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def rows(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def load(public,split):
 rr=rows(public/(split+'.csv'));features=[];recordids=[]
 for rid in dict.fromkeys(r['recording_id'] for r in rr):
  a=np.load(public/'counts'/f'{rid}.npz',allow_pickle=False)['counts'].astype(np.float64)
  a=np.log1p(a.reshape(len(a),2,6,10,8,10).sum((3,5))).reshape(len(a),-1)
  # Causal shared context, reset at recording boundaries; no label/event lookahead smoothing.
  features.append(np.concatenate([a,np.vstack([a[:1],a[:-1]]),np.vstack([a[:1],a[:1],a[:-2]])],axis=1));recordids.extend([rid]*len(a))
 return rr,np.concatenate(features),np.array(recordids)
def smooth(p,rec,alpha):
 out=p.copy()
 for k in range(1,len(p)):
  if rec[k]==rec[k-1]:out[k]=alpha*p[k]+(1-alpha)*out[k-1]
 return out
def score(y,p):
 d=np.sqrt(np.sum((y-p)**2,axis=1));return {'A':float(np.mean(d<10)),'B':float(np.mean(d))}
def writepred(p,rr,xy):
 with p.open('w',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(['row_id','x','y']);w.writerows((r['row_id'],float(v[0]),float(v[1])) for r,v in zip(rr,xy))
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=HERE/'packages-final');ap.add_argument('--output',type=Path,required=True);a=ap.parse_args();out=a.output.resolve()
 if not out.is_relative_to(HERE.resolve()):ap.error('Diagnostics stay in this case directory')
 if out.exists():raise ValueError('Refusing to overwrite diagnostics')
 out.mkdir(parents=True);start=time.perf_counter();public=a.root/'public'
 bank=[{'id':f'ridge{ridge}-ema{alpha}','ridge':ridge,'ema_alpha':alpha} for ridge in [0.1,10.0,1000.0] for alpha in [1.0,0.5,0.2]]
 save(out/'bank-frozen-before-evaluation.json',{'bank':bank,'source_code_sha256':sha(Path(__file__)),'source':'Shared ridge on log1p polarity counts pooled 6x8, with two causal previous frames; deterministic fitting-only standardization. Causal EMA resets at every recording.','strong_tracker_included':False,'strong_tracker_blocker':'No verified local pretrained CNN-GRU/ConvLSTM/Mamba or equivalent strong output bank for this frozen subject holdout. Published results/checkpoints trained on overlapping labeled subjects cannot be assumed leakage-free.','meaningful_thresholds_proposed':{'p10_fraction_gain':0.01,'mean_error_reduction_pixels':0.25},'selection':'Public validation only, tie by ascending bank ID. Choice frozen on disk before reading hidden answers.'})
 train,xtr,_=load(public,'train');val,xv,rv=load(public,'validation');test,xt,rt=load(public,'test')
 y=np.array([[float(r['x']),float(r['y'])] for r in train]);yv=np.array([[float(r['x']),float(r['y'])] for r in val]);mu=xtr.mean(0);sd=xtr.std(0);sd[sd<1e-10]=1;xtr=(xtr-mu)/sd;xv=(xv-mu)/sd;xt=(xt-mu)/sd
 ym=y.mean(0);gram=xtr.T@xtr;rhs=xtr.T@(y-ym);candidates={};validation=[]
 for ridge in [0.1,10.0,1000.0]:
  coef=np.linalg.solve(gram+ridge*np.eye(gram.shape[0]),rhs);pv=xv@coef+ym;pt=xt@coef+ym
  for alpha in [1.0,0.5,0.2]:
   cid=f'ridge{ridge}-ema{alpha}';vp=smooth(pv,rv,alpha);tp=smooth(pt,rt,alpha);candidates[cid]=(vp,tp)
   writepred(out/(cid+'-validation.csv'),val,vp);writepred(out/(cid+'-test.csv'),test,tp)
   validation.append({'id':cid,**score(yv,vp)})
 choiceA=min(validation,key=lambda r:(-r['A'],r['id']))['id'];choiceB=min(validation,key=lambda r:(r['B'],r['id']))['id']
 save(out/'validation-selection.json',{'validation_scores':validation,'choice_A':choiceA,'choice_B':choiceB,'bank_file_sha256':sha(out/'bank-frozen-before-evaluation.json'),'prediction_files':{p.name:sha(p) for p in sorted(out.glob('*.csv'))},'hidden_labels_read_for_selection':False})
 # Only now load private truth, after freezing the choices and prediction bytes.
 answer=rows(a.root/'private/test_answer.csv');assert [r['row_id'] for r in answer]==[r['row_id'] for r in test]
 yt=np.array([[float(r['x']),float(r['y'])] for r in answer]);scores=[{'id':cid,**score(yt,p[1])} for cid,p in sorted(candidates.items())]
 pa=candidates[choiceA][1];pb=candidates[choiceB][1];sa=score(yt,pa);sb=score(yt,pb)
 gains={'A_selection_gain_in_p10':sa['A']-sb['A'],'B_selection_reduction_in_mean_pixels':sa['B']-sb['B']}
 subject=np.array([r['recording_id'].split('_')[0] for r in test]);unique=sorted(set(subject));rng=np.random.default_rng(2026);boot=[]
 for _ in range(2000):
  draws=rng.choice(unique,size=len(unique),replace=True);ix=np.concatenate([np.flatnonzero(subject==s) for s in draws]);ma=score(yt[ix],pa[ix]);mb=score(yt[ix],pb[ix]);boot.append([ma['A']-mb['A'],ma['B']-mb['B']])
 ci=np.quantile(boot,[0.025,0.975],axis=0)
 result={'status':'diagnostic_only_consequences_pending','consequence_validated':False,'criteria3_admission':False,'selection_file_sha256':sha(out/'validation-selection.json'),'choice_A':choiceA,'choice_B':choiceB,'common_winner':choiceA==choiceB,'heldout_scores_all_fixed_candidates':scores,'heldout_gains':gains,'subject_cluster_bootstrap_95_percentile_ci':{'A':ci[:,0].tolist(),'B':ci[:,1].tolist()},'bootstrap':{'seed':2026,'replicates':2000,'clusters':unique,'unit':'whole subject prefix; all its sessions/frames retained','limitation':'Only three held-out subject groups; small-bank exploratory diagnostics cannot establish robust consequences.'},'strong_shared_tracker_missing':True,'seconds':time.perf_counter()-start,'peak_rss_platform_units':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'platform':platform.system(),'versions':{'python':platform.python_version(),'numpy':np.__version__},'agent_model_calls':0,'interpretation':'Do not infer preference change from scores in different metric units. No outputs were modified using held-out labels. This modest bank is a feasibility check, not a strong-tracker adaptation study.'}
 save(out/'results.json',result);print(json.dumps(result))
if __name__=='__main__':main()
