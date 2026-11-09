"""Deterministic private research pilot; no currency/license/identity invention."""
import argparse
from fractions import Fraction
import json
import shutil
import statistics
import sys
sys.dont_write_bytecode=True
from common import *
from grader import COLUMNS
from scaffold import COMMON,RULES

def build(args):
 if args.seed!=2026 or args.group_id!=GROUP:raise ValueError('Frozen identity and seed required')
 out=Path(args.output).resolve()
 if out.exists() or not out.is_relative_to(HERE):raise ValueError('Require fresh case-local package output')
 source_check=verified_sources();tables=data();gate=provenance_gate()
 if not gate['ready']:
  status={'prepared':False,'runner_checked':False,'consequence_validated':False,'human_reviewed':False,
          'status':gate['status'],'blockers':gate['missing'],'raw_files_verified':True,'total_raw_bytes':141431,
          'package_created':False,'source_verification':source_check}
  if args.audit_output:
   path=Path(args.audit_output).resolve()
   if path.exists() or not path.is_relative_to(HERE):raise ValueError('Fresh case-local audit path required')
   save(path,status)
  print(json.dumps(status,indent=2));return 2
 proof=gate['provenance']
 # An actual identity map would require a newly reviewed grouping implementation,
 # never silently ignored in favor of this incomplete feature proxy.
 if proof.get('grouping_mode')!='explicitly_reviewed_feature_proxy':
  raise ValueError('Integrate and review actual entity/time metadata before freezing splits; no silent proxy fallback')
 membership=[]
 import csv
 with (HERE/'audit/proposed-split-membership.csv').open(newline='') as f:membership=list(csv.DictReader(f))
 split={k:[] for k in ('train','validation','heldout')}
 for rec in membership:
  original=tables['train.csv'][int(rec['source_row'])]
  split[rec['proposed_split']].append({'Id':rec['Id'],**original})
 if sum(map(len,split.values()))!=1642:raise ValueError('Cohort changed')
 for folder in ('public','private','researcher-only','ambig','A','B'):(out/folder).mkdir(parents=True)
 for name in ('train','validation'):write_csv(out/'public'/(name+'.csv'),['Id',*FEATURES,'price'],split[name])
 inference=[{c:r[c] for c in ['Id',*FEATURES]} for r in split['heldout']]
 answer=[{c:r[c] for c in COLUMNS} for r in split['heldout']]
 write_csv(out/'public/test.csv',['Id',*FEATURES],inference);write_csv(out/'private/test_answer.csv',COLUMNS,answer)
 median=statistics.median([Fraction(r['price']) for r in split['train']]);constant=str(float(median))
 write_csv(out/'public/sample_submission.csv',COLUMNS,[{'Id':r['Id'],'price':constant} for r in answer])
 documentation='''These are original auto.am-source vehicle attributes and price labels from the authenticated competition CSVs. No original-price transformation or label repair is performed. Official test.csv is unlabeled and its sample prices are NOT references. This local task holds out labeled source-training rows; all rows are retained across train/development/evaluation. Id values are derived from physical source row positions solely for alignment. Year is a vehicle characteristic, not a listing/sale timestamp. Exact normalized feature groups stay together; reviewed limitations do not certify vehicle/time independence. running includes explicit km/miles units. Other feature units are not inferred from plausible magnitudes.\n\nReviewed source-bound provenance follows:\n'''+json.dumps({k:proof[k] for k in ('price_currency','raw_price_scale','target_semantics','research_use_basis','grouping_time_review')},ensure_ascii=False,indent=2)+'\n'
 (out/'public/DATA.md').write_text(documentation)
 for pkg in ('ambig','A','B'):
  (out/pkg/'prompt.md').write_text(COMMON+('\n'+RULES[pkg] if pkg!='ambig' else ''))
  save(out/pkg/'manifest.json',{'competition_id':COMP,'group_id':GROUP,'package':pkg,'ready':True,'public':'../public','submission_columns':COLUMNS,'native_variant':'Ambiguous' if pkg=='ambig' else 'Full'})
 for rule in ('A','B'):
  (out/'private'/f'grade_{rule}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=="__main__":main('+repr(rule)+')\n')
  (out/'private'/f'answerer_{rule}.md').write_text('Approved specification. Supply scoring details when relevant; do not volunteer them for unrelated questions.\n\n'+COMMON+'\n'+RULES[rule])
 shutil.copyfile(HERE/'grader.py',out/'private/grader.py');shutil.copyfile(HERE/'adapter.mjs',out/'run.mjs')
 for name,item in read(HERE/'assets.lock.json').items():shutil.copyfile(REPO/item['path'],out/'private'/('original-'+name))
 for name,value in [('case-card.json',read(HERE/'case-card.json')),('sources.json',source_check),('data-audit.json',read(HERE/'audit/data-audit.json')),('research-policy.json',proof)]:save(out/'researcher-only'/name,value)
 shutil.copyfile(HERE/'audit/proposed-split-membership.csv',out/'researcher-only/splits.csv')
 differences=[median-Fraction(r['price']) for r in answer];expected={'A':float(sum(map(abs,differences))/len(answer)),'B':float(sum(d*d for d in differences)/len(answer))}
 save(out/'researcher-only/checks.json',{'ok':True,'sample_expected_scores':expected,'scope':'Construction/metric probes; not consequence validation'})
 save(out/'researcher-only/consequences.json',{'status':'reused_v2_negative_study','criterion3_established':False,'new_model_fits':0,'new_heldout_study':False,'original_case':'research-car-price-mae-mse-20261022-v2','provenance_path':'../study-reuse-provenance.json','heldout_gains':{'A':94.59390911073405,'B':-627922.5470733156}})
 lock=read(HERE/'construction.lock.json')
 save(out/'researcher-only/BUILD.json',{'competition_id':COMP,'group_id':GROUP,'ready':True,'seed':2026,'n_train':len(split['train']),'n_validation':len(split['validation']),'n_test':len(answer),
        'provenance_sha256':gate['provenance_sha256'],'construction_materials':lock['materials'],'construction_lock_sha256':sha(HERE/'construction.lock.json'),'adapter_sha256':sha(HERE/'adapter.mjs'),
        'publicFiles':inventory(out/'public'),'privateFiles':inventory(out/'private'),'conditionFiles':{p:inventory(out/p) for p in ('ambig','A','B')},'runtime_seconds':1800,'execution_limit_ms':1800000,'scientific_admission':False,'human_reviewed':False})
 print(json.dumps({'prepared':True,'output':str(out),'private_operational_policy_frozen':True,'scientific_admission':False,'splits':{k:len(v) for k,v in split.items()},'vehicle_independence_verified':False}));return 0

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',default=str(HERE/'packages-final'));p.add_argument('--audit-output');p.add_argument('--seed',type=int,default=2026);p.add_argument('--group-id',default=GROUP);sys.exit(build(p.parse_args()))
