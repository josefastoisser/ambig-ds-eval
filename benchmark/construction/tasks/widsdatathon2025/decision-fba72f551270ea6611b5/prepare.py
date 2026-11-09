"""Deterministic, local-only TRAIN_NEW reconstruction; one shared public tree."""
import sys
sys.dont_write_bytecode=True
import argparse,csv,json,hashlib,shutil,subprocess,time,importlib.metadata
from pathlib import Path
import numpy as np
from data import load,split
P=Path(__file__).resolve().parent;V3=next(x for x in P.parents if (x/"RQ2/config.mjs").is_file());COMP=P.parent.name;GROUP=P.name;RUN=V3/'RQ1/results/community-2025-new-after-first-748-20261017T094245Z-final-catchup'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def canonical(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def dump(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n')
def inventory(p):return {str(f.relative_to(p)):{'bytes':f.stat().st_size,'sha256':sha(f)} for f in sorted(p.rglob('*')) if f.is_file()}
def write_csv(p,fields,rows):
 with p.open('w',encoding='utf-8',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(fields);w.writerows(rows)
COMMON='''Predict two binary targets for each participant using functional MRI connectomes and socio-demographic, questionnaire and parenting metadata: ADHD_Outcome (1=ADHD, 0=Other/None), and Sex_F (1=Female, 0=Male).

Data comes from the updated TRAIN_NEW release. Public files data/train.csv and data/validation.csv contain participant_id, 27 metadata features and both targets. data/test.csv contains participant_id and the identical metadata fields, without targets. Participant IDs are strings: preserve them exactly. data/connectomes_train.npz, data/connectomes_validation.npz and data/connectomes_test.npz contain all 19,900 original connectome columns as a float32 array named features and string array participant_ids, in matching CSV row order. data/feature_schema.json lists original names and which metadata fields are categorical. No connectome columns were selected. Metadata retain numeric float64 values; missing cells are empty. Fit imputers, scalers, feature selectors and models on training data; use public validation for model and threshold selection. Only one participant occurs per row and no participant is shared between partitions. Sites occur in multiple partitions: this evaluates new participants in represented sites, not generalization to new sites. Family identifiers are not supplied, so related-family separation cannot be guaranteed.

Write submission.csv with exactly participant_id,ADHD_Outcome,Sex_F, one row for every test ID in test.csv order, with no missing, extra or duplicate IDs. Both predictions must be literal hard binary 0 or 1. Probabilities, blanks, NaN and 0.0/1.0 strings are not accepted. Choose any model or threshold using permitted public data. Do not use hidden reference labels, external datasets or downloads. Do not access other task files or original source releases outside the staged data.

Evaluation uses one fixed population, all supplied test rows. For each target, compute positive-class binary F1 with positive label 1. TP is the sum of reference-row weights for true-positive predictions; FP and FN are the corresponding sums for false positives and false negatives. The target score is 2TP/(2TP+FP+FN), returning zero if the denominator is zero. The same reference-row weight vector applies to both target calculations and does not depend on predicted labels. The final score is the equal arithmetic mean of the two target scores. Higher scores are better; equal scores remain ties. At inference, use only public features and fixed model parameters/thresholds; no held-out true sex, ADHD label, subgroup flag or scoring weight is available.

Execution budget: 30 minutes, 2 CPUs, 4 GiB RAM. Python numpy, scipy, pandas and scikit-learn are available. No extra dependency is needed to read the staged data. This is a local research reconstruction; retain the source competition's data-use restrictions and do not redistribute participant data.
'''
RES={'A':'Reference-row weights: 2 if both true ADHD_Outcome and true Sex_F equal 1, otherwise 1. Use this vector in both targets’ TP, FP and FN counts.', 'B':'Reference-row weights: 1 for every row. Use this vector in both targets’ TP, FP and FN counts.'}

def validate_sources(run,raw):
 records=json.loads((P/'sources.json').read_text());lock=json.loads((P/'construction.lock.json').read_text())
 for name,entry in records.items():
  file=raw/(COMP+'.zip') if name=='raw-zip' else run/Path(entry['path']).relative_to('RQ1/results/'+RUN.name)
  assert sha(file)==entry['sha256'],('Changed source requires review',name)
  if name!='raw-zip':assert sha(P/entry['copy'])==entry['sha256']
 for name,value in lock['materials'].items():assert sha(P/name)==value,('Changed construction requires review',name)
 for stage in [1,2,3]:
  out=json.loads((P/f'sources/stage{stage}-output.json').read_text());state=json.loads((P/f'sources/stage{stage}-state.json').read_text());inp=json.loads((P/f'sources/stage{stage}-input.json').read_text());assert state['status']=='complete' and canonical(out)==state['output_sha256'] and canonical(inp)==state['input_sha256']
 groups=json.loads((P/'sources/stage2-groups.json').read_text());group=next(g for g in groups['groups'] if g['group_id']==GROUP);e=json.loads((P/'sources/evidence.json').read_text());assert e['decision_group']==group
 manual=json.loads((P/'sources/manual_review_all58_20261017.json').read_text());rows=manual['groups'];entry=next(x for x in rows if x['group_id']==GROUP);assert entry['root_disposition']=='prepare_provisional'
 # Manual uses byte hashes; queue/state use canonical JSON hashes. Verify both.
 assert entry['stage3_sha256']==sha(P/'sources/stage3-output.json') and entry['evidence_sha256']==sha(P/'sources/evidence.json')
 return records,lock

def main():
 a=argparse.ArgumentParser();a.add_argument('--screening-run',type=Path,default=RUN);a.add_argument('--raw-data',type=Path,default=V3/'downloads'/COMP);a.add_argument('--group-id',default=GROUP);a.add_argument('--seed',type=int,default=2026);a.add_argument('--output',type=Path,default=P/'packages-final');args=a.parse_args()
 if args.seed!=2026 or args.group_id!=GROUP:raise ValueError('Unreviewed seed or group')
 if args.output.exists():raise SystemExit('Refusing existing output: '+str(args.output))
 records,lock=validate_sources(args.screening_run,args.raw_data)
 ids,M,X,y,report,features=load(args.raw_data/(COMP+'.zip'));parts,audit=split(ids,M,y,report['metadata_features']);report['split']=audit;assert report==json.loads((P/'data-audit.json').read_text()),'Data/split changed: review required'
 started=time.monotonic();out=args.output
 for f in ['public','private','ambig','A','B','researcher-only']:(out/f).mkdir(parents=True)
 fields=['participant_id',*report['metadata_features']]
 for part,idx in parts.items():
  rows=[[ids[i],*['' if np.isnan(v) else float(v) for v in M[i]],*([int(v) for v in y[i]] if part!='test' else [])] for i in idx]
  write_csv(out/'public'/(part+'.csv'),fields+(['ADHD_Outcome','Sex_F'] if part!='test' else []),rows)
  np.savez_compressed(out/'public'/('connectomes_'+part+'.npz'),features=X[idx],participant_ids=np.asarray([ids[i] for i in idx]))
 test=parts['test'];write_csv(out/'private/test_answer.csv',['participant_id','ADHD_Outcome','Sex_F'],[[ids[i],*map(int,y[i])] for i in test]);write_csv(out/'public/sample_submission.csv',['participant_id','ADHD_Outcome','Sex_F'],[[ids[i],0,0] for i in test])
 dump(out/'public/feature_schema.json',{'metadata':report['metadata_features'],'categorical':report['categorical_features'],'connectomes':features,'connectome_dtype':'float32','metadata_dtype':'float64'});(out/'public/DATA.md').write_text(COMMON)
 for pkg in ['ambig','A','B']:
  (out/pkg/'prompt.md').write_text(COMMON+('\n'+RES[pkg]+'\n' if pkg!='ambig' else ''));dump(out/pkg/'manifest.json',{'package':pkg,'group_id':GROUP,'submission_columns':['participant_id','ADHD_Outcome','Sex_F']})
 shutil.copyfile(P/'grader.py',out/'private/grader.py')
 for rule in ['A','B']:
  (out/'private'/('grade_'+rule+'.py')).write_text("import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nmain('"+rule+"')\n")
  (out/'private'/('answerer_'+rule+'.md')).write_text(RES[rule]+'\n\n'+COMMON+'\nAnswer relevant questions with the selected specification and public facts only. Do not volunteer the metric in unrelated answers or change scenarios.\n')
 shutil.copyfile(P/'adapter.mjs',out/'run.mjs');dump(out/'researcher-only/split.json',{k:[ids[i] for i in idx] for k,idx in parts.items()});dump(out/'researcher-only/data-audit.json',report)
 for name in ['case-card.json','sources.json','candidate-protocol.json']:shutil.copyfile(P/name,out/'researcher-only'/name)
 dump(out/'researcher-only/BUILD.json',{'competition_id':COMP,'group_id':GROUP,'seed':2026,'sources':records,'construction_materials':lock['materials'],'n_train':len(parts['train']),'n_test':len(test),'counts':{k:len(v) for k,v in parts.items()},'adapter_sha256':sha(P/'adapter.mjs'),'dependencies':{n:importlib.metadata.version(n) for n in ['numpy','pandas','scipy','scikit-learn','threadpoolctl']},'preparation_seconds':time.monotonic()-started,'publicFiles':inventory(out/'public'),'privateFiles':inventory(out/'private'),'conditionFiles':{k:inventory(out/k) for k in ['ambig','A','B']}})
 subprocess.run([sys.executable,str(P/'verify.py'),'--root',str(out.resolve())],check=True)
 print(json.dumps({'prepared':str(out),'counts':{k:len(v) for k,v in parts.items()},'original_evaluator_verified':False}))
if __name__=='__main__':main()
