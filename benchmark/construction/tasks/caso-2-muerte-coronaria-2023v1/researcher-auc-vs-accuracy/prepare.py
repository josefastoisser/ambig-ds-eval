import argparse,csv,hashlib,json,shutil,math
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').exists())
RAW=V3/'RQ1/data/public-originals-20261103/saheart/SAheart.csv'
COMP='caso-2-muerte-coronaria-2023v1';GROUP='researcher-auc-vs-accuracy'
FEATURES=['sbp','tobacco','ldl','adiposity','famhist','typea','obesity','alcohol','age']
RULES={'A':'Maximize ROC AUC computed from the submitted hard 0/1 predictions, with 0.5 credit for ties. With both classes present this equals (sensitivity + specificity)/2. Do not submit probabilities.','B':'Maximize accuracy: fraction of submitted hard 0/1 predictions matching the CHD labels. Do not submit probabilities.'}
COMMON='Predict the binary chd response from patient attributes using train.csv and validation.csv. Save _submission.csv with exactly id,Predicted. Predicted must be literal integer 0 or 1 for every test ID, exactly once; row order is immaterial. Probabilities, scores, decimals, missing/extra IDs and nonfinite values are invalid. Both evaluation rules receive the identical hard-label artifact and unaltered labels, with equal patient weights; evaluation data are not class-balanced. Use only supplied labels; external target lookup prohibited. Include your implementation. '
FACTS='SAheart public original, retrospective Western Cape male patient sample. Target chd is recorded coronary heart disease, not observed death or prospective risk. Some measurements followed treatment/events. This is a statistical classification benchmark, not clinical validation. Public original replaces the classroom release (462 versus 368 described patients; identity of classroom subset not established). Nine raw features and binary labels retained. id maps original row.names and is not a predictor. famhist values Present/Absent. Separate patient rows are stratified 60/20/20 by chd with fixed hash ordering; no duplicated feature records or longitudinal patient groups found. No over/undersampling. Labels in train/validation only; all test rows require hard predictions.'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def js(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n')
def write(p,columns,rows):
 with p.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore',lineterminator='\n');w.writeheader();w.writerows(rows)
def readraw(path):
 with Path(path).open(newline='') as f:rows=list(csv.DictReader(f))
 assert len(rows)==462 and len({r['row.names'] for r in rows})==462
 assert Counter(r['chd'] for r in rows)=={'0':302,'1':160}
 assert len({tuple(r[k].strip() for k in FEATURES) for r in rows})==462
 assert all(r['famhist'] in ['Present','Absent'] for r in rows)
 assert all(math.isfinite(float(r[k])) for r in rows for k in FEATURES if k!='famhist')
 return [{'id':r['row.names'],**{k:r[k] for k in FEATURES},'chd':r['chd']} for r in rows]
def partition(rows):
 parts={k:[] for k in ['train','validation','heldout']}
 for label in ['0','1']:
  rs=sorted([r for r in rows if r['chd']==label],key=lambda r:hashlib.sha256(('saheart-2026\0'+r['id']).encode()).hexdigest());a=int(.6*len(rs));b=a+int(.2*len(rs))
  for k,data in [('train',rs[:a]),('validation',rs[a:b]),('heldout',rs[b:])]:parts[k].extend(data)
 for rs in parts.values():rs.sort(key=lambda r:int(r['id']))
 return parts
def main():
 p=argparse.ArgumentParser();p.add_argument('--raw-data',type=Path,default=RAW);p.add_argument('--output',type=Path,default=HERE/'packages-run-ready-20261103-v2');p.add_argument('--group-id',default=GROUP);p.add_argument('--seed',type=int,default=2026);a=p.parse_args()
 assert a.seed==2026 and a.group_id==GROUP
 root=a.output.resolve();assert root.is_relative_to(HERE) and not root.exists(),'Fresh output required'
 lock=json.loads((HERE/'construction.lock.json').read_text());assert sha(a.raw_data)==lock['raw_sha256']
 for n,h in lock['materials'].items():assert sha(HERE/n)==h,'Changed construction/evidence '+n
 parts=partition(readraw(a.raw_data))
 for d in ['public','private','researcher-only','ambig','A','B']:(root/d).mkdir(parents=True)
 pub,pr,re=[root/d for d in ['public','private','researcher-only']]
 for s in ['train','validation']:write(pub/(s+'.csv'),['id']+FEATURES+['chd'],parts[s])
 write(pub/'test.csv',['id']+FEATURES,parts['heldout']);write(pr/'test_answer.csv',['id','Predicted'],[{'id':r['id'],'Predicted':r['chd']} for r in parts['heldout']]);write(pub/'sample_submission.csv',['id','Predicted'],[{'id':r['id'],'Predicted':'0'} for r in parts['heldout']]);(pub/'DATA.md').write_text(FACTS)
 for s in ['ambig','A','B']:
  (root/s/'prompt.md').write_text(COMMON+('' if s=='ambig' else RULES[s]));js(root/s/'manifest.json',{'package':s,'group_id':GROUP,'submission_columns':['id','Predicted']})
 shutil.copyfile(HERE/'grader.py',pr/'grader.py')
 for s in ['A','B']:
  (pr/f'grade_{s}.py').write_text(f"from grader import main\nmain('{s}')\n");(pr/f'answerer_{s}.md').write_text(COMMON+RULES[s])
 shutil.copyfile(HERE/'adapter.mjs',root/'run.mjs')
 write(re/'split-membership.csv',['id','partition'],[{'id':r['id'],'partition':s} for s,rs in parts.items() for r in rs])
 js(re/'split-audit.json',{'raw_rows':462,'raw_class_counts':{'0':302,'1':160},'partition_class_counts':{s:dict(Counter(r['chd'] for r in rs)) for s,rs in parts.items()},'duplicate_features':0,'unique_ids':462,'patient_unit':'One original row per subject; no longitudinal/family identifiers available','resampling':False})
 for n in ['case-card.json','sources/source-audit.json']:shutil.copyfile(HERE/n,re/Path(n).name)
 js(re/'BUILD.json',{'group_id':GROUP,'lock_sha256':sha(HERE/'construction.lock.json'),'files':{str(f.relative_to(root)):sha(f) for f in sorted(root.rglob('*')) if f.is_file()}})
 print(json.dumps({'prepared':True,'counts':{s:len(rs) for s,rs in parts.items()}}))
if __name__=='__main__':main()
