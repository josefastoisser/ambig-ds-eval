"""Positive-path private pilot verification; no fitting, models or live runner."""
import ast
from collections import Counter,defaultdict
import csv
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
sys.dont_write_bytecode=True
from common import *
from audit import canonical_features
from grader import grade, table, evaluate
from consequences import empirical_decoders
from scaffold import COMMON,RULES


def run():
 sourcecheck=verified_sources();tables=data();gate=provenance_gate()
 assert gate['ready'] and gate['status']=='PRIVATE_OPERATIONAL_POLICY_FROZEN'
 base=HERE/'verification';base.mkdir(exist_ok=True)
 out=Path(tempfile.mkdtemp(prefix='offline-',dir=base))
 checks=[]
 def record(name,**detail):checks.append({'check':name,'passed':True,**detail})
 for path in HERE.glob('*.py'):ast.parse(path.read_text(),filename=str(path))
 record('Python syntax',files=len(list(HERE.glob('*.py'))))
 record('All saved/original evidence hashes, exact cited quotes, source IDs and raw canonical hashes',**sourcecheck)
 record('Three authenticated CSV byte hashes and successful receipt',raw_bytes=141431,train_rows=len(tables['train.csv']),test_rows=len(tables['test.csv']))
 members=[]
 with (HERE/'audit/proposed-split-membership.csv').open(newline='') as f:members=list(csv.DictReader(f))
 assignments=defaultdict(set)
 assert len(members)==len(tables['train.csv'])==1642
 for i,(row,m) in enumerate(zip(tables['train.csv'],members)):
  identity=hashlib.sha256(json.dumps(canonical_features(row),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
  bucket=int(hashlib.sha256(('2026:'+identity).encode()).hexdigest(),16)%5
  role='heldout' if bucket==0 else 'validation' if bucket==1 else 'train'
  assert m=={'Id':f'source_train_row_{i:06d}','source_row':str(i),'feature_group_sha256':identity,'proposed_split':role}
  modified={**row,'price':'999999999'}
  assert canonical_features(row)==canonical_features(modified)
  assignments[identity].add(role)
 assert all(len(s)==1 for s in assignments.values())
 counts=dict(Counter(m['proposed_split'] for m in members));assert counts=={'train':973,'validation':349,'heldout':320}
 assert len([k for k in assignments if sum(m['feature_group_sha256']==k for m in members)>1])==31
 record('Every provisional group/row reproducible and target independent; no group crosses prospective split',counts=counts,canonical_split_ready=True,verified_vehicle_independence=False)
 # Mathematical fixtures are NOT experimental artifacts or consequence witnesses.
 fixture=out/'mathematical-fixtures';fixture.mkdir()
 def put(name,content):p=fixture/name;p.write_text(content);return p
 reference=put('reference.csv','Id,price\na,10\nb,25\nc,70\n');ids=put('ids.csv','Id,feature\na,x\nb,y\nc,z\n')
 rng=random.Random(2026);arithmetic=0
 for i in range(40):
  pred=[Fraction(rng.randint(-10000,10000),100) for _ in range(3)]
  path=put(f'valid-{i}.csv','Id,price\n'+'\n'.join(f'{k},{float(p):.2f}' for k,p in reversed(list(zip('abc',pred))))+'\n')
  errors=[p-t for p,t in zip(pred,map(Fraction,[10,25,70]))]
  expected={'A':sum(map(abs,errors))/3,'B':sum(e*e for e in errors)/3}
  for rule in ('A','B'):
   result=grade(path,reference,rule,ids)
   assert result['valid'] and result['direction']=='minimize' and math.isclose(result['rawScore'],float(expected[rule]),rel_tol=1e-14,abs_tol=1e-12)
   arithmetic+=1
 for rule in ('A','B'):assert grade(reference,reference,rule,ids)['rawScore']==0
 bom=put('bom.csv','\ufeffId,price\nc,7e1\na,1e1\nb,25.0\n')
 assert all(grade(bom,reference,r,ids)['rawScore']==0 for r in ('A','B'))
 numeric=put('no-clipping.csv','Id,price\na,-1.5\nb,90000.25\nc,0\n')
 assert all(grade(numeric,reference,r,ids)['valid'] for r in ('A','B'))
 unscaled=put('unscaled.csv','Id,price\na,12\nb,28\nc,74\n')
 assert grade(unscaled,reference,'A',ids)['rawScore']==3
 assert grade(unscaled,reference,'B',ids)['rawScore']==29/3
 invalid={'wrong-header':'Id,Price\na,10\nb,25\nc,70\n','extra-column':'Id,price,x\na,10,1\nb,25,1\nc,70,1\n',
  'duplicate-header':'Id,price,price\na,10,10\n','duplicate-id':'Id,price\na,10\na,25\nc,70\n','missing-id':'Id,price\na,10\nb,25\n',
  'extra-id':'Id,price\na,10\nb,25\nc,70\nd,90\n','padded-id':'Id,price\n a,10\nb,25\nc,70\n','padded-price':'Id,price\na, 10\nb,25\nc,70\n',
  'empty-price':'Id,price\na,\nb,25\nc,70\n','nan':'Id,price\na,NaN\nb,25\nc,70\n','infinity':'Id,price\na,Inf\nb,25\nc,70\n',
  'float-overflow':'Id,price\na,1e400\nb,25\nc,70\n','squared-loss-overflow':'Id,price\na,1e200\nb,25\nc,70\n',
  'empty-cohort':'Id,price\n','malformed-width':'Id,price\na,10,x\nb,25\nc,70\n'}
 for name,content in invalid.items():
  path=put(name+'.csv',content)
  for rule in ('A','B'):
   result=grade(path,reference,rule,ids);assert not result['valid'] and result['rawScore'] is None,(name,rule,result)
 for rule in ('A','B'):
  valid=grade(bom,reference,rule,ids,True);assert valid['valid'] and valid['rawScore'] is None
  missing_ref_valid=grade(bom,fixture/'absent-private-reference.csv',rule,ids,True)
  assert missing_ref_valid['valid'] and missing_ref_valid['status']=='passed' and missing_ref_valid['diagnostics']['privateReferencesRead'] is False
  unavailable=grade(bom,fixture/'absent.csv',rule,ids);assert unavailable['status']=='blocked' and unavailable['rawScore'] is None
 record('Independent Fraction arithmetic; zero/perfect, raw-scale, MSE not RMSE, reordered/BOM/scientific notation',randomized_rule_scores=arithmetic,invalid_cases_per_rule=len(invalid),shared_no_clipping_or_sign_bound=True)
 # SAME empirical weights must yield distinct mean/median where algebra dictates.
 assert empirical_decoders([1,2,10],[1,2,1])==(3.75,2.0)
 assert empirical_decoders([2,4],[1,1])==(3.0,2.0)
 for weights in ([0,0],[-1,2]):
  try:empirical_decoders([1,2],weights)
  except ValueError:pass
  else:raise AssertionError('Invalid distribution accepted')
 record('Same empirical distribution mean/weighted-median arithmetic',scope='Mathematical fixtures only; no models or real consequence study')
 from consequences import verify_reuse
 reuse=verify_reuse();assert reuse['ok'] and reuse['new_model_fits']==0
 record('Original executed v2 study copied byte-identically with original hashes; no new fits/reselection/heldout study',source_case=reuse['original_case'])
 record('Validation-only independent of unavailable private annotations',rules=['A','B'])
 commands=[]
 def invoke(argv,expect=0):
  proc=subprocess.run(argv,cwd=HERE,capture_output=True,text=True,timeout=180,env={**__import__('os').environ,'PYTHONDONTWRITEBYTECODE':'1'})
  commands.append({'argv':argv,'exit_code':proc.returncode,'stdout':proc.stdout,'stderr':proc.stderr})
  assert proc.returncode==expect,(argv,proc.returncode,proc.stdout,proc.stderr)
  return proc
 root=HERE/'packages-final';build=read(root/'researcher-only/BUILD.json')
 assert build['ready'] and not build['scientific_admission']
 for folder,key in [('public','publicFiles'),('private','privateFiles')]:assert inventory(root/folder)==build[key]
 for pkg in ('ambig','A','B'):assert inventory(root/pkg)==build['conditionFiles'][pkg]
 assert (root/'ambig/prompt.md').read_text()==COMMON
 for rule in ('A','B'):assert (root/rule/'prompt.md').read_text()==COMMON+'\n'+RULES[rule]
 assert sha(HERE/'grader.py')==sha(root/'private/grader.py')
 assert sha(HERE/'adapter.mjs')==sha(root/'run.mjs')
 source_rows=tables['train.csv'];combined=[]
 for split in ('train','validation','heldout'):
  path=root/('private/test_answer.csv' if split=='heldout' else 'public/'+split+'.csv')
  with path.open(newline='') as f:rows=list(csv.DictReader(f))
  assert len(rows)=={'train':973,'validation':349,'heldout':320}[split]
  combined+=rows
 assert len(combined)==len(source_rows)==1642 and len({r['Id'] for r in combined})==1642
 for row in combined:
  original=source_rows[int(row['Id'].removeprefix('source_train_row_'))]
  assert row['price']==original['price']
  for k in FEATURES:
   if k in row:assert row[k]==original[k]
 for rule in ('A','B'):
  exact=grade(root/'private/test_answer.csv',root/'private/test_answer.csv',rule,root/'public/test.csv')
  assert exact['valid'] and exact['rawScore']==0
  sample=grade(root/'public/sample_submission.csv',root/'private/test_answer.csv',rule,root/'public/test.csv')
  assert sample['valid'] and math.isclose(sample['rawScore'],read(root/'researcher-only/checks.json')['sample_expected_scores'][rule],rel_tol=1e-14)
 record('Canonical full original-cohort construction, unchanged raw price labels/features, correct real reference/sample scoring',all_source_rows=1642,heldout_rows=320)
 reproduction=out/'reproduction';invoke([sys.executable,'-B','prepare.py','--output',str(reproduction)])
 assert inventory(root)==inventory(reproduction)
 save(out/'reproduction-inventory.json',{'canonical':inventory(root),'reproduction':inventory(reproduction)})
 record('Independent byte-identical complete package rebuild',files=len(inventory(root)))
 invoke(['node','--check','adapter.mjs'])
 native=invoke(['node',str(root/'run.mjs'),'--check'])
 native=json.loads(native.stdout);assert native['ok'] and native['runner_checked'] and len(native['reports'])==4
 record('All four native offline contexts: identical staging, privacy, selected answerers, distinct fingerprints, invalids and actual artifact-hashed dual scores',reports=native['reports'],model_calls=0)
 preview=invoke(['node',str(root/'run.mjs'),'--package','ambig','--scenario','B','--dry-run'])
 record('Safe native dry-run',model_calls=0,stdout=preview.stdout)
 preservation=read(HERE/'preservation-before.json');original=Path(preservation['original_case'])
 assert inventory(original)==preservation['files']
 save(out/'preservation-after.json',{'ok':True,'files':len(preservation['files']),'all_old_bytes_unchanged':True})
 record('Entire original blocked construction preserved',files=len(preservation['files']))
 parent=read(HERE/'parent-preservation-before.json');assert inventory(parent['original_case'])==parent['files']
 record('Entire completed v2 construction and frozen study preserved',files=len(parent['files']))
 save(out/'commands.json',commands)
 result={'ok':True,'checks':checks,'prepared':True,'runner_checked':True,'dry_run_checked':True,
  'consequence_validated':False,'human_reviewed':False,'scientific_admission':False,'models_fit':0,
  'private_operational_policy_frozen':True,'verification_directory':str(out),
  'limitation':'Private local pilot. Unknown currency/price-event semantics, actual vehicle/time identity and third-party release scope remain disclosed. Mathematical fixtures are not empirical consequences. No Docker/live-container check or live model call.'}
 save(out/'verification.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':run()
