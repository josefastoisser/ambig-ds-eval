import argparse,csv,hashlib,json,shutil,math
from pathlib import Path
C=Path(__file__).resolve().parent
V=C.parents[3]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,indent=2,sort_keys=True)+'\n')
def write(p,header,rows):
 with p.open('w',newline='') as f:w=csv.writer(f);w.writerow(header);w.writerows(rows)
def inventory(p):return {str(f.relative_to(p)):{'sha256':sha(f),'bytes':f.stat().st_size} for f in sorted(p.rglob('*')) if f.is_file()}
def main():
 a=argparse.ArgumentParser();a.add_argument('--raw-data',type=Path,default=V/'RQ1/data/public-originals-20261103/ames-housing/train.csv');a.add_argument('--output',type=Path,default=C/'packages-run-ready-20261103-v2');a.add_argument('--seed',type=int,default=2026);x=a.parse_args()
 assert not x.output.exists(),'Fresh output required';assert x.seed==2026
 for n,d in json.loads((C/'sources.lock.json').read_text()).items():assert sha(C/'sources'/n)==d['sha256'] and sha(V/d['original_path'])==d['sha256'],'Evidence changed'
 for n,h in json.loads((C/'construction.lock.json').read_text())['materials'].items():assert sha(C/n)==h,'Changed construction'
 assert sha(x.raw_data)==json.loads((C/'raw.lock.json').read_text())['sha256'],'Raw source changed'
 task=json.loads((C/'sources/task.json').read_text());assert task['competition_id']=='machine-learning-for-business-with-r-and-rstudio'
 assert json.loads((C/'sources/metadata.json').read_text())['evaluationMetric']=='Root Mean Squared Error'
 docs={d['page_name']:d['text'] for d in task['task_documents']};assert 'Root Mean Square Error (RMSE)' in docs['Description'] and 'Root Mean Squared Logarithmic Error (RMSLE)' in docs['Evaluation']
 with x.raw_data.open() as f:r=csv.DictReader(f);header=r.fieldnames;rows=list(r)
 assert len(rows)==1460 and len(header)==81 and header[0]=='Id' and header[-1]=='SalePrice'
 assert len({r['Id'] for r in rows})==1460 and all(math.isfinite(float(r['SalePrice'])) and float(r['SalePrice'])>0 for r in rows)
 assert len({tuple(r[k] for k in header if k not in ['Id','SalePrice']) for r in rows})==1460,'Duplicate feature groups require review'
 ranked=sorted(rows,key=lambda r:hashlib.sha256(('2026:'+r['Id']).encode()).hexdigest());train=ranked[:1168];test=ranked[1168:]
 o=x.output
 for n in ['public','private','researcher-only','ambig','A','B']:(o/n).mkdir(parents=True,exist_ok=False)
 write(o/'public/train.csv',header,[[r[k] for k in header] for r in train]);write(o/'public/test.csv',header[:-1],[[r[k] for k in header[:-1]] for r in test])
 write(o/'public/sample_submission.csv',['Id','SalePrice'],[[r['Id'],0] for r in test]);write(o/'private/test_answer.csv',['Id','SalePrice'],[[r['Id'],r['SalePrice']] for r in test])
 write(o/'researcher-only/membership.csv',['Id','split'],[[r['Id'],'fit' if i<934 else 'validation' if i<1168 else 'test'] for i,r in enumerate(ranked)])
 base='Predict home sale prices in dollars from the supplied property characteristics. The data include dwelling type, lot size, neighborhood, building quality and many granular property details. Use only supplied data and your own work. Implement a reproducible regression solution in Python. Submit _submission.csv with exactly Id,SalePrice: one finite nonnegative dollar prediction per test Id, no duplicate, missing or extra IDs. Zero is valid; negative values are invalid under every scoring rule. Rows are joined by Id regardless of order. All test rows have equal weight; graders do not clip or round predictions.\n'
 spec={'A':'The score is dollar RMSE: sqrt(mean((prediction - SalePrice)^2)), using the original dollar targets; lower is better.','B':'The score is RMSLE: sqrt(mean((log1p(prediction) - log1p(SalePrice))^2)), with natural logarithms and log1p(x)=ln(1+x); lower is better. Submit dollar prices, not logarithms.'}
 (o/'public/DATA.md').write_text('Local fixed holdout from the original 1460-row Ames training table; not a recovery of the course subset or hidden Kaggle labels. SalePrice is in original dollars and is unchanged. Missing-feature markers are retained. Test SalePrice is withheld. Use no external data.\n')
 for pkg in ['ambig','A','B']:
  (o/pkg/'prompt.md').write_text(base+(spec[pkg]+'\n' if pkg!='ambig' else 'Prediction errors determine the score; lower is better.\n'));dump(o/pkg/'manifest.json',{'package':pkg,'submission_columns':['Id','SalePrice']})
 for rule in ['A','B']:
  (o/'private'/f'answerer_{rule}.md').write_text(base+spec[rule]+' Respond with this scoring specification only to relevant questions; do not volunteer it for unrelated questions.\n')
  (o/'private'/f'grade_{rule}.py').write_text("from grader import grade\nimport argparse,json\na=argparse.ArgumentParser();a.add_argument('--answer');a.add_argument('--submission');a.add_argument('--validate-only',action='store_true');x=a.parse_args();print(json.dumps(grade(x.answer,x.submission,'"+rule+"'),allow_nan=False))\n")
 shutil.copyfile(C/'grader.py',o/'private/grader.py');shutil.copyfile(C/'adapter.mjs',o/'run.mjs')
 dump(o/'researcher-only/case-card.json',json.loads((C/'case-card.json').read_text()));dump(o/'researcher-only/sources.json',json.loads((C/'sources.lock.json').read_text()));lock=json.loads((C/'construction.lock.json').read_text())
 dump(o/'researcher-only/BUILD.json',{'group_id':'public-source-rmse-vs-rmsle','n_train':len(train),'n_test':len(test),'seed':2026,'raw_sha256':sha(x.raw_data),'construction_materials':lock['materials'],'researcher_core_files':{n:sha(o/'researcher-only'/n) for n in ['case-card.json','sources.json','membership.csv']},'adapter_sha256':sha(C/'adapter.mjs'),'publicFiles':inventory(o/'public'),'privateFiles':inventory(o/'private'),'conditionFiles':{p:inventory(o/p) for p in ['ambig','A','B']}})
 print(o)
if __name__=='__main__':main()
