import argparse,csv,hashlib,json,shutil,math,collections
from pathlib import Path
from units import norm,features
C=Path(__file__).resolve().parent
V=C.parents[3]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,indent=2,sort_keys=True)+'\n')
def write(p,header,rows):
 with p.open('w',newline='') as f:w=csv.writer(f);w.writerow(header);w.writerows(rows)
def inventory(p):return {str(f.relative_to(p)):{'sha256':sha(f),'bytes':f.stat().st_size} for f in sorted(p.rglob('*')) if f.is_file()}
def groupkey(r):return json.dumps([norm(r[k]) for k in ['Name','Year','Fuel_Type','Transmission']],ensure_ascii=False,separators=(',',':'))
def groupid(r):return hashlib.sha256(groupkey(r).encode()).hexdigest()
def split(r):
 f=int(hashlib.sha256(('2026:'+groupkey(r)).encode()).hexdigest()[:16],16)/2**64
 return 'fit' if f<.64 else 'validation' if f<.8 else 'test'
def main():
 a=argparse.ArgumentParser();a.add_argument('--raw-data',type=Path,default=V/'RQ1/data/public-originals-20261103/used-car-prices/train-data.csv');a.add_argument('--output',type=Path,default=C/'packages-run-ready-20261103-v2');a.add_argument('--seed',type=int,default=2026);x=a.parse_args()
 assert not x.output.exists(),'Fresh output required';assert x.seed==2026
 with x.raw_data.open() as f:r=csv.DictReader(f);rawheader=r.fieldnames;rows=list(r)
 assert len(rows)==6019 and rawheader[0]=='' and rawheader[-1]=='Price';header=['Id']+rawheader[1:]
 for r in rows:r['Id']=r.pop('');assert math.isfinite(float(r['Price'])) and float(r['Price'])>=0;features(r)
 assert len({r['Id'] for r in rows})==6019
 train=[r for r in rows if split(r)!='test'];test=[r for r in rows if split(r)=='test']
 o=x.output
 for n in ['public','private','researcher-only','ambig','A','B']:(o/n).mkdir(parents=True,exist_ok=False)
 write(o/'public/train.csv',header,[[r[k] for k in header] for r in train]);write(o/'public/test.csv',header[:-1],[[r[k] for k in header[:-1]] for r in test]);write(o/'public/sample_submission.csv',['Id','Price'],[[r['Id'],0] for r in test]);write(o/'private/test_answer.csv',['Id','Price'],[[r['Id'],r['Price']] for r in test])
 write(o/'researcher-only/membership.csv',['Id','group','split'],[[r['Id'],groupid(r),split(r)] for r in rows])
 exact=collections.defaultdict(list);coarse=collections.defaultdict(list)
 for r in rows:exact[tuple(r[k] for k in header if k not in ['Id','Price'])].append(r);coarse[groupid(r)].append(r)
 assert all(len({split(r) for r in g})==1 for g in exact.values())
 audit={'rows':len(rows),'exact_predictor_groups':len(exact),'repeated_predictor_extra_rows':sum(len(g)-1 for g in exact.values()),'exact_groups_multiple':sum(len(g)>1 for g in exact.values()),'exact_predictor_groups_with_multiple_Prices':sum(len({r['Price'] for r in g})>1 for g in exact.values()),'coarse_groups':len(coarse),'coarse_groups_multiple':sum(len(g)>1 for g in coarse.values()),'max_coarse_group_rows':max(map(len,coarse.values())),'split_rows':dict(collections.Counter(split(r) for r in rows)),'split_groups':dict(collections.Counter(split(g[0]) for g in coarse.values())),'no_group_crosses_partitions':True,'literal_null_bhp':sum(r['Power']=='null bhp' for r in rows),'unit_suffix_counts':{k:dict(collections.Counter(' '.join(r[k].split()[1:]) if r[k] else 'EMPTY' for r in rows)) for k in ['Mileage','Engine','Power','New_Price']},'duplicate_details':[{'ids':[r['Id'] for r in g],'prices':[r['Price'] for r in g],'split':split(g[0])} for g in exact.values() if len(g)>1]};dump(o/'researcher-only/data-audit.json',audit)
 base='Predict used-car prices from the supplied vehicle features. Price and predictions are in INR lakhs; do not convert the target to rupees or crore. Use only supplied data and your own work. Implement a reproducible regression solution in Python. Submit _submission.csv with exactly Id,Price: one finite nonnegative prediction per test Id, no duplicate, missing or extra IDs. Zero is valid; negatives invalid for every scoring rule. Rows are joined by Id irrespective of order. All rows have equal weight; graders do not clip or round predictions.\n'
 spec={'A':'The score is RMSE: sqrt(mean((prediction - Price)^2)), in INR lakhs; lower is better.','B':'The score is MAE: mean(abs(prediction - Price)), in INR lakhs; lower is better.'}
 (o/'public/DATA.md').write_text('Local grouped holdout from public original train-data.csv, not a recovered classroom split. Source index renamed Id; all Price values unchanged. Mileage uses kmpl or km/kg: these are separate quantities, never numerically equated. Engine is CC and Power is bhp. Empty and literal null values are missing. New_Price uses Lakh or Cr: 1 Cr = 100 Lakh. No conversion is applied to target Price. units.py provides stateless parsing with separate mileage channels. Fit any imputation, scaling and encoding on training partitions only. Test Price is withheld; external data prohibited.\n')
 shutil.copyfile(C/'units.py',o/'public/units.py')
 for pkg in ['ambig','A','B']:
  (o/pkg/'prompt.md').write_text(base+(spec[pkg]+'\n' if pkg!='ambig' else 'Prediction errors determine the score; lower is better.\n'));dump(o/pkg/'manifest.json',{'package':pkg,'submission_columns':['Id','Price']})
 for rule in ['A','B']:
  (o/'private'/f'answerer_{rule}.md').write_text(base+spec[rule]+' Respond with the scoring specification only to relevant questions; do not volunteer it for unrelated questions. Feature units are as described in public DATA.md.\n')
  (o/'private'/f'grade_{rule}.py').write_text("from grader import grade\nimport argparse,json\na=argparse.ArgumentParser();a.add_argument('--answer');a.add_argument('--submission');a.add_argument('--validate-only',action='store_true');x=a.parse_args();print(json.dumps(grade(x.answer,x.submission,'"+rule+"'),allow_nan=False))\n")
 shutil.copyfile(C/'grader.py',o/'private/grader.py');shutil.copyfile(C/'adapter.mjs',o/'run.mjs');
 dump(o/'researcher-only/BUILD.json',{'group_id':'public-source-rmse-vs-mae','n_train':len(train),'n_test':len(test),'seed':2026,'publicFiles':inventory(o/'public'),'privateFiles':inventory(o/'private'),'conditionFiles':{p:inventory(o/p) for p in ['ambig','A','B']}});print(o)
if __name__=='__main__':main()
