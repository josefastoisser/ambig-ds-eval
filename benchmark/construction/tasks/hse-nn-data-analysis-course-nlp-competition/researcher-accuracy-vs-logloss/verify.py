import csv,json,math,subprocess,sys
from pathlib import Path
import pyarrow.parquet as pq
from prepare import HERE,RAW,norm,sha
from grader import score,EPS
P=__import__('pathlib').Path(__import__('sys').argv[1]).resolve() if len(__import__('sys').argv)>1 else HERE/'packages-run-ready-20261103-v2';OUT=HERE/'verification-ready-20261103-v2';OUT.mkdir(exist_ok=True)
def read(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def main():
 raw={}
 for split in ['train','validation']:
  for r in pq.read_table(RAW/(split+'.parquet')).to_pylist():raw[split+':'+str(r['idx'])]=r
 questions={};ids=set();reference={r['test_id']:r['is_duplicate'] for r in read(P/'private/test_answer.csv')}
 for split in ['train','validation','test']:
  for r in read(P/'public'/f'{split}.csv'):
   k=r['test_id'];assert k not in ids;ids.add(k);original=raw[k]
   for q in ['question1','question2']:
    assert r[q]==original[q];n=norm(r[q]);assert questions.setdefault(n,split)==split,'Question leaks across splits'
   assert int(r.get('is_duplicate',reference.get(k)))==original['label']
 assert ids==set(raw)
 # Independent analytical boundary checks, not dataset consequence witnesses.
 answer=OUT/'reference.csv';prediction=OUT/'prediction.csv'
 answer.write_text('test_id,is_duplicate\na,0\nb,1\n');prediction.write_text('test_id,is_duplicate\na,0.5\nb,0.5\n')
 assert score(prediction,answer,'A')['rawScore']==.5
 assert math.isclose(score(prediction,answer,'B')['rawScore'],math.log(2),rel_tol=1e-15)
 prediction.write_text('test_id,is_duplicate\na,1\nb,0\n');expected=(-math.log1p(-(1-EPS))-math.log(EPS))/2
 assert score(prediction,answer,'A')['rawScore']==0
 assert score(prediction,answer,'B')['rawScore']==expected
 for body in ['a,nan\nb,1\n','a,1.1\nb,0\n','a,-.1\nb,1\n','a,.2\na,.3\n','a,.2\n','a,.2\nb,.7\nc,.1\n']:
  prediction.write_text('test_id,is_duplicate\n'+body)
  for rule in ['A','B']:assert score(prediction,answer,rule)['rawScore'] is None
 prediction.write_text('test_id,is_duplicate\nb,1\na,0\n');assert score(prediction,answer,'A')['rawScore']==1
 rebuilt=HERE/('verification-ready-rebuild-'+str(__import__('time').time_ns()));subprocess.run([sys.executable,str(HERE/'prepare.py'),'--output',str(rebuilt)],check=True,stdout=subprocess.DEVNULL)
 def inv(p):return {str(f.relative_to(p)):sha(f) for f in p.rglob('*') if f.is_file()}
 assert inv(rebuilt)==inv(P)
 (OUT/'checks.json').write_text(json.dumps({'raw_text_labels_preserved':True,'both_files_all_rows_used':len(ids),'no_normalized_question_overlap_between_new_splits':True,'rebuild_identical':True,'threshold_tie_and_clipping_endpoints_checked':True,'invalid_outputs_rejected':True,'row_reordering_accepted':True,'paid_runs':0},indent=2));print('Preparation and grader QC passed')
if __name__=='__main__':main()
