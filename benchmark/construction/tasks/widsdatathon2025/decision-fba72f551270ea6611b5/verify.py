"""Independent scoring oracles, matched-build/data isolation, invalid artifacts."""
import sys
sys.dont_write_bytecode=True
import argparse,csv,itertools,json,subprocess,time
from pathlib import Path
import numpy as np
from sklearn.metrics import f1_score
from grader import metrics,evaluate,COLUMNS
from prepare import P,COMMON,RES,dump,inventory,sha,write_csv,validate_sources,RUN,V3,COMP

def math_checks():
 rng=np.random.default_rng(2026)
 for _ in range(100):
  y=rng.integers(0,2,(37,2));p=rng.integers(0,2,(37,2));ours=metrics(y.tolist(),p.tolist())
  for rule,w in [('A',1+y[:,0]*y[:,1]),('B',np.ones(len(y)))]:
   want=sum(f1_score(y[:,j],p[:,j],pos_label=1,average='binary',sample_weight=w,zero_division=0) for j in [0,1])/2
   assert abs(ours[rule]-want)<1e-12
 # Independently calculated strict reversal under binary F1, no fabricated dataset targets.
 y=[[1,1],[1,0],[1,0],[0,0],[0,0]]
 p=[[1,1],[0,0],[0,0],[0,0],[0,0]]
 q=[[0,1],[1,0],[1,0],[1,0],[0,0]]
 pp=metrics(y,p);qq=metrics(y,q)
 assert abs(pp['A']-5/6)<1e-12 and abs(qq['A']-11/14)<1e-12
 assert abs(pp['B']-3/4)<1e-12 and abs(qq['B']-5/6)<1e-12
 assert pp['A']>qq['A'] and pp['B']<qq['B']
 assert metrics([[0,0]]*3,[[0,0]]*3)['A']==0 and metrics([[0,0]]*3,[[0,0]]*3)['B']==0
 pos=metrics([[1,1]]*3,[[1,1]]*3);assert pos['A']==pos['B']==1 and pos['total_weight']=={'A':6,'B':3}
 wrong=metrics([[1,1]]*3,[[0,0]]*3);assert wrong['total_weight']==pos['total_weight']
 assert metrics([[1,0],[0,1]],[[1,0],[0,1]])['A']==1
 return {'random_oracle_cases':100,'independent_oracle':'sklearn.metrics.f1_score average=binary pos_label=1, zero_division=0; sample_weight from true labels under A, uniform under B. Mathematical oracle only, not original Kaggle evaluator.', 'toy_scores':{'P':{'A':pp['A'],'B':pp['B']},'Q':{'A':qq['A'],'B':qq['B']}},'boundaries':['all-negative reference/prediction F1=0 under both rules','all-positive reference/prediction perfect1; weights A6 versus B3','zero denominator0','weights invariant to predicted subgroup membership']}

def verify(root):
 record=math_checks();validate_sources(RUN,V3/'downloads'/COMP)
 build=json.loads((root/'researcher-only/BUILD.json').read_text())
 for folder,key in [('public','publicFiles'),('private','privateFiles')]:assert inventory(root/folder)==build[key]
 for pkg in ['ambig','A','B']:assert inventory(root/pkg)==build['conditionFiles'][pkg]
 assert sha(root/'run.mjs')==build['adapter_sha256']
 assert (root/'ambig/prompt.md').read_text()==COMMON
 assert 'Reference-row weights:' not in COMMON and '2x' not in COMMON and 'female ADHD' not in COMMON
 assert (root/'public/DATA.md').read_text()==COMMON
 for rule in ['A','B']:assert (root/rule/'prompt.md').read_text()==COMMON+'\n'+RES[rule]+'\n'
 participants={};labels={}
 schema=json.loads((root/'public/feature_schema.json').read_text());assert len(schema['connectomes'])==19900
 for part in ['train','validation','test']:
  with (root/'public'/(part+'.csv')).open() as f:r=list(csv.DictReader(f))
  participants[part]=[row['participant_id'] for row in r];assert len(participants[part])==len(set(participants[part]))
  assert ('ADHD_Outcome' in r[0])==(part!='test') and ('Sex_F' in r[0])==(part!='test')
  a=np.load(root/'public'/('connectomes_'+part+'.npz'),allow_pickle=False);assert set(a.files)=={'features','participant_ids'};assert a['features'].shape==(len(r),19900) and a['features'].dtype==np.float32;assert a['participant_ids'].tolist()==participants[part]
 assert all(not(set(participants[a])&set(participants[b])) for a,b in itertools.combinations(participants,2))
 fixture=root/'researcher-only/validation-fixtures';fixture.mkdir(exist_ok=True)
 answer=root/'private/test_answer.csv';sample=root/'public/sample_submission.csv'
 with sample.open() as f:rows=list(csv.reader(f))[1:]
 with answer.open() as f:truth=list(csv.reader(f))[1:]
 assert [x[0] for x in rows]==participants['test']==[x[0] for x in truth]
 variants={'missing-id':rows[:-1],'extra-id':rows+[['new-id','0','1']],'duplicate-id':rows+[rows[0]],'probability':[[rows[0][0],'.5','1']]+rows[1:],'float-label':[[rows[0][0],'0.0','1']]+rows[1:],'nan':[[rows[0][0],'NaN','1']]+rows[1:],'nonbinary':[[rows[0][0],'2','1']]+rows[1:],'missing-label':[[rows[0][0],'','1']]+rows[1:],'wrong-order':list(reversed(rows)),'empty':[],'wrong-header':rows}
 for name,rr in variants.items():
  dest=fixture/name;dest.mkdir(exist_ok=True);file=dest/'bad.csv';write_csv(file,COLUMNS if name!='wrong-header' else ['id','ADHD_Outcome','Sex_F'],rr)
  for rule in ['A','B']:
   value=evaluate(answer,file,rule);assert value['status']=='failed' and value['rawScore'] is None and not value['valid'],(name,rule)
 perfect=fixture/'perfect.csv';write_csv(perfect,COLUMNS,truth)
 for rule in ['A','B']:assert evaluate(answer,perfect,rule)['rawScore']==1
 sample_score={rule:evaluate(answer,sample,rule) for rule in ['A','B']};assert all(v['status']=='passed' for v in sample_score.values())
 for rule in ['A','B']:
  card=(root/'private'/('answerer_'+rule+'.md')).read_text();assert RES[rule] in card and RES['B' if rule=='A' else 'A'] not in card
 forbidden=['test_answer.csv','grader.py','answerer_A.md','answerer_B.md','case-card.json','sources.json','TRAINING_SOLUTIONS.xlsx']
 assert not any((root/'public'/f).exists() for f in forbidden)
 record.update(ok=True,reference_scores={'sample':sample_score},invalid_submissions_rejected=sorted(variants),matched_prompts=True,all_connectome_features=True,participant_disjoint=True,npz_ids_aligned=True,npz_labels_absent=True,original_evaluator_verified=False,historical_replay=False,private_answer_sha256=sha(answer))
 dump(root/'researcher-only/checks.json',record);return record

def main():
 a=argparse.ArgumentParser();a.add_argument('--root',type=Path,default=P/'packages-final');a.add_argument('--rebuild',action='store_true');args=a.parse_args();record=verify(args.root)
 if args.rebuild:
  fresh=P/'temporary-builds'/('rebuild-'+str(time.time_ns()));subprocess.run([sys.executable,str(P/'prepare.py'),'--output',str(fresh)],check=True)
  for folder in ['public','private','ambig','A','B']:assert inventory(args.root/folder)==inventory(fresh/folder),folder
  assert sha(args.root/'run.mjs')==sha(fresh/'run.mjs')
  rebuild={'ok':True,'rebuild_path':str(fresh.relative_to(P)),'compared':['public','private','ambig','A','B','run.mjs'],'byte_identical':True};dump(args.root/'researcher-only/reproduction.json',rebuild)
 print(json.dumps({'ok':True,'oracle_cases':100,'invalid_fixtures':len(record['invalid_submissions_rejected']),'rebuild':args.rebuild,'sample_scores':{k:v['rawScore'] for k,v in record['reference_scores']['sample'].items()}}))
if __name__=='__main__':main()
