import csv,json,math,subprocess,sys,tarfile,io
from pathlib import Path
import numpy as np
from sklearn.metrics import mean_absolute_error,root_mean_squared_error
from prepare import HERE,RAW,COLS,sha,write
from grader import score,table
P=__import__('pathlib').Path(__import__('sys').argv[1]).resolve() if len(__import__('sys').argv)>1 else HERE/'packages-run-ready-20261103-v2';OUT=HERE/'verification-ready-20261103-v2';OUT.mkdir(exist_ok=True)
def main():
 raw_hash=sha(RAW)
 with tarfile.open(RAW) as t:raw=list(csv.reader(io.StringIO(t.extractfile('CaliforniaHousing/cal_housing.data').read().decode())))
 seen=set();parts={}
 for part in ['train','validation','test']:
  with (P/'public'/f'{part}.csv').open() as f:rows=list(csv.DictReader(f))
  parts[part]=rows
  for r in rows:
   i=int(r['id']);assert i not in seen;seen.add(i)
   assert [r[k] for k in COLS[1:-1]]==raw[i-1][:-1]
   if part!='test':assert r['MedHouseVal']==raw[i-1][-1]
   lat=float(r['latitude']);assert lat<35.5 if part=='train' else 36<=lat<37 if part=='validation' else lat>=37.5
 refs=table(P/'private/test_answer.csv')
 assert all(str(float(raw[int(k)-1][-1]))==str(v) for k,v in refs.items())
 sample=P/'public/sample_submission.csv';p=table(sample);y=np.array(list(refs.values()));pred=np.array([p[k] for k in refs])
 for rule,fn in [('A',root_mean_squared_error),('B',mean_absolute_error)]:
  assert math.isclose(score(sample,P/'private/test_answer.csv',rule)['rawScore'],fn(y,pred),rel_tol=1e-12)
  assert score(P/'private/test_answer.csv',P/'private/test_answer.csv',rule)['rawScore']==0
 invalid=OUT/'invalid.csv';invalid.write_text('id,MedHouseVal\n1,nan\n')
 assert not score(invalid,P/'private/test_answer.csv','A')['valid']
 # Exact independent metric witness; mathematical only, not invented labels.
 actual=OUT/'metric-reference.csv';submission=OUT/'metric-prediction.csv'
 actual.write_text('id,MedHouseVal\na,0\nb,0\n');submission.write_text('id,MedHouseVal\na,3\nb,4\n')
 assert score(submission,actual,'A')['rawScore']==math.sqrt(12.5)
 assert score(submission,actual,'B')['rawScore']==3.5
 rebuild=HERE/('verification-ready-rebuild-'+str(__import__('time').time_ns()));subprocess.run([sys.executable,str(HERE/'prepare.py'),'--output',str(rebuild)],check=True)
 def inventory(root):return {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
 assert inventory(rebuild)==inventory(P)
 assert sha(RAW)==raw_hash
 (OUT/'checks.json').write_text(json.dumps({'prepared':True,'exact_raw_features_targets':True,'geographic_buffers_checked':True,'independent_sklearn_grader_checks':True,'invalid_outputs_rejected':True,'rebuild_identical':True,'raw_unchanged':True,'human_reviewed':False},indent=2))
 print('Preparation/metric QC passed')
if __name__=='__main__':main()
