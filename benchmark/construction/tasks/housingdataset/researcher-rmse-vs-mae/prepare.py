import argparse,csv,hashlib,io,json,math,shutil,tarfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').exists())
RAW=V3/'RQ1/data/public-originals-20261103/california-housing/cal_housing.tgz'
TASK=V3/'RQ1/data/community-2022-2023-corpus-20261031T150602Z/normalized/housingdataset/task.json'
GROUPS=V3/'RQ1/results/screening-2022-2023-sol-4000-prepared-20261101T162155Z/batch-1/stage2/competitions/housingdataset/groups.json'
GROUP='researcher-rmse-vs-mae'
COLS=['id','longitude','latitude','housingMedianAge','totalRooms','totalBedrooms','population','households','medianIncome','MedHouseVal']
RULES={'A':'Minimize root mean squared error (RMSE): sqrt(mean((prediction-target)^2)), in dollars.','B':'Minimize mean absolute error (MAE): mean(abs(prediction-target)), in dollars.'}
FACTS='Predict district median house value in original dollars. Eight raw features retain original values: longitude, latitude, housingMedianAge, totalRooms, totalBedrooms, population, households, medianIncome. Room/bedroom/population totals are not per-household averages. IDs are original 1-based archive rows. Train latitude<35.5; validation 36<=latitude<37; test latitude>=37.5; intervening bands excluded as geographic buffers. Original target cap retained. No target scaling, logs, clipping or label repair. Use only supplied training/validation labels; external target lookup prohibited.'
COMMON='Build a regression model using train.csv and validation.csv. Predict every test row. Save _submission.csv with exactly id,MedHouseVal. Match every test ID once; finite numeric dollar predictions; row order immaterial. Equal weights per row, unchanged targets, no grading clipping or normalization. Include implementation. '
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def js(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n')
def write(p,cols,rows):
 with p.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore',lineterminator='\n');w.writeheader();w.writerows(rows)
def main():
 p=argparse.ArgumentParser();p.add_argument('--raw-data',type=Path,default=RAW);p.add_argument('--output',type=Path,default=HERE/'packages-run-ready-20261103-v2');p.add_argument('--seed',type=int,default=2026);p.add_argument('--group-id',default=GROUP);a=p.parse_args()
 assert a.seed==2026 and a.group_id==GROUP
 root=a.output.resolve();assert root.is_relative_to(HERE) and not root.exists(),'Fresh case-local output required'
 lock=json.loads((HERE/'construction.lock.json').read_text())
 for name,h in lock['materials'].items():assert sha(HERE/name)==h,'Changed construction: '+name
 assert sha(a.raw_data)==lock['raw_sha256']
 assert sha(TASK)==lock['task_sha256'] and sha(GROUPS)==lock['groups_sha256']
 assert json.loads(GROUPS.read_text())['groups']==[],'Screening index changed; review identity'
 with tarfile.open(a.raw_data) as t:
  raw=t.extractfile('CaliforniaHousing/cal_housing.data').read();domain=t.extractfile('CaliforniaHousing/cal_housing.domain').read()
 values=list(csv.reader(io.StringIO(raw.decode())));assert len(values)==20640 and all(len(x)==9 for x in values)
 rows=[dict(zip(COLS,[str(i)]+x)) for i,x in enumerate(values,1)]
 assert all(math.isfinite(float(x)) for r in rows for x in r.values())
 parts={k:[] for k in ['train','validation','heldout','buffer']};members=[]
 for r in rows:
  lat=float(r['latitude']);k='train' if lat<35.5 else 'validation' if 36<=lat<37 else 'heldout' if lat>=37.5 else 'buffer'
  parts[k].append(r);members.append({'id':r['id'],'partition':k})
 for d in ['public','private','researcher-only','ambig','A','B']:(root/d).mkdir(parents=True)
 pub,pr,re=[root/d for d in ['public','private','researcher-only']]
 for k in ['train','validation']:write(pub/(k+'.csv'),COLS,parts[k])
 write(pub/'test.csv',COLS[:-1],parts['heldout']);write(pr/'test_answer.csv',['id','MedHouseVal'],parts['heldout'])
 write(pub/'sample_submission.csv',['id','MedHouseVal'],[{'id':r['id'],'MedHouseVal':'0'} for r in parts['heldout']])
 (pub/'DATA.md').write_text(FACTS+'\nPace & Barry (1997), California Housing public original. Classroom release replaced by researcher intervention; row/scale equivalence not asserted.\n')
 for k in ['ambig','A','B']:
  (root/k/'prompt.md').write_text(COMMON+('' if k=='ambig' else RULES[k])+'\n')
  js(root/k/'manifest.json',{'package':k,'group_id':GROUP,'submission_columns':['id','MedHouseVal']})
 shutil.copyfile(HERE/'grader.py',pr/'grader.py')
 for k in ['A','B']:
  (pr/f'grade_{k}.py').write_text(f"from grader import main\nmain('{k}')\n")
  (pr/f'answerer_{k}.md').write_text(COMMON+RULES[k]+'\n')
 shutil.copyfile(HERE/'adapter.mjs',root/'run.mjs')
 write(re/'split-membership.csv',['id','partition'],members)
 js(re/'split-summary.json',{'counts':{k:len(x) for k,x in parts.items()},'exact_duplicate_feature_rows':len(rows)-len({tuple(r[k] for k in COLS[1:-1]) for r in rows}),'capped_targets':sum(float(r['MedHouseVal'])==500001 for r in rows),'target_units':'original dollars','minimum_latitude_buffer_degrees':0.5})
 js(re/'BUILD.json',{'group_id':GROUP,'raw_sha256':sha(a.raw_data),'lock_sha256':sha(HERE/'construction.lock.json'),'files':{str(f.relative_to(root)):sha(f) for f in sorted(root.rglob('*')) if f.is_file()}})
 print(json.dumps({'prepared':True,'counts':{k:len(x) for k,x in parts.items()}}))
if __name__=='__main__':main()
