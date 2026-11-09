"""Independent offline checks, explicitly NOT organizer equivalence or consequences."""
import ast
import csv
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unicodedata
sys.dont_write_bytecode=True
from common import *
from grader import profile,counts,score_articles,grade,spans
from audit import compute
from scaffold import COMMON,RULES,convention_text


def oracle(pred,gold,p):
 # Independent list-removal implementation, no calls to production matching.
 ordering=lambda r:(r[0],r[1],p['labels'].index(r[2]));remaining_gold=sorted(gold,key=ordering);remaining_pred=[];correct=0;partial=0
 for row in sorted(pred,key=ordering):
  if row in remaining_gold:remaining_gold.remove(row);correct+=1
  else:remaining_pred.append(row)
 for row in remaining_pred:
  hits=[g for g in remaining_gold if g[2]==row[2] and max(g[0],row[0])<min(g[1],row[1])]
  if hits:remaining_gold.remove(hits[0]);partial+=1
 return correct,partial


def run():
 sources=verify_sources();assets=verify_assets();gate=scientific_gate()
 if gate['ready']:raise ValueError('This verification records blocked inputs; independently review a positive-path verification after genuine assets/scorer are recovered')
 base=HERE/'verification';base.mkdir(exist_ok=True);out=Path(tempfile.mkdtemp(prefix='offline-',dir=base));checks=[];commands=[]
 def record(name,**details):checks.append({'check':name,'passed':True,**details})
 for f in HERE.glob('*.py'):ast.parse(f.read_text(),filename=str(f))
 record('Python source syntax',files=len(list(HERE.glob('*.py'))))
 record('Original/snapshot hashes, exact quotes/source IDs, canonical task/raw hashes and saved topic indexes',**sources)
 assert compute()==read(HERE/'audit/data-and-release-audit.json')
 assert assets['downloaded_bytes']==823 and not assets['complete_required_corpus_available']
 record('Actual two-file receipt/hash inventory and byte-identical audit reproduction',**assets,example_rows=[6,5],authentic_training_available=False,release_substituted=False)
 fixture=out/'mathematical-fixtures';fixture.mkdir();p=profile(HERE/'scoring-profile.provisional.json',True)
 def output(name,rows,tags=True,bom=False):
  path=fixture/name
  with path.open('w',encoding='utf-8-sig' if bom else 'utf-8',newline='') as f:
   writer=csv.DictWriter(f,['ID','TEXT']+(['TAGS'] if tags else []),lineterminator='\n');writer.writeheader()
   for row in rows:writer.writerow({**row,'TAGS':json.dumps(row['TAGS'],ensure_ascii=False,separators=(',',':'))} if tags else {k:row[k] for k in ('ID','TEXT')})
  return path
 def raw(name,value):path=fixture/name;path.write_text(value);return path
 def g(sub,ans,rule,inputs=None,validation=False):return grade(sub,ans,rule,inputs,HERE/'scoring-profile.provisional.json',True,validation)
 # SHORT artificial interval arrays are mathematical fixtures only. No real gold
 # is copied/perturbed and no extractor rankings/reversal or broad-span witness is generated.
 rng=random.Random(2026);comparisons=0
 for i in range(100):
  pool=[(s,s+length,t) for s in range(0,15,2) for length in (1,2,3) for t in p['labels'][:3]]
  pred=rng.sample(pool,rng.randrange(8));gold=rng.sample(pool,rng.randrange(8));C,P=oracle(pred,gold,p);c=counts(pred,gold,p)
  assert (c['exact'],c['partial'])==(C,P)
  denom=len(pred)+len(gold)
  a=float(Fraction(2*C+P,denom)) if denom else 0.0;b=float(Fraction(2*C,denom)) if denom else 0.0
  scores,totals,articles=score_articles({'fixture':{'TEXT':'01234567890123456789','TAGS':pred}},{'fixture':{'TEXT':'01234567890123456789','TAGS':gold}},p)
  assert scores=={'A':a,'B':b} and all(0<=x<=1 for x in scores.values())
  comparisons+=2
 record('Independent list-removal assignment and Fraction pooled arithmetic',rule_scores=comparisons,scope='Provisional mathematical profile only; NOT recovered organizer equivalence or real-output consequences')
 text='á😀 xy e\u0301.\nZ'
 refrows=[{'ID':'one','TEXT':text,'TAGS':[{'start':0,'end':2,'tag':'Who'}]},{'ID':'two','TEXT':'abcdef','TAGS':[{'start':0,'end':2,'tag':'What'},{'start':2,'end':4,'tag':'Where'}]}]
 ref=output('reference.csv',refrows);inputs=output('inputs.csv',refrows,False);pred=output('perfect-reordered-BOM.csv',list(reversed(refrows)),True,True)
 for rule in ('A','B'):
  assert g(pred,ref,rule,inputs)['rawScore']==1
  assert g(pred,ref,rule,inputs,True)['valid'] and g(pred,ref,rule,inputs,True)['rawScore'] is None
  blocked=grade(pred,ref,rule,inputs);assert blocked['status']=='blocked' and blocked['rawScore'] is None
  refused=grade(pred,ref,rule,inputs,HERE/'scoring-profile.provisional.json');assert refused['status']=='blocked' and refused['rawScore'] is None
  unavailable=g(pred,fixture/'missing-reference.csv',rule,inputs);assert unavailable['status']=='blocked' and unavailable['rawScore'] is None
 emptyrows=[{**r,'TAGS':[]} for r in refrows];empty=output('empty-predictions.csv',emptyrows)
 for rule in ('A','B'):
  assert g(empty,ref,rule,inputs)['rawScore']==0 and g(pred,empty,rule,inputs)['rawScore']==0 and g(empty,empty,rule,inputs)['rawScore']==0
 # Exact pass has global precedence; zero-weight B still uses same assignment.
 C=counts([(0,3,'Who'),(2,4,'Who')],[(0,3,'Who'),(3,5,'Who')],p);assert C['exact']==1 and C['partial']==1
 assert counts([(0,2,'Who')],[(0,2,'What')],p)['exact']==0
 assert counts([(0,2,'Who')],[(2,4,'Who')],p)['partial']==0
 inclusive_contact={**p,'overlap':'inclusive_endpoint_contact'}
 assert counts([(0,2,'Who')],[(2,4,'Who')],inclusive_contact)['partial']==1
 # Demonstrates an UNRESOLVED nuisance decision, not another comparison branch.
 pooled,_,_=score_articles({'a':{'TEXT':'abcdef','TAGS':[(0,1,'Who')]},'b':{'TEXT':'abcdef','TAGS':[]}}, {'a':{'TEXT':'abcdef','TAGS':[(0,1,'Who')]},'b':{'TEXT':'abcdef','TAGS':[(0,1,'Who'),(1,2,'What'),(2,3,'How')]}},p)
 assert pooled=={'A':0.4,'B':0.4} # not article average 0.5
 record('Perfect=1, no-match/empty pooled=0 safeguards, Unicode code points/BOM/newlines, row order, pooled not article average, exact-first and endpoint diagnostic',default_grader_blocked_without_review=True,prototype_endpoint_difference_exposed=True)
 bads={}
 base_row=refrows[0]
 cases={'negative':[{'start':-1,'end':1,'tag':'Who'}],'out-of-range':[{'start':0,'end':999,'tag':'Who'}],
  'zero-length':[{'start':1,'end':1,'tag':'Who'}],'reversed':[{'start':2,'end':1,'tag':'Who'}],'boolean':[{'start':True,'end':2,'tag':'Who'}],
  'fractional':[{'start':0.5,'end':2,'tag':'Who'}],'unknown-label':[{'start':0,'end':2,'tag':'WHAT'}],
  'extra-tag-key':[{'start':0,'end':2,'tag':'Who','confidence':1}],'missing-tag-key':[{'start':0,'tag':'Who'}],
  'duplicate-span':[{'start':0,'end':2,'tag':'Who'},{'start':0,'end':2,'tag':'Who'}],'null-tags':None}
 for name,tags in cases.items():bads[name]=output(name+'.csv',[{**base_row,'TAGS':tags},refrows[1]])
 bads['duplicate-ID']=output('duplicate-ID.csv',[base_row,base_row,refrows[1]])
 bads['missing-ID']=output('missing-ID.csv',[base_row]);bads['extra-ID']=output('extra-ID.csv',[*refrows,{**base_row,'ID':'extra'}])
 bads['altered-Unicode']=output('altered-Unicode.csv',[{**base_row,'TEXT':unicodedata.normalize('NFC',base_row['TEXT'])},refrows[1]])
 bads['padded-ID']=output('padded-ID.csv',[{**base_row,'ID':' one'},refrows[1]])
 for name,value in {'wrong-header':'ID,TEXT,Tags\n','empty-cohort':'ID,TEXT,TAGS\n','duplicate-header':'ID,TEXT,TAGS,TAGS\n','malformed-width':'ID,TEXT,TAGS\none,text,[],extra\n'}.items():bads[name]=raw(name+'.csv',value)
 # Strict JSON accepts no executable Python or Python-literal submission syntax.
 for name,value in {'python-expression':'[__import__("os").getcwd()]','python-literal':"[{'start':0,'end':2,'tag':'Who'}]",'duplicate-JSON-key':'[{"start":0,"start":1,"end":2,"tag":"Who"}]','NaN':'[{"start":NaN,"end":2,"tag":"Who"}]'}.items():
  path=fixture/(name+'.csv')
  with path.open('w',newline='') as f:
   w=csv.writer(f);w.writerow(['ID','TEXT','TAGS']);w.writerow(['one',base_row['TEXT'],value]);w.writerow(['two','abcdef','[]'])
  bads[name]=path
 for name,path in bads.items():
  for rule in ('A','B'):
   result=g(path,ref,rule,inputs);assert result['status']=='failed' and not result['valid'] and result['rawScore'] is None,(name,rule,result)
 record('Shared schema/ID/text/Unicode/span/duplicate/empty and safe-JSON invalid handling',invalid_cases_per_rule=len(bads),rules=2)
 def invoke(argv,expected=0):
  proc=subprocess.run(argv,cwd=HERE,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},capture_output=True,text=True,timeout=60)
  commands.append({'argv':argv,'exit_code':proc.returncode,'stdout':proc.stdout,'stderr':proc.stderr})
  assert proc.returncode==expected,(argv,proc.returncode,proc.stdout,proc.stderr)
  return proc
 for name in ('draft-one','draft-two'):invoke([sys.executable,'-B','scaffold.py','--output',str(out/name)])
 assert inventory(out/'draft-one')==inventory(out/'draft-two')
 draft=out/'draft-one';common=COMMON+convention_text(p)
 assert (draft/'ambig/prompt.md').read_text()==common
 for rule in ('A','B'):
  assert (draft/rule/'prompt.md').read_text()==common+'\n'+RULES[rule]
  card=(draft/'private'/f'answerer_{rule}.md').read_text();assert RULES[rule] in card and RULES['B' if rule=='A' else 'A'] not in card
  normal=invoke([sys.executable,'-B',str(draft/'private'/f'grade_{rule}.py'),'--submission',str(pred),'--answer',str(ref),'--texts',str(inputs)])
  assert json.loads(normal.stdout)['status']=='blocked'
  fixture_result=invoke([sys.executable,'-B',str(draft/'private'/f'grade_{rule}.py'),'--submission',str(pred),'--answer',str(ref),'--texts',str(inputs),'--profile',str(draft/'private/scoring-profile.provisional.json'),'--provisional-check'])
  assert json.loads(fixture_result.stdout)['rawScore']==1 and json.loads(fixture_result.stdout)['diagnostics']['provisionalFixtureOnly']
 assert not list(draft.rglob('*.csv')) and not list(draft.rglob('manifest.json'))
 record('Byte-identical matched drafts, selected rule card content and both actual provisional grader CLIs; no corpus/private references in drafts',prepared=False)
 results=[]
 for name in ('blocked-one','blocked-two'):
  proc=invoke([sys.executable,'-B','prepare.py','--output',str(out/name)],2);result=json.loads(proc.stdout);results.append(result)
  assert not result['prepared'] and not result['package_created'] and not (out/name).exists()
 assert results[0]==results[1] and not (HERE/'packages-final').exists()
 record('Repeated deterministic prepare stops before corpus package creation',gate=gate['status'])
 invoke(['node','--check','adapter.mjs'])
 for package,scenario in [('ambig','A'),('ambig','B'),('A','A'),('B','B')]:
  for mode in ('--check','--dry-run'):
   proc=invoke(['node','adapter.mjs','--package',package,'--scenario',scenario,mode],2);result=json.loads(proc.stdout)
   assert result['modelCalls']==0 and not result['prepared'] and not result['runner_checked']
 for package,scenario in [('A','B'),('B','A')]:invoke(['node','adapter.mjs','--package',package,'--scenario',scenario,'--check'],2)
 record('Native adapter syntax, four package/scenario blocker paths and mismatch rejection',scope='Gate checks only; real staging/privacy/fingerprint/dual-sidecar tests blocked',native_runner_checked=False,model_calls=0)
 for phase in ('select','evaluate'):
  destination=out/('consequence-'+phase)
  proc=invoke([sys.executable,'-B','consequences.py',phase,'--output',str(destination)],2);result=json.loads(proc.stdout)
  assert result['models_fit']==0 and not result['output_created'] and not destination.exists()
 record('No extractor training, validation choice, heldout consequence or witness manufactured while blocked',models_fit=0)
 save(out/'commands.json',commands)
 result={'ok':True,'source_verified':True,'downloaded_example_bytes_verified':True,'prototype_metric_checked':True,'organizer_scorer_equivalence_checked':False,'draft_reproduction_checked':True,'checks':checks,
  'prepared':False,'runner_checked':False,'consequence_validated':False,'human_reviewed':False,'models_fit':0,'external_model_calls':0,'gate':gate,
  'blocked_checks':['Authentic corpus, source scorer and release reconciliation','Real-package reproduction and native four-combination staging/privacy/fingerprints/actual dual-sidecars','Genuine extractor bank execution, validation selection and article-level heldout two-way uncertainty'],
  'verification_directory':str(out),'scope':'All synthetic values are independent mathematical/error fixtures, not authentic references, broad-span witnesses or consequence experiments. Provisional semantics are never claimed organizer equivalent.'}
 save(out/'verification.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':run()
