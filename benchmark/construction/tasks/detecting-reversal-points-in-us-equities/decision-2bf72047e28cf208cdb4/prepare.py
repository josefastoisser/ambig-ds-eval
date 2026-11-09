"""One canonical accuracy/macro-F1 reconstruction; supporting group is evidence only."""
import sys
sys.dont_write_bytecode=True
import argparse,csv,json,hashlib,shutil,collections
from pathlib import Path
import numpy as np
from data import load,split,NUMERIC
P=Path(__file__).resolve().parent;V3=P.parents[3];COMP=P.parent.name;GROUP=P.name;SUPPORT='decision-7cbcf37ccfcb42916b25';RUN=V3/'RQ1/results/community-2025-new-after-first-748-20261017T094245Z'
def sha(file):
 h=hashlib.sha256()
 with Path(file).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def canonical(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def dump(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
def inventory(p):return {str(f.relative_to(p)):{'bytes':f.stat().st_size,'sha256':sha(f)} for f in sorted(p.rglob('*')) if f.is_file()}
def write_csv(p,fields,rows):
 with p.open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fields,lineterminator='\n');w.writeheader();w.writerows(rows)
def sources(run,raw):
 d={'raw-zip':raw/(COMP+'.zip'),'stage2-groups.json':run/'stage2/competitions'/COMP/'groups.json','stage2-state.json':run/'stage2/competitions'/COMP/'state.json'}
 for g in [GROUP,SUPPORT]:
  d[g+'-evidence.json']=run/'stage2/competitions'/COMP/'evidence'/(g+'.json')
  for f in ['output','state','input']:d[g+'-stage3-'+f+'.json']=run/'stage3/competitions'/COMP/g/(f+'.json')
 return d
COMMON='''Classify anonymized equity observations as H (high/reversal pattern), L (low/reversal pattern), or the literal string None (non-swing). The inputs contain numeric momentum/ratio features and Boolean signal descriptors. Train a classifier from the supplied labeled data and predict every hidden-test row.

Public inputs are data/train.csv, data/validation.csv and data/test.csv. CSV metadata gives id, ticker_id and date t plus momentum, ratio, sm_momentum and sm_ratio. Training and validation also contain class_label; test does not. data/signals_train.npz, signals_validation.npz and signals_test.npz contain a Boolean array named signals in exactly the matching CSV row order. data/signal_feature_names.json lists its 68,499 columns. These are all original Boolean features, stored compactly without truncation or feature selection. Numeric features retain float64 precision. The source train_id is renamed id. Do not join rows by position across different splits.

This local holdout is chronological across all tickers, with 30-calendar-day gaps between training, validation and test populations. Original source feature-generation code and target horizon are not provided. Label-fitted transformations must use training labels; public validation is available for model selection. 

Write submission.csv with exactly the header id,class_label, one prediction for every test ID in test.csv order, no duplicate/missing/extra IDs. Valid labels are exactly H, L, None (case sensitive). None is a literal class string, never a null/missing field. N, NONE, blanks, null and NaN are not aliases. When using pandas read these files with keep_default_na=False and ticker_id as a string; CSV parsing never converts None to missing. One hard class prediction is required per row.

Evaluation conventions: the following metrics use the same fixed evaluation rows. Accuracy is exact class matches divided by the number of rows. Three-class macro F1 is the arithmetic mean of F1_H, F1_L and F1_None, where F1_c=2TP_c/(2TP_c+FP_c+FN_c), assigning zero if that denominator is zero. All rows have equal weight, without ticker averaging, sampling masks or class weights in scoring. Higher is better. Accuracy equals micro F1 under this single-label, exhaustive-class convention. Compare primary scores only; equal scores remain ties.

Execution budget: 30 minutes, 2 CPUs, 4 GiB RAM. Python numpy, scipy, pandas and scikit-learn are available; no external data or downloads are needed.
'''
RES={'A':'Metric rule: accuracy. Final primary scoring uses accuracy on the fixed evaluation population.','B':'Metric rule: three-class macro F1. Final primary scoring uses the defined three-class macro F1 on the fixed evaluation population.'}
def main():
 a=argparse.ArgumentParser();a.add_argument('--screening-run',type=Path,default=RUN);a.add_argument('--group-id',default=GROUP);a.add_argument('--raw-data',type=Path,default=V3/'downloads'/COMP);a.add_argument('--output',type=Path,default=P/'packages-final');a.add_argument('--seed',type=int,default=2026);args=a.parse_args()
 if args.group_id!=GROUP or args.seed!=2026:raise ValueError('Unreviewed group or seed')
 if args.output.exists():raise SystemExit('Refusing existing output: '+str(args.output))
 lock=json.loads((P/'construction.lock.json').read_text());src=sources(args.screening_run,args.raw_data)
 for name,file in src.items():assert sha(file)==lock['sources'][name],('Changed source',name)
 for name,h in lock['materials'].items():assert sha(P/name)==h,('Changed construction',name)
 groups=json.loads(src['stage2-groups.json'].read_text());assert all(any(x['group_id']==g for x in groups['groups']) for g in [GROUP,SUPPORT]);assert json.loads(src['stage2-state.json'].read_text())['status']=='complete'
 for g in [GROUP,SUPPORT]:
  state=json.loads(src[g+'-stage3-state.json'].read_text());assessment=json.loads(src[g+'-stage3-output.json'].read_text());inp=json.loads(src[g+'-stage3-input.json'].read_text());assert state['status']=='complete' and canonical(assessment)==state['output_sha256'] and canonical(inp)==state['input_sha256'];assert assessment['group_id']==g
 rows,X,N,names=load(src['raw-zip']);membership,report=split(rows);assert report==json.loads((P/'construction-data-audit.json').read_text()),'Changed split: review required'
 out=args.output
 for folder in ['public','private','researcher-only','ambig','A','B']:(out/folder).mkdir(parents=True)
 dump(out/'public/signal_feature_names.json',names)
 for subset in ['train','validation','test']:
  idx=[i for i,s in enumerate(membership) if s==subset];fields=['id','ticker_id','t',*NUMERIC]+([] if subset=='test' else ['class_label'])
  rr=[]
  for i in idx:
   r={k:rows[i][k] for k in ['id','ticker_id','t']};r.update(dict(zip(NUMERIC,N[i].tolist())))
   if subset!='test':r['class_label']=rows[i]['class_label']
   rr.append(r)
  write_csv(out/'public'/(subset+'.csv'),fields,rr);np.savez_compressed(out/'public'/('signals_'+subset+'.npz'),signals=X[idx])
 idx=[i for i,s in enumerate(membership) if s=='test'];write_csv(out/'private/test_answer.csv',['id','class_label'],[{k:rows[i][k] for k in ['id','class_label']} for i in idx]);write_csv(out/'public/sample_submission.csv',['id','class_label'],[{'id':rows[i]['id'],'class_label':'None'} for i in idx])
 (out/'public/DATA.md').write_text(COMMON)
 for pkg in ['ambig','A','B']:
  (out/pkg/'prompt.md').write_text(COMMON+('\n'+RES[pkg]+'\n' if pkg!='ambig' else ''));dump(out/pkg/'manifest.json',{'package':pkg,'group_id':GROUP,'supporting_group_id':SUPPORT,'submission_columns':['id','class_label']})
 shutil.copyfile(P/'grader.py',out/'private/grader.py')
 for rule in ['A','B']:
  (out/'private'/('grade_'+rule+'.py')).write_text("import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nmain('"+rule+"')\n");(out/'private'/('answerer_'+rule+'.md')).write_text(COMMON+'\n'+RES[rule]+'\nAnswer relevant evaluation questions using this specification; do not volunteer metric selection in unrelated answers.\n')
 shutil.copyfile(P/'adapter.mjs',out/'run.mjs');dump(out/'researcher-only/split.json',[dict(r,partition=s) for r,s in zip(rows,membership)]);dump(out/'researcher-only/data-audit.json',report);dump(out/'researcher-only/raw-label-audit.json',json.loads((P/'raw-label-audit.json').read_text()));dump(out/'researcher-only/case-card.json',json.loads((P/'case-card.json').read_text()));dump(out/'researcher-only/sources.json',lock['sources']);dump(out/'researcher-only/BUILD.json',{'competition_id':COMP,'group_id':GROUP,'supporting_group_id':SUPPORT,'seed':2026,'sources':lock['sources'],'construction_materials':lock['materials'],'n_train':report['counts']['train'],'n_test':report['counts']['test'],'counts':report['counts'],'adapter_sha256':sha(P/'adapter.mjs'),'publicFiles':inventory(out/'public'),'privateFiles':inventory(out/'private'),'conditionFiles':{k:inventory(out/k) for k in ['ambig','A','B']}})
 print(json.dumps({'prepared':str(out),'counts':report['counts'],'class_counts':report['class_counts']}))
if __name__=='__main__':main()
