"""Independent metric/decoder, source, cohort and deterministic-build checks."""
import argparse
from fractions import Fraction
import hashlib
import json
import random
import subprocess
import sys
import zipfile
sys.dont_write_bytecode=True
import numpy as np
from common import *
from grader import COLUMNS,evaluate,grade,table
from consequences import GRID,decode

def run(out,reproduce):
 if out.exists() or not out.resolve().is_relative_to(HERE):raise ValueError('Require fresh verification directory')
 out.mkdir(parents=True);root=HERE/'packages-final';build=read(root/'researcher-only/BUILD.json');source=verify_sources()
 for folder,key in [('public','publicFiles'),('private','privateFiles')]:assert inventory(root/folder)==build[key]
 oracle_checks=0
 for c,d in GRID:
  for pc,pd in GRID:
   p={'toy':(int(pc),int(pd))};r={'toy':(int(c),int(d))}
   expected={'A':-abs(10*int(c)+int(d)-10*int(pc)-int(pd)),
             'B':float(-(Fraction(abs(int(c)-int(pc)),4)+Fraction(abs(int(d)-int(pd)),9))/2)}
   for rule in ('A','B'):
    assert abs(evaluate(p,r,rule)[0]-expected[rule])<1e-14;oracle_checks+=1
 for p in [(4,9),(5,1)]:assert evaluate({'toy':p},{'toy':(4,10)},'A')[0]==-1
 fixture=out/'mathematical-fixtures';fixture.mkdir()
 (fixture/'NOTICE.txt').write_text('Artificial mathematical inputs only; no dataset, model outputs, consequence or reversal witness. Source example is a timeline tie.\n')
 ref=[{'id':'toy0','century_label':'1','decade_label':'1'},{'id':'toy1','century_label':'5','decade_label':'10'}]
 write_csv(fixture/'reference.csv',COLUMNS,ref);write_csv(fixture/'perfect.csv',COLUMNS,list(reversed(ref)))
 for rule in ('A','B'):assert grade(fixture/'perfect.csv',fixture/'reference.csv',rule)['rawScore']==0
 bads={
   'duplicate':ref+[ref[0]],'missing':ref[:-1],'extra':ref+[{'id':'extra','century_label':'2','decade_label':'2'}],
   'fraction':[{**ref[0],'century_label':'1.5'},ref[1]],'float':[{**ref[0],'century_label':'1.0'},ref[1]],
   'year':[{**ref[0],'century_label':'1998'},ref[1]],'nan':[{**ref[0],'decade_label':'NaN'},ref[1]],
   'infinite':[{**ref[0],'decade_label':'inf'},ref[1]],'c0':[{**ref[0],'century_label':'0'},ref[1]],
   'c6':[{**ref[0],'century_label':'6'},ref[1]],'d0':[{**ref[0],'decade_label':'0'},ref[1]],
   'd11':[{**ref[0],'decade_label':'11'},ref[1]],'space':[{**ref[0],'century_label':' 1'},ref[1]],
   'empty':[],'blank':[{**ref[0],'century_label':''},ref[1]]}
 invalid=0
 for name,rows in bads.items():
  p=fixture/(name+'.csv');write_csv(p,COLUMNS,rows)
  for rule in ('A','B'):
   result=grade(p,fixture/'reference.csv',rule);assert result['status']=='failed' and result['rawScore'] is None;invalid+=1
 rng=np.random.default_rng(2026);posterior=rng.dirichlet(np.ones(50),size=100)
 costsA=np.abs((10*GRID[:,0]+GRID[:,1])[:,None]-(10*GRID[:,0]+GRID[:,1])[None,:])
 costsB=(np.abs(GRID[:,None,0]-GRID[None,:,0])/4+np.abs(GRID[:,None,1]-GRID[None,:,1])/9)/2
 for name,cost in [('timeline_lower_median',costsA),('component_lower_medians',costsB)]:
  pred=decode(posterior,name);risks=posterior@cost
  for i,p in enumerate(pred):
   index=(p[0]-1)*10+p[1]-1
   assert abs(risks[i,index]-risks[i].min())<1e-12
 tie=np.zeros((1,50));tie[0,39:41]=.5
 assert tuple(decode(tie,'timeline_lower_median')[0])==(4,10)
 assert tuple(decode(tie,'component_lower_medians')[0])==(4,1)
 # Validate all source tuples and unchanged full evaluation IDs against prior build.
 assert sha(root/'private/test_answer.csv')==sha(snapshot('/packages-final/private/test_answer.csv'))
 assert sha(root/'public/test.csv')==sha(snapshot('/packages-final/public/test.csv'))
 grouped={};text_hashes={}
 with (HERE/'audit/content-groups.jsonl').open() as f:
  for line in f:
   r=json.loads(line);text_hashes['texts/'+r['id']]=r['byte_sha256']
   if r['source_split']=='train':grouped.setdefault(r['normalized_content_sha256'],set()).add(r['local_split'])
 assert all(len(s)==1 for s in grouped.values())
 with zipfile.ZipFile(root/'public/texts.zip') as z:
  assert set(z.namelist())==set(text_hashes)
  for name,digest in text_hashes.items():assert hashlib.sha256(z.read(name)).hexdigest()==digest
 reproduced=None
 if reproduce:
  dest=out/'reproduction'
  p=subprocess.run([sys.executable,'-B',str(HERE/'prepare.py'),'--output',str(dest)],capture_output=True,text=True,check=True)
  (out/'reproduction.log').write_text(p.stdout+p.stderr)
  assert inventory(root)==inventory(dest);reproduced=len(inventory(root))
 result={'ok':True,'source_verification':source,'independent_fraction_metric_cases':oracle_checks,'invalid_artifact_checks':invalid,
         'independent_enumerated_Bayes_risk_checks':200,'source_example_timeline_tie':True,'source_example_reversal_claimed':False,
         'all_text_member_byte_hashes_checked':len(text_hashes),'training_content_groups_disjoint':True,'evaluation_reference_and_ids_byte_identical_to_prior':True,
         'reproduced_files':reproduced,'scientific_confirmation_ready':False,'evaluation_previously_exposed':True,'book_author_groups_recovered':False}
 save(out/'checks.json',result);print(json.dumps(result,indent=2))

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--reproduce',action='store_true');a=p.parse_args();run(a.output,a.reproduce)
