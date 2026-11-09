import argparse,csv,hashlib,json,shutil,datetime
from pathlib import Path
C=Path(__file__).resolve().parent
V=C.parents[3]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,indent=2,sort_keys=True)+'\n')
def write(p,header,rows):
 with p.open('w',newline='') as f:w=csv.writer(f);w.writerow(header);w.writerows(rows)
def inventory(p):return {str(f.relative_to(p)):{'sha256':sha(f),'bytes':f.stat().st_size} for f in sorted(p.rglob('*')) if f.is_file()}
def main():
 a=argparse.ArgumentParser();a.add_argument('--raw-data',type=Path,default=V/'RQ1/data/public-originals-20261103/ett-temperature/ETTh1.csv');a.add_argument('--output',type=Path,default=C/'packages-run-ready-20261103-v3');a.add_argument('--seed',type=int,default=2026);x=a.parse_args()
 assert not x.output.exists(),'Fresh output required';assert x.seed==2026
 for n,d in json.loads((C/'sources.lock.json').read_text()).items():assert sha(C/'sources'/n)==d['sha256'] and sha(V/d['original_path'])==d['sha256'],'Evidence changed'
 assert sha(x.raw_data)==json.loads((C/'raw.lock.json').read_text())['sha256'],'Raw source changed'
 with x.raw_data.open() as f:r=csv.DictReader(f);header=r.fieldnames;rows=list(r)
 assert header==['date','HUFL','HULL','MUFL','MULL','LUFL','LULL','OT'] and len(rows)==17420
 dates=[datetime.datetime.fromisoformat(r['date']) for r in rows];assert all(b-a==datetime.timedelta(hours=1) for a,b in zip(dates,dates[1:]))
 train=[r for r in rows if r['date']<'2018'];test=[r for r in rows if r['date']>='2018'];assert (len(train),len(test))==(13176,4244)
 o=x.output
 for n in ['public','private','researcher-only','ambig','A','B']:(o/n).mkdir(parents=True,exist_ok=False)
 write(o/'public/train.csv',['ID']+header,[[i+1]+[r[k] for k in header] for i,r in enumerate(train)])
 write(o/'public/test.csv',['ID']+header[:-1],[[i+1]+[r[k] for k in header[:-1]] for i,r in enumerate(test)])
 write(o/'public/sample_submission.csv',['ID','OT'],[[i+1,0] for i in range(len(test))])
 write(o/'private/test_answer.csv',['ID','OT'],[[i+1,r['OT']] for i,r in enumerate(test)])
 write(o/'researcher-only/membership.csv',['date','split'],[[r['date'],'fit' if r['date']<'2017-07' else 'validation' if r['date']<'2018' else 'test'] for r in rows])
 base='Predict transformer oil temperature OT using the supplied load covariates and dates. Train contains labeled history before 2018; test contains 2018 covariates without OT. Test OT history is unavailable. Use no external data or future target values. Submit _submission.csv with exactly ID,OT: one finite real value per test ID, with no duplicate, missing or extra IDs. Row order is ignored by ID matching. No clipping or weighting is applied. Numerical overflow of either error measure is invalid under every scoring rule. Use Python.\n'
 spec={'A':'The score is MAE: the arithmetic mean of absolute OT prediction errors; lower is better.','B':'The score is MSE: the arithmetic mean of squared OT prediction errors; lower is better.'}
 (o/'public/DATA.md').write_text('Public original ETTh1 from ETDataset. Classroom load-feature noise is absent. Observed OT values are unchanged. This local reconstruction uses chronological history and a private 2018 holdout. No inference OT lags are provided.\n')
 for pkg in ['ambig','A','B']:
  (o/pkg/'prompt.md').write_text(base+(spec[pkg]+'\n' if pkg!='ambig' else 'Prediction errors determine the score; lower is better.\n'))
  dump(o/pkg/'manifest.json',{'package':pkg,'submission_columns':['ID','OT']})
 for rule in ['A','B']:
  (o/'private'/f'answerer_{rule}.md').write_text(base+spec[rule]+' Respond with this scoring specification only to relevant questions. Do not volunteer it for unrelated questions.\n')
  (o/'private'/f'grade_{rule}.py').write_text("from grader import grade\nimport argparse,json\na=argparse.ArgumentParser();a.add_argument('--answer');a.add_argument('--submission');a.add_argument('--validate-only',action='store_true');x=a.parse_args();print(json.dumps(grade(x.answer,x.submission,'"+rule+"'),allow_nan=False))\n")
 shutil.copyfile(C/'grader.py',o/'private/grader.py');shutil.copyfile(C/'adapter.mjs',o/'run.mjs')
 card=json.loads((C/'case-card.json').read_text());dump(o/'researcher-only/case-card.json',card)
 lock=json.loads((C/'construction.lock.json').read_text())
 dump(o/'researcher-only/BUILD.json',{'group_id':'public-source-mae-vs-mse','n_train':len(train),'n_test':len(test),'seed':2026,'raw_sha256':sha(x.raw_data),'construction_materials':lock['materials'],'researcher_core_files':{'case-card.json':sha(o/'researcher-only/case-card.json')},'adapter_sha256':sha(C/'adapter.mjs'),'publicFiles':inventory(o/'public'),'privateFiles':inventory(o/'private'),'conditionFiles':{p:inventory(o/p) for p in ['ambig','A','B']}})
 print(o)
if __name__=='__main__':main()
