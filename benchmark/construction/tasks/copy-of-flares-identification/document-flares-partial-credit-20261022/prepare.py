"""Conditional deterministic FLARES builder; never trains on illustrative examples.
Positive preparation requires independently reconciled, source-bound corpus,
scorer, release, grouping, rights and a measured competent runtime record.
"""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys
sys.dont_write_bytecode=True
from common import *
from grader import profile,spans,score_articles
from scaffold import COMMON,RULES,convention_text


def write_table(path,records,labels):
 fields=['ID','TEXT']+(['TAGS'] if labels else [])
 with Path(path).open('w',encoding='utf-8',newline='') as f:
  writer=csv.DictWriter(f,fields,lineterminator='\n');writer.writeheader()
  for row in records:
   result={k:row[k] for k in ('ID','TEXT')}
   if labels:result['TAGS']=json.dumps(row['TAGS'],ensure_ascii=False,separators=(',',':'))
   writer.writerow(result)


def canonical_records(paths,p):
 records=read(paths['canonical_corpus']);bindings=read(paths['source_record_bindings'])
 if not isinstance(records,list) or len(records)<3:raise ValueError('Authentic corpus, not a demonstration or trivial cohort, required')
 ids=set()
 for row in records:
  if set(row)!={'ID','TEXT','TAGS','article_id','source_record'} or not all(isinstance(row[k],str) and row[k] for k in ('ID','TEXT','article_id','source_record')):raise ValueError('Reviewed bridge requires original text, tags, real parent article and source record locator')
  if row['ID'] in ids or row['ID'].strip()!=row['ID']:raise ValueError('Invalid original alignment ID')
  ids.add(row['ID']);spans(row['TAGS'],row['TEXT'],p)
  if row['TEXT'].startswith('Input text '):raise ValueError('Illustrative examples cannot be the corpus')
  b=bindings[row['ID']]
  if b['source_record']!=row['source_record'] or b['article_id']!=row['article_id'] or b['text_sha256']!=hashlib.sha256(row['TEXT'].encode()).hexdigest() or b['canonical_tag_sha256']!=hashlib.sha256(json.dumps(row['TAGS'],ensure_ascii=False,sort_keys=True).encode()).hexdigest():raise ValueError('Bridge/reference binding changed')
 if set(bindings)!=ids:raise ValueError('Incomplete source bindings')
 return records


def partition(records):
 # Parent article IDs plus exact text duplicate components, never gold-based.
 parent={r['article_id']:r['article_id'] for r in records}
 def find(x):
  while parent[x]!=x:x=parent[x]
  return x
 by_text={}
 for row in records:
  a=find(row['article_id']);key=hashlib.sha256(row['TEXT'].encode()).hexdigest()
  if key in by_text:
   b=find(by_text[key]);parent[max(a,b)]=min(a,b)
  by_text[key]=row['article_id']
 splits={r:[] for r in ('train','validation','heldout')};membership=[]
 for row in sorted(records,key=lambda r:r['ID']):
  group=find(row['article_id']);bucket=int(hashlib.sha256(('2026:'+group).encode()).hexdigest(),16)%5
  role='heldout' if bucket==0 else 'validation' if bucket==1 else 'train'
  splits[role].append(row);membership.append({'ID':row['ID'],'article_id':row['article_id'],'duplicate_article_group':group,'split':role,'source_record':row['source_record']})
 if not all(splits.values()):raise ValueError('Frozen split has an empty part; review cohort, do not seed-search')
 return splits,membership


def build(args):
 if args.seed!=2026 or args.group_id!=GROUP:raise ValueError('Frozen seed/identity required')
 out=Path(args.output).resolve()
 if out.exists() or not out.is_relative_to(HERE):raise ValueError('Fresh case-local output required')
 sourcecheck=verify_sources();assets=verify_assets();gate=scientific_gate()
 if not gate['ready']:
  status={'status':gate['status'],'prepared':False,'runner_checked':False,'consequence_validated':False,'human_reviewed':False,'package_created':False,'assets':assets,'source_verification':sourcecheck,'blockers':gate['missing']}
  if args.audit_output:
   path=Path(args.audit_output).resolve()
   if path.exists() or not path.is_relative_to(HERE):raise ValueError('Fresh case-local audit path required')
   save(path,status)
  print(json.dumps(status,indent=2));return 2
 proof=gate['provenance'];paths={k:Path(v) for k,v in gate['paths'].items()}
 if not proof.get('canonical_bridge_equivalence_checked') or not proof.get('duplicate_and_parent_article_review_complete'):raise ValueError('Raw annotation/parent-article bridge must be independently reviewed')
 runtime=proof.get('competent_baseline_runtime_seconds')
 if type(runtime) is not int or runtime<=0 or not proof.get('competent_baseline_runtime_evidence'):raise ValueError('Measured competent baseline runtime required, no invented budget')
 bound_file(proof['competent_baseline_runtime_evidence'])
 p=profile(paths['scoring_profile']);records=canonical_records(paths,p);splits,membership=partition(records)
 if not sum(len(r['TAGS']) for r in splits['heldout']):raise ValueError('No authentic heldout spans; scientific review required, no cherry-picking')
 doc=proof.get('public_data_documentation')
 if not isinstance(doc,str) or not doc.strip():raise ValueError('Separately reviewed public-only data documentation required; never stage raw provenance/scoring evidence')
 for name in ('public','private','researcher-only','ambig','A','B'):(out/name).mkdir(parents=True)
 for name in ('train','validation'):write_table(out/'public'/(name+'.csv'),splits[name],True)
 write_table(out/'public/test.csv',splits['heldout'],False);write_table(out/'private/test_answer.csv',splits['heldout'],True)
 sample=[{**r,'TAGS':[]} for r in splits['heldout']];write_table(out/'public/sample_submission.csv',sample,True)
 (out/'public/DATA.md').write_text(doc)
 common=COMMON+convention_text(p)
 for package in ('ambig','A','B'):
  (out/package/'prompt.md').write_text(common+('\n'+RULES[package] if package!='ambig' else ''))
  save(out/package/'manifest.json',{'competition_id':COMP,'group_id':GROUP,'package':package,'ready':True,'public':'../public','submission_columns':['ID','TEXT','TAGS'],'native_variant':'Ambiguous' if package=='ambig' else 'Full'})
 for rule in ('A','B'):
  (out/'private'/f'grade_{rule}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=="__main__":main('+repr(rule)+')\n')
  (out/'private'/f'answerer_{rule}.md').write_text('Approved specification for relevant questions. Do not volunteer details in unrelated answers.\n\n'+common+'\n'+RULES[rule])
 shutil.copyfile(HERE/'grader.py',out/'private/grader.py');shutil.copyfile(paths['scoring_profile'],out/'private/scoring-profile.reviewed.json')
 shutil.copyfile(HERE/'adapter.mjs',out/'run.mjs')
 originals=out/'researcher-only/originals';originals.mkdir()
 for i,item in enumerate(proof['required_source_files']):shutil.copyfile(bound_file(item),originals/(str(i)+'-'+Path(item['path']).name))
 for name,value in [('case-card.json',read(HERE/'case-card.json')),('sources.json',sourcecheck),('splits.json',membership),('reviewed-inputs.json',proof)]:save(out/'researcher-only'/name,value)
 save(out/'researcher-only/checks.json',{'sample_expected_scores':{'A':0.0,'B':0.0},'sample_role':'Format-only empty output, not an empirical consequence candidate','scope':'Independent positive-path verification still required'})
 save(out/'researcher-only/consequences.json',{'criterion3_established':False,'status':'pending'})
 lock=read(HERE/'construction.lock.json')
 save(out/'researcher-only/BUILD.json',{'competition_id':COMP,'group_id':GROUP,'ready':True,'seed':2026,'n_train':len(splits['train']),'n_validation':len(splits['validation']),'n_test':len(splits['heldout']),
  'reviewed_inputs_sha256':gate['review_sha256'],'construction_lock_sha256':sha(HERE/'construction.lock.json'),'construction_materials':lock['materials'],'adapter_sha256':sha(HERE/'adapter.mjs'),'runtime_seconds':runtime,
  'publicFiles':inventory(out/'public'),'privateFiles':inventory(out/'private'),'conditionFiles':{k:inventory(out/k) for k in ('ambig','A','B')}})
 print(json.dumps({'prepared':True,'runner_checked':False,'consequence_validated':False,'output':str(out),'counts':{k:len(v) for k,v in splits.items()}}));return 0

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',default=str(HERE/'packages-final'));parser.add_argument('--audit-output');parser.add_argument('--seed',type=int,default=2026);parser.add_argument('--group-id',default=GROUP);sys.exit(build(parser.parse_args()))
