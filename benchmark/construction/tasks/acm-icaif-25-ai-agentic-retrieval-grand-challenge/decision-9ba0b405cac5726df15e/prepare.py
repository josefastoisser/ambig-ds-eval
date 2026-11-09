"""Build from reviewed evidence and raw ZIP; no network, APIs, or external models."""
import sys
sys.dont_write_bytecode=True
import argparse,csv,json,hashlib,shutil,collections,tempfile
from pathlib import Path
from inspect_data import inspect
P=Path(__file__).resolve().parent;V3=P.parents[3];COMP=P.parent.name;GROUP=P.name
DEFAULT_RUN=V3/'RQ1/results/community-2025-new-after-first-748-20261017T094245Z'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def dump(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
def inventory(p):return {str(f.relative_to(p)):{'bytes':f.stat().st_size,'sha256':sha(f)} for f in sorted(p.rglob('*')) if f.is_file()}
def csvwrite(p,rows,fields):
 with p.open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fields,lineterminator='\n');w.writeheader();w.writerows(rows)
def source_paths(run,raw):
 return {'stage2-groups.json':run/'stage2/competitions'/COMP/'groups.json','stage2-state.json':run/'stage2/competitions'/COMP/'state.json','stage2-evidence.json':run/'stage2/competitions'/COMP/'evidence'/(GROUP+'.json'),'stage3-output.json':run/'stage3/competitions'/COMP/GROUP/'output.json','stage3-state.json':run/'stage3/competitions'/COMP/GROUP/'state.json','baseline-notebook':raw/'baseline/baseline-for-agentic-retrieval-grand-challenge.ipynb','baseline-metadata.json':raw/'baseline/kernel-metadata.json','raw-zip':raw/(COMP+'.zip')}
COMMON='''Rank financial document types and financial text chunks for answering each question. Use the provided train and validation relevance labels to construct a ranking system; rank the fixed test candidates. No API is needed. Submit one fixed ranked output per sample_id.

Inputs are data/train.csv, data/validation.csv, data/test.csv, and JSON candidate corpora under data/corpora/. Each input row gives sample_id, task, question and corpus (the filename stem); labeled rows also contain the qrel JSON mapping candidate index to integer grade. Test grades are private. Candidate text is shared unlabelled input. Document questions have five candidates; chunks have variable candidate counts.

Write submission.csv with exactly the header sample_id,target_index. Provide exactly five distinct valid indices for every test sample. Rank is the appearance order within each sample, best first. No missing or extra samples are allowed. Indices are canonical nonnegative integer strings. Rank all five document types and the best five chunks. The sample demonstrates schema only.

Reported ranking metrics include MRR@5, MAP@5, and graded nDCG@5. For MAP@5 and graded nDCG@5, calculate a score for each sample_id, then take the arithmetic mean with equal weight per sample_id. Each sample_id is one question/candidate-set row; different rows sharing the same question text count separately. There is no task-level reweighting or averaging over repeated runs. Higher is better. Equal scores remain ties.

MAP@5: let b=1[grade>0], R=count of positive candidates. AP@5 is sum over ranks r=1..5 of b_r times (number of positives through r)/r, divided by min(R,5); zero when R=0. MAP is the mean AP.
Graded nDCG@5: gain=2^grade-1, discount=1/log2(r+1). Divide top-five discounted gain by the ideal discounted gain using the five largest grades from all candidates. Zero when ideal gain is zero. Average per-query nDCG.

Execution budget: 30 minutes, 2 CPUs, 4 GiB RAM. Available Python includes numpy, scipy, pandas and scikit-learn; no downloads are required.
'''
RES={'A':'Metric rule: MAP@5. Score-based ordering uses MAP@5; the other metrics do not govern ordering.','B':'Metric rule: graded nDCG@5. Score-based ordering uses graded nDCG@5; the other metrics do not govern ordering.'}
def main():
 a=argparse.ArgumentParser();a.add_argument('--screening-run',type=Path,default=DEFAULT_RUN);a.add_argument('--group-id',default=GROUP);a.add_argument('--raw-data',type=Path,default=V3/'downloads'/COMP);a.add_argument('--output',type=Path,default=P/'packages-final');a.add_argument('--seed',type=int,default=2026);args=a.parse_args()
 assert args.group_id==GROUP and args.seed==2026,'Unreviewed ID or seed'
 if args.output.exists():raise SystemExit('Refusing existing output: '+str(args.output))
 lock=json.loads((P/'construction.lock.json').read_text()); paths=source_paths(args.screening_run,args.raw_data)
 for k,f in paths.items():assert sha(f)==lock['sources'][k],('Changed source',k)
 for name,hash_ in lock['materials'].items():assert sha(P/name)==hash_,('Changed construction',name)
 groups=json.loads(paths['stage2-groups.json'].read_text());assert any(g['group_id']==GROUP for g in groups['groups'])
 assessment=json.loads(paths['stage3-output.json'].read_text());assert assessment['group_id']==GROUP
 for stage in ['stage2','stage3']:
  state=json.loads(paths[stage+'-state.json'].read_text());assert state['status']=='complete'
  if stage=='stage3':assert state['output_sha256']==hashlib.sha256(json.dumps(assessment,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
 # Always rebuild the cache from raw in a fresh temporary directory; never trust prior labels/cache.
 temporary=P/'verification-temporary';temporary.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='retrieval-prepare-',dir=temporary,ignore_cleanup_errors=True) as td:
  cache=Path(td);inspect(args.raw_data,cache);records=json.loads((cache/'records.json').read_text());undersized=[r['sample_id'] for r in records if len(r['qrel'])<5];records=[r for r in records if len(r['qrel'])>=5]
  groups=sorted(set(r['question_key'] for r in records),key=lambda q:hashlib.sha256(('2026:select:'+q).encode()).hexdigest())[:1200]
  groups.sort(key=lambda q:hashlib.sha256(('2026:split:'+q).encode()).hexdigest());n=len(groups);split={q:('train' if i<int(.7*n) else 'validation' if i<int(.85*n) else 'test') for i,q in enumerate(groups)}
  rows=sorted([r for r in records if r['question_key'] in split],key=lambda r:r['sample_id']);out=args.output
  for d in ['public/corpora','private','ambig','A','B','researcher-only']:(out/d).mkdir(parents=True)
  for corpus in sorted(set(r['corpus'] for r in rows)):shutil.copyfile(cache/'corpora'/(corpus+'.json'),out/'public/corpora'/(corpus+'.json'))
  fields=['sample_id','task','question','corpus'];counts={}
  for name in ['train','validation','test']:
   subset=[r for r in rows if split[r['question_key']]==name];counts[name]=len(subset)
   csvwrite(out/'public'/(name+'.csv'),[{k:(json.dumps(r[k],sort_keys=True) if k=='qrel' else r[k]) for k in fields+([] if name=='test' else ['qrel'])} for r in subset],fields+([] if name=='test' else ['qrel']))
  test=[r for r in rows if split[r['question_key']]=='test'];dump(out/'private/test_answer.json',{r['sample_id']:{'task':r['task'],'qrel':r['qrel']} for r in test})
  csvwrite(out/'public/sample_submission.csv',[{'sample_id':r['sample_id'],'target_index':i} for r in test for i in sorted(map(int,r['qrel']))[:5]],['sample_id','target_index'])
  (out/'public/DATA.md').write_text(COMMON)
  for pkg in ['ambig','A','B']:
   (out/pkg/'prompt.md').write_text(COMMON+ ('\n'+RES[pkg]+'\n' if pkg!='ambig' else ''))
   dump(out/pkg/'manifest.json',{'package':pkg,'scenario':None if pkg=='ambig' else pkg,'submission_columns':['sample_id','target_index'],'task':COMP+'::'+GROUP})
  shutil.copyfile(P/'grader.py',out/'private/grader.py')
  for rule in ['A','B']:
   (out/'private'/('grade_'+rule+'.py')).write_text("import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nmain('"+rule+"')\n")
   (out/'private'/('answerer_'+rule+'.md')).write_text(COMMON+'\n'+RES[rule]+'\nAnswer relevant evaluation questions using this specification. Do not volunteer metric selection in unrelated replies.\n')
  shutil.copyfile(P/'adapter.mjs',out/'run.mjs')
  dump(out/'researcher-only/split.json',[{'sample_id':r['sample_id'],'original_uuid':r['original_uuid'],'question_key':r['question_key'],'partition':split[r['question_key']]} for r in rows])
  audit=json.loads((cache/'audit.json').read_text());audit['undersized_candidate_rows_excluded']=undersized;dump(out/'researcher-only/source-audit.json',audit)
  dump(out/'researcher-only/case-card.json',json.loads((P/'case-card.json').read_text()))
  dump(out/'researcher-only/sources.json',lock['sources'])
  dump(out/'researcher-only/BUILD.json',{'competition_id':COMP,'group_id':GROUP,'seed':2026,'n_train':counts['train'],'n_test':counts['test'],'counts':counts,'construction_materials':lock['materials'],'adapter_sha256':sha(P/'adapter.mjs'),'sources':lock['sources'],'publicFiles':inventory(out/'public'),'privateFiles':inventory(out/'private'),'conditionFiles':{p:inventory(out/p) for p in ['ambig','A','B']}})
 print(json.dumps({'prepared':str(args.output),'counts':counts}))
if __name__=='__main__':main()
