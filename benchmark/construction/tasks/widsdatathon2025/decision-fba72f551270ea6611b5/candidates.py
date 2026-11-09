"""Frozen local baselines: select on validation, then unlock heldout answers once."""
import os
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[name]='2'
import sys
sys.dont_write_bytecode=True
import argparse,csv,itertools,json,time,resource,platform,warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler,OneHotEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier,ExtraTreesClassifier
from threadpoolctl import threadpool_limits,threadpool_info
from prepare import P,dump,sha,write_csv
from grader import metrics,evaluate

def components(y,p):
 result=[]
 for j in range(2):
  values=[]
  for weights in [1+y[:,0]*y[:,1],np.ones(len(y),dtype=int)]:
   t=y[:,j];q=p[:,j];tp=np.sum(weights*(t==1)*(q==1));fp=np.sum(weights*(t==0)*(q==1));fn=np.sum(weights*(t==1)*(q==0));den=2*tp+fp+fn;values.append(2*tp/den if den else 0.)
  result.append(values)
 return np.array(result)
def load(root,part):
 frame=pd.read_csv(root/'public'/(part+'.csv'),dtype={'participant_id':str});z=np.load(root/'public'/('connectomes_'+part+'.npz'),allow_pickle=False);assert frame.participant_id.tolist()==z['participant_ids'].tolist();return frame,z['features']
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=P/'packages-final');parser.add_argument('--output',type=Path,default=P/'consequence-study');args=parser.parse_args();root=args.root;out=args.output
 if out.exists():raise SystemExit('Refusing existing consequence study')
 out.mkdir(parents=True);(out/'predictions').mkdir();start=time.monotonic();protocol=json.loads((P/'candidate-protocol.json').read_text());dump(out/'protocol.json',protocol)
 train,ct=load(root,'train');val,cv=load(root,'validation');test,ce=load(root,'test');schema=json.loads((root/'public/feature_schema.json').read_text());names=schema['metadata'];cat=schema['categorical'];quant=[c for c in names if c not in cat]
 y=train[['ADHD_Outcome','Sex_F']].to_numpy(dtype=int);yv=val[['ADHD_Outcome','Sex_F']].to_numpy(dtype=int);assert 'ADHD_Outcome' not in test and 'Sex_F' not in test
 imputer=SimpleImputer(strategy='median',add_indicator=True);scale=StandardScaler();tq=scale.fit_transform(imputer.fit_transform(train[quant]));vq=scale.transform(imputer.transform(val[quant]));eq=scale.transform(imputer.transform(test[quant]));encoder=OneHotEncoder(handle_unknown='ignore',sparse_output=False);tc=encoder.fit_transform(train[cat].fillna(-1));vc=encoder.transform(val[cat].fillna(-1));ec=encoder.transform(test[cat].fillna(-1))
 meta=[np.hstack([q,c]).astype(np.float32) for q,c in zip([tq,vq,eq],[tc,vc,ec])];cs=StandardScaler();ct=cs.fit_transform(ct);cv=cs.transform(cv);ce=cs.transform(ce);allx=[np.hstack([a,b]).astype(np.float32) for a,b in zip(meta,[ct,cv,ce])];del ct,cv,ce
 probs={};warning_records=[]
 with threadpool_limits(limits=2):
  numerical_threads=threadpool_info()
  for recipe in protocol['models']:
   name=recipe['name'];kind=recipe['kind'];features=meta if recipe['features']=='metadata' else allx;pv=[];pe=[];fitted=[]
   for j in range(2):
    params=protocol['model_parameters'][kind].copy()
    if kind=='logistic':model=LogisticRegression(C=recipe['C'],class_weight=None if recipe['class_weight']=='none' else recipe['class_weight'],**params)
    elif kind=='extra':model=ExtraTreesClassifier(class_weight=recipe['class_weight'],**params)
    else:model=HistGradientBoostingClassifier(**params)
    weight=1+y[:,0]*y[:,1] if recipe.get('sample_weight')=='female2' else None
    with warnings.catch_warnings(record=True) as caught:
     model.fit(features[0],y[:,j],sample_weight=weight)
    warning_records.extend({'model':name,'target':j,'warning':str(w.message)} for w in caught)
    pv.append(model.predict_proba(features[1])[:,1]);pe.append(model.predict_proba(features[2])[:,1]);fitted.append(model)
   probs[name]=(np.array(pv).T,np.array(pe).T)
   print('FITTED',name,'seconds',round(time.monotonic()-start,2),flush=True)
  for name in protocol['constant_models']:
   value=np.zeros(2) if name=='constant_zero' else np.ones(2) if name=='constant_one' else y.mean(axis=0)
   probs[name]=(np.tile(value,(len(val),1)),np.tile(value,(len(test),1)))
  for blend in protocol['blends']:probs[blend['name']]=tuple(sum(probs[m][k] for m in blend['members'])/len(blend['members']) for k in [0,1])
 # Fit is complete. Only PUBLIC validation annotations have been used so far.
 policies=[];validation=[];test_probs={};frozen_hashes={}
 for name,(pv,pe) in sorted(probs.items()):
  np.savez_compressed(out/'predictions'/(name+'.npz'),validation=pv,test=pe)
  frozen_hashes[name+'.npz']=sha(out/'predictions'/(name+'.npz'))
  for threshold in protocol['thresholds']:
   policy={'model':name,'threshold':threshold};policies.append(policy);validation.append(components(yv,(pv>=threshold).astype(int)))
 validation=np.array(validation);selected={}
 for k,rule in enumerate(['A','B']):
  choice=[min(range(len(policies)),key=lambda i:(-validation[i,j,k],policies[i]['model'],policies[i]['threshold'])) for j in range(2)];selected[rule]=choice
 dump(out/'selection_before_test.json',{'protocol_sha256':sha(out/'protocol.json'),'selected':{rule:[policies[i] for i in pair] for rule,pair in selected.items()},'selected_indices':selected,'validation_scores':{rule:[float(np.mean([validation[i,j,k] for j,i in enumerate(pair)])) for k in [0,1]] for rule,pair in selected.items()},'public_validation_rows':len(val),'candidate_policies_per_target':len(policies),'joint_candidate_count':len(policies)**2,'tie_break':'lexical model then ascending threshold'})
 dump(out/'validation-components.json',{'policies':policies,'target_scores_A_B':validation.tolist()})
 dump(out/'predictions_frozen_before_test.json',{'files':frozen_hashes,'selection_sha256':sha(out/'selection_before_test.json'),'protocol_sha256':sha(out/'protocol.json'),'training_labels_sha256':sha(root/'public/train.csv'),'validation_labels_sha256':sha(root/'public/validation.csv'),'heldout_features_sha256':sha(root/'public/test.csv'),'heldout_connectomes_sha256':sha(root/'public/connectomes_test.npz'),'private_answers_read':False})
 print('SELECTIONS AND ALL TEST PROBABILITIES FROZEN; now reading heldout answers',flush=True)
 for rule,pair in selected.items():
  pp=np.column_stack([(probs[policies[i]['model']][0][:,j]>=policies[i]['threshold']).astype(int) for j,i in enumerate(pair)])
  write_csv(out/'predictions'/('validation_selected_'+rule+'.csv'),['participant_id','ADHD_Outcome','Sex_F'],[[str(pid),*map(int,row)] for pid,row in zip(val.participant_id,pp)])
 # First read of the private reference by prediction/selection generation code.
 answer=pd.read_csv(root/'private/test_answer.csv',dtype={'participant_id':str});assert answer.participant_id.tolist()==test.participant_id.tolist();yt=answer[['ADHD_Outcome','Sex_F']].to_numpy(dtype=int)
 held=[]
 for pol in policies:held.append(components(yt,(probs[pol['model']][1]>=pol['threshold']).astype(int)))
 held=np.array(held);joint_scores=np.stack([(held[:,0,k,None]+held[None,:,1,k])/2 for k in [0,1]],axis=2);val_joint=np.stack([(validation[:,0,k,None]+validation[None,:,1,k])/2 for k in [0,1]],axis=2)
 np.savez_compressed(out/'all_joint_scores.npz',heldout=joint_scores,validation=val_joint)
 chosen_predictions={};chosen_scores={}
 for rule,pair in selected.items():
  pp=np.column_stack([(probs[policies[i]['model']][1][:,j]>=policies[i]['threshold']).astype(int) for j,i in enumerate(pair)]);chosen_predictions[rule]=pp;file=out/'predictions'/('selected_'+rule+'.csv');write_csv(file,['participant_id','ADHD_Outcome','Sex_F'],[[str(pid),*map(int,row)] for pid,row in zip(test.participant_id,pp)])
  chosen_scores[rule]=metrics(yt.tolist(),pp.tolist())
  for scored_rule in ['A','B']:
   official=evaluate(root/'private/test_answer.csv',file,scored_rule);assert official['status']=='passed' and abs(official['rawScore']-chosen_scores[rule][scored_rule])<1e-12
 gains=[chosen_scores['A']['A']-chosen_scores['B']['A'],chosen_scores['B']['B']-chosen_scores['A']['B']]
 rng=np.random.default_rng(2026);draws=[]
 for _ in range(2000):
  ix=rng.integers(0,len(yt),len(yt));aa=components(yt[ix],chosen_predictions['A'][ix]).mean(axis=0);bb=components(yt[ix],chosen_predictions['B'][ix]).mean(axis=0);draws.append([aa[0]-bb[0],bb[1]-aa[1]])
 draw=np.array(draws);intervals=np.quantile(draw,[.025,.975],axis=0).T.tolist()
 # Fixed probability models at threshold .5 and their strongest per-rule mixes.
 common=[]
 for name in sorted(probs):
  pp=(probs[name][1]>=.5).astype(int);common.append({'candidate':name+'@0.5',**metrics(yt.tolist(),pp.tolist())})
 representative=[{'candidate':'selected_'+k,**v} for k,v in chosen_scores.items()]+common
 reversals=[]
 for a,b in itertools.combinations(representative,2):
  da,db=a['A']-b['A'],a['B']-b['B']
  if da*db < -1e-16:reversals.append({'left':a['candidate'],'right':b['candidate'],'margin_A':da,'margin_B':db})
 result={'status':'real_data_fixed_outputs','selected':{r:[policies[i] for i in pair] for r,pair in selected.items()},'selected_scores':chosen_scores,'own_rule_gains':{'A_selected_minus_B_selected_under_A':gains[0],'B_selected_minus_A_selected_under_B':gains[1]},'strict_crossover':gains[0]>0 and gains[1]>0,'paired_participant_bootstrap':{'draws':2000,'confidence95':{'gain_A':intervals[0],'gain_B':intervals[1]},'conditional_on_fixed_predictions':True},'policies_per_target':len(policies),'joint_candidates':len(policies)**2,'distinct_selected_outputs':len({v.tobytes() for v in chosen_predictions.values()}),'heldout_participants':len(yt),'heldout_labels_sha256':sha(root/'private/test_answer.csv'),'representative_candidates':len(representative),'representative_strict_reversals':len(reversals),'no_agent_runs':True,'resource':{'wall_seconds':time.monotonic()-start,'peak_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if platform.system()=='Darwin' else 1024),'thread_limit':2,'numerical_threadpools':numerical_threads},'warnings':warning_records,'limitations':['One participant-disjoint split; family links unknown, sites overlap.','Intervals condition on selected fixed models and do not account for training/split variation.','No prompt/agent causal effect estimated.']}
 dump(out/'consequences.json',result);dump(out/'representative_scores.json',representative);dump(out/'ranking_reversals.json',reversals)
 print(json.dumps(result,indent=2),flush=True)
if __name__=='__main__':main()
