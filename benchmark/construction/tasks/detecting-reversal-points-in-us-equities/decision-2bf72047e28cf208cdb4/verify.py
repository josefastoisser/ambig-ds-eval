"""Package invariants, source round-trip and independent sklearn metric checks."""
import sys
sys.dont_write_bytecode=True
import json,csv,random,datetime
from pathlib import Path
import numpy as np
from sklearn.metrics import accuracy_score,f1_score
from data import load,split,NUMERIC
from prepare import P,V3,COMP,inventory,dump,sha
from grader import metrics,evaluate,read

def verify(root):
 build=json.loads((root/'researcher-only/BUILD.json').read_text());lock=json.loads((P/'construction.lock.json').read_text());assert build['construction_materials']==lock['materials']
 for name,h in lock['materials'].items():assert sha(P/name)==h
 for directory,key in [('public','publicFiles'),('private','privateFiles')]:assert inventory(root/directory)==build[key]
 for c in ['ambig','A','B']:assert inventory(root/c)==build['conditionFiles'][c]
 prompts={c:(root/c/'prompt.md').read_text() for c in ['ambig','A','B']};assert all(prompts[c].startswith(prompts['ambig']) for c in ['A','B'])
 from prepare import COMMON,RES
 assert prompts['ambig']==COMMON
 for c in ['A','B']:
  assert prompts[c]==COMMON+'\n'+RES[c]+'\n'
  assert (root/'private'/('answerer_'+c+'.md')).read_text()==COMMON+'\n'+RES[c]+'\nAnswer relevant evaluation questions using this specification; do not volunteer metric selection in unrelated answers.\n'
 assert (root/'public/DATA.md').read_text()==COMMON
 texts=list(prompts.values())+[(root/'private'/('answerer_'+c+'.md')).read_text() for c in ['A','B']]
 for text in texts:
  assert not any(term in text.lower() for term in ['researcher','reconstruction','leaderboard','historical','recovered','candidate primary','ask for clarification'])
 rows,X,N,names=load(V3/'downloads'/COMP/(COMP+'.zip'));membership,audit=split(rows);assert audit==json.loads((root/'researcher-only/data-audit.json').read_text());assert names==json.loads((root/'public/signal_feature_names.json').read_text())
 for s in ['train','validation','test']:
  idx=[i for i,v in enumerate(membership) if v==s]
  with (root/'public'/(s+'.csv')).open() as f:rr=list(csv.DictReader(f))
  assert [r['id'] for r in rr]==[rows[i]['id'] for i in idx]
  assert np.array_equal(np.load(root/'public'/('signals_'+s+'.npz'),allow_pickle=False)['signals'],X[idx])
  assert np.array_equal(np.array([[float(r[c]) for c in NUMERIC] for r in rr]),N[idx])
  for r,i in zip(rr,idx):
   assert (r['ticker_id'],r['t'])==(rows[i]['ticker_id'],rows[i]['t'])
   if s!='test':assert r['class_label']==rows[i]['class_label']
   else:assert 'class_label' not in r
 actual=read(root/'private/test_answer.csv');assert actual==[[r['id'],r['class_label']] for r,s in zip(rows,membership) if s=='test']
 # All dates and all tickers at each date stay on one side; purge is label-independent.
 for a,b in [('train','validation'),('validation','test')]:
  hi=max(r['t'] for r,s in zip(rows,membership) if s==a);lo=min(r['t'] for r,s in zip(rows,membership) if s==b);assert (datetime.date.fromisoformat(lo)-datetime.date.fromisoformat(hi)).days>30
 rng=random.Random(2026)
 for n in [1,3,10,100,539]:
  for _ in range(20):
   y=rng.choices(['H','L','None'],k=n);p=rng.choices(['H','L','None'],k=n);m=metrics(y,p);assert abs(m['A']-accuracy_score(y,p))<1e-14;assert abs(m['B']-f1_score(y,p,average='macro',labels=['H','L','None'],zero_division=0))<1e-14;assert abs(m['A']-f1_score(y,p,average='micro',labels=['H','L','None'],zero_division=0))<1e-14
 assert metrics(['None'],['None'])['B']==1/3
 toy_y=['None']*8+['H','L'];toy_p=['None']*10;toy_q=['None']*4+['H','H','L','L','H','L'];toy={'P':metrics(toy_y,toy_p),'Q':metrics(toy_y,toy_q)};assert toy['P']['A']>toy['Q']['A'] and toy['P']['B']<toy['Q']['B']
 sample=root/'public/sample_submission.csv';ref={r:evaluate(root/'private/test_answer.csv',sample,r) for r in ['A','B']};assert all(v['valid'] for v in ref.values());truth=[v[1] for v in actual];pred=['None']*len(truth);assert abs(ref['A']['rawScore']-accuracy_score(truth,pred))<1e-14 and abs(ref['B']['rawScore']-f1_score(truth,pred,average='macro',labels=['H','L','None'],zero_division=0))<1e-14
 text=sample.read_text();lines=text.splitlines();bad={'wrong_header':text.replace('class_label','other'),'missing_row':'\n'.join(lines[:-1])+'\n','extra_row':text+lines[-1]+'\n','duplicate_id':'\n'.join([*lines[:2],lines[1],*lines[3:]])+'\n','wrong_order':'\n'.join([lines[0],lines[2],lines[1],*lines[3:]])+'\n','N_alias':text.replace('None','N'),'empty_label':text.replace('None',''),'NaN_label':text.replace('None','NaN')}
 for name,value in bad.items():
  file=root/'researcher-only/validation-fixtures'/name/'bad.csv';file.parent.mkdir(parents=True,exist_ok=True);file.write_text(value)
  for r in ['A','B']:
   v=evaluate(root/'private/test_answer.csv',file,r);assert not v['valid'] and v['rawScore'] is None
 result={'ok':True,'full_source_feature_and_label_roundtrip':True,'automatic_na_conversion':False,'genuine_H_and_L_in_every_split':True,'global_temporal_separation_over_30_days':True,'frozen_construction':True,'matching_prompts':True,'independent_sklearn_oracles':100,'micro_f1_equals_accuracy':True,'one_canonical_case_only':True,'toy_mathematical_only':toy,'reference_scores':{'sample':ref},'invalid_submissions_rejected':list(bad),'counts':audit['counts'],'class_counts':audit['class_counts'],'human_reviewed':False,'agent_runs':0}
 dump(root/'researcher-only/checks.json',result);print(json.dumps({k:v for k,v in result.items() if k not in ['toy_mathematical_only','reference_scores']}))
if __name__=='__main__':verify(Path(sys.argv[1]) if len(sys.argv)>1 else P/'packages-final')
