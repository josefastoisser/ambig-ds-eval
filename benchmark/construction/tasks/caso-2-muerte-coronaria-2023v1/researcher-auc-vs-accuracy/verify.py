import csv,json,subprocess,sys,math
from collections import Counter
from pathlib import Path
from sklearn.metrics import roc_auc_score,accuracy_score
from prepare import HERE,RAW,FEATURES,readraw,sha,js,write
from grader import table,score
P=__import__('pathlib').Path(__import__('sys').argv[1]).resolve() if len(__import__('sys').argv)>1 else HERE/'packages-run-ready-20261103-v2';OUT=HERE/'verification-ready-20261103-v2';OUT.mkdir(exist_ok=True)
def read(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def main():
 before=sha(RAW);raw={r['id']:r for r in readraw(RAW)};ids=set();ref=table(P/'private/test_answer.csv');counts={}
 for part in ['train','validation','test']:
  rows=read(P/'public'/f'{part}.csv');counts[part]=dict(Counter(r.get('chd',str(ref.get(r['id']))) for r in rows))
  for r in rows:
   assert r['id'] not in ids;ids.add(r['id']);rr=raw[r['id']]
   assert all(r[k]==rr[k] for k in FEATURES)
   assert r.get('chd',str(ref.get(r['id'])))==rr['chd']
 assert ids==raw.keys()
 assert counts=={'train':{'0':181,'1':96},'validation':{'0':60,'1':32},'test':{'0':61,'1':32}}
 for rule in ['A','B']:assert score(P/'private/test_answer.csv',P/'private/test_answer.csv',rule)['rawScore']==1
 sample=P/'public/sample_submission.csv';assert score(sample,P/'private/test_answer.csv','A')['rawScore']==.5;assert score(sample,P/'private/test_answer.csv','B')['rawScore']==61/93
 # Independent pairwise positive-negative ordering, using actual heldout labels.
 p=table(sample);pos=[k for k in ref if ref[k]];neg=[k for k in ref if not ref[k]]
 pairwise=sum((p[i]>p[j])+.5*(p[i]==p[j]) for i in pos for j in neg)/(len(pos)*len(neg));assert pairwise==.5
 for rule,fn in [('A',roc_auc_score),('B',accuracy_score)]:assert score(sample,P/'private/test_answer.csv',rule)['rawScore']==fn(list(ref.values()),[p[k] for k in ref])
 bad=OUT/'invalid.csv'
 for body in ['1,.5\n','1,0.0\n','1,True\n','1,nan\n','1,2\n','1,-1\n','1,0\n1,1\n','1,0\n']:
  bad.write_text('id,Predicted\n'+body)
  for rule in ['A','B']:assert score(bad,P/'private/test_answer.csv',rule)['rawScore'] is None
 one=OUT/'one-class-reference.csv';one.write_text('id,Predicted\na,0\nb,0\n');assert score(one,one,'A')['rawScore'] is None
 # Exact reversal/correctness witnesses are mathematical, not dataset labels.
 answer=OUT/'metric-reference.csv';pred=OUT/'metric-prediction.csv';answer.write_text('id,Predicted\na,0\nb,0\nc,1\n');pred.write_text('id,Predicted\na,0\nb,1\nc,1\n')
 assert score(pred,answer,'A')['rawScore']==.75 and score(pred,answer,'B')['rawScore']==2/3
 reversed_file=OUT/'reordered.csv';write(reversed_file,['id','Predicted'],[{'id':k,'Predicted':str(ref[k])} for k in reversed(list(ref))]);assert score(reversed_file,P/'private/test_answer.csv','A')['rawScore']==1
 rebuilt=HERE/('verification-ready-rebuild-'+str(__import__('time').time_ns()));subprocess.run([sys.executable,str(HERE/'prepare.py'),'--output',str(rebuilt)],check=True)
 def inv(p):return {str(f.relative_to(p)):sha(f) for f in p.rglob('*') if f.is_file()}
 assert inv(rebuilt)==inv(P)
 wrong=subprocess.run([sys.executable,str(HERE/'prepare.py'),'--seed','42'],capture_output=True);assert wrong.returncode!=0
 assert sha(RAW)==before
 js(OUT/'checks.json',{'prepared':True,'all_raw_patients_features_targets_preserved':True,'stratification_counts':counts,'rebuild_identical':True,'strict_hard_outputs_checked':True,'constant_hard_auc_half':True,'independent_pairwise_and_sklearn_checks':True,'one_class_reference_auc_undefined_rejected':True,'row_reordering_accepted':True,'raw_unchanged':True,'human_reviewed':False,'paid_runs':0});print('Preparation and metric QC passed')
if __name__=='__main__':main()
