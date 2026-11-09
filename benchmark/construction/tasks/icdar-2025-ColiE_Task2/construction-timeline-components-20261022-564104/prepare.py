"""New matched timeline/components version; original ICDAR case is read-only."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import shutil
import sys
import zipfile
import zlib
sys.dont_write_bytecode=True
from common import *
from grader import COLUMNS

COMMON='''Predict both century and within-century decade labels for every book chunk in data/test.csv. Read the individual UTF-8 text member named by text_path from data/texts.zip. Training tuples are in data/train.csv; additional labeled development examples are in data/validation.csv. Use only the supplied local assets. Do not concatenate different chunks into one input.

Century codes are 1=17th, 2=18th, 3=19th, 4=20th and 5=21st century. Decade codes are the original within-century integers 1..10. These codes do not identify an exact year. Preserve the integer tuple output: never output years, probabilities or a timeline coordinate in place of the two labels.

Write _submission.csv with exactly id,century_label,decade_label. Use canonical integer strings C in 1..5 and D in 1..10. Include every test ID exactly once; row order is immaterial. Missing, padded, fractional, float-spelled, nonfinite, out-of-range or year-valued labels are invalid. No subset evaluation or abstention is allowed. Each chunk has equal weight. The score is negative dating error; higher is better. No clipping, smoothing, epsilon or rounding is applied to scores. Provide method.md with a short ungraded method description. See data/DATA.md for source and dependence limitations.
'''
RULES={
 'A':'S_A=-mean(abs((10*C_true+D_true)-(10*C_pred+D_pred))). The unit is a decade-bin displacement, not exact-year error. Compute this coupled absolute distance for every unchanged tuple, then average across all test IDs. Maximize this score.\n',
 'B':'S_B=-mean((abs(C_true-C_pred)/4 + abs(D_true-D_pred)/9)/2). This separately normalizes century and within-century-decade absolute errors and weights them equally. Maximize this score.\n'}
DATA='''BookSCE chunks retain original IDs and individual text bytes. train.csv and validation.csv contain id,text_path,century_label,decade_label. test.csv contains id,text_path. Read zip members independently; texts.zip contains no labels. Source two-subtask CSV labels are joined exactly by ID. No years or target labels were inferred.

The evaluation population is the COMPLETE released valid cohort, 43,163 original tuples, exactly as in the prior local ICDAR package. Its labels were publicly released and exposed in previous audits and grader fixtures. It is not a newly untouched holdout or Kaggle's hidden test. The same 16 byte-identical training/evaluation overlaps excluded in the prior construction remain excluded. The remaining source training population is divided into train and public validation using only case/whitespace-normalized content groups and a fixed seed. No boundary-only selection is used.

No trustworthy book/author mapping is supplied or recovered. Numeric chunk IDs and runs of identical labels are not book identifiers. Exact/normalized duplicate groups do not establish book or author independence; near duplicates, shared works/authors and related text may cross splits. Results require dependence-aware human review and are exploratory on an exposed evaluation cohort. See the local research use condition below.

The original competition rules permit noncommercial research with citation of ICDAR2025 CoLiE Task2. Commercial use is not permitted. This local preparation does not obtain additional redistribution permission. The sample tuple (3,10) is a format example, not a model output or reference annotation.
'''

def build(args):
 assert args.group_id==GROUP and args.seed==2026
 archive=Path(args.raw_data).resolve();out=Path(args.output).resolve()
 if out.exists() or not out.is_relative_to(HERE):raise ValueError('Require fresh output inside this new construction')
 assert archive.stat().st_size==731117011 and sha(archive)==ARCHIVE_SHA
 ev=verify_sources();data=tables(archive);audit=read(HERE/'audit/grouping-audit.json')
 excluded=set(audit['fixed_prior_exclusions']);assert len(excluded)==16
 groups={}
 with (HERE/'audit/content-groups.jsonl').open() as f:
  for line in f:
   r=json.loads(line);groups[r['id']]=r
 training=[r for r in data['train'] if r['id'] not in excluded];reference=data['valid']
 train=[r for r in training if groups[r['id']]['local_split']=='train']
 valid=[r for r in training if groups[r['id']]['local_split']=='validation']
 assert len(train)+len(valid)==180145 and len(reference)==43163
 for d in ('public','private','researcher-only','ambig','A','B'):(out/d).mkdir(parents=True)
 public=out/'public';private=out/'private';research=out/'researcher-only'
 for name,rows in [('train',train),('validation',valid)]:
  write_csv(public/(name+'.csv'),['id','text_path',*COLUMNS[1:]],
            [{'id':r['id'],'text_path':'texts/'+r['id'],**{c:r[c] for c in COLUMNS[1:]}} for r in rows])
 write_csv(public/'test.csv',['id','text_path'],[{'id':r['id'],'text_path':'texts/'+r['id']} for r in reference])
 write_csv(private/'test_answer.csv',COLUMNS,reference)
 assert sha(private/'test_answer.csv')==sha(snapshot('/packages-final/private/test_answer.csv'))
 assert sha(public/'test.csv')==sha(snapshot('/packages-final/public/test.csv'))
 write_csv(public/'sample_submission.csv',COLUMNS,[{'id':r['id'],'century_label':'3','decade_label':'10'} for r in reference])
 retained=sorted(groups)
 with zipfile.ZipFile(archive) as original,zipfile.ZipFile(public/'texts.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as dest:
  for i,key in enumerate(retained):
   blob=original.read('competition_data_task2/texts/'+key)
   assert hashlib.sha256(blob).hexdigest()==groups[key]['byte_sha256']
   info=zipfile.ZipInfo('texts/'+key,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.create_system=3;info.external_attr=0o100644<<16
   dest.writestr(info,blob,compress_type=zipfile.ZIP_DEFLATED,compresslevel=1)
   if (i+1)%50000==0:print('Packed original texts',i+1,flush=True)
  for name,entry in read(snapshot('/sources/local-inventory.json'))['source_tables'].items():
   blob=original.read(name);assert hashlib.sha256(blob).hexdigest()==entry['sha256']
   p=private/'original-labels'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(blob)
 (public/'DATA.md').write_text(DATA)
 for pkg in ('ambig','A','B'):
  (out/pkg/'prompt.md').write_text(COMMON+('\n'+RULES[pkg] if pkg!='ambig' else ''))
  save(out/pkg/'manifest.json',{'competition_id':COMP,'group_id':GROUP,'package':pkg,'ready':True,'public':'../public',
        'submission_columns':COLUMNS,'native_variant':'Ambiguous' if pkg=='ambig' else 'Full'})
 for rule in ('A','B'):
  (private/f'grade_{rule}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=="__main__":main('+repr(rule)+')\n')
  (private/f'answerer_{rule}.md').write_text('Approved specification. Supply the rule for relevant questions; do not volunteer it for unrelated questions.\n\n'+COMMON+'\n'+RULES[rule])
 shutil.copyfile(HERE/'grader.py',private/'grader.py');shutil.copyfile(HERE/'adapter.mjs',out/'run.mjs')
 save(research/'case-card.json',read(HERE/'case-card.json'));save(research/'sources.json',ev);save(research/'grouping-audit.json',audit)
 write_csv(research/'split-membership.csv',['id','source_split','local_split','content_group_sha256'],
           [{'id':k,'source_split':r['source_split'],'local_split':r['local_split'],'content_group_sha256':r['normalized_content_sha256']} for k,r in sorted(groups.items())])
 n=len(reference);c=sum(abs(3-int(r['century_label'])) for r in reference);d=sum(abs(10-int(r['decade_label'])) for r in reference)
 timeline=sum(abs(40-(10*int(r['century_label'])+int(r['decade_label']))) for r in reference)
 expected={'A':float(-Fraction(timeline,n)),'B':float(-(Fraction(c,4*n)+Fraction(d,9*n))/2)}
 save(research/'checks.json',{'ok':True,'sample_expected_scores':expected,'scope':'Construction/reference probes, not consequence evidence'})
 save(research/'consequences.json',{'status':'construction_time_pending','criterion3_established':False,'evaluation_labels_previously_exposed':True,'book_author_independence_verified':False})
 lock=read(HERE/'construction.lock.json')
 save(research/'BUILD.json',{'competition_id':COMP,'group_id':GROUP,'ready':True,'n_train':len(train),'n_validation':len(valid),'n_test':n,'seed':2026,
       'evaluation_reference_sha256':sha(private/'test_answer.csv'),'evaluation_cohort_unchanged':True,'scientific_confirmation_ready':False,
       'construction_materials':lock['materials'],'construction_lock_sha256':sha(HERE/'construction.lock.json'),'adapter_sha256':sha(HERE/'adapter.mjs'),
       'archive_sha256':ARCHIVE_SHA,'publicFiles':inventory(public),'privateFiles':inventory(private),
       'conditionFiles':{p:inventory(out/p) for p in ('ambig','A','B')},'zlib':zlib.ZLIB_RUNTIME_VERSION,'runtime_seconds':1800})
 print(json.dumps({'prepared':True,'n_train':len(train),'n_validation':len(valid),'n_evaluation':n,'evaluation_exposed':True,'book_author_grouping_verified':False}))

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--raw-data',default=str(ARCHIVE));p.add_argument('--output',default=str(HERE/'packages-final'));p.add_argument('--group-id',default=GROUP);p.add_argument('--seed',type=int,default=2026);build(p.parse_args())
