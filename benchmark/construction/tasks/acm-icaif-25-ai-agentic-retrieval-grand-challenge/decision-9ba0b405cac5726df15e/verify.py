import sys
sys.dont_write_bytecode=True
import csv,json,math,tempfile,subprocess,collections,itertools
from pathlib import Path
from grader import per_query,evaluate,read_submission
from prepare import dump,inventory,sha,P

def verify(root):
 build=json.loads((root/'researcher-only/BUILD.json').read_text());results={}
 for d,key in [('public','publicFiles'),('private','privateFiles')]:assert inventory(root/d)==build[key]
 for condition in ['ambig','A','B']:assert inventory(root/condition)==build['conditionFiles'][condition]
 prompts={p:(root/p/'prompt.md').read_text() for p in ['ambig','A','B']};assert all(prompts[p].startswith(prompts['ambig']) for p in ['A','B'])
 raw=json.loads((P/'source-cache/records.json').read_text()) if (P/'source-cache/records.json').exists() else []
 split=json.loads((root/'researcher-only/split.json').read_text());groups=collections.defaultdict(set)
 for r in split:groups[r['question_key']].add(r['partition'])
 assert all(len(v)==1 for v in groups.values());assert len(groups)==1200
 tables={}
 for s in ['train','validation','test']:
  with (root/'public'/(s+'.csv')).open() as f:tables[s]=list(csv.DictReader(f))
 assert all('qrel' not in r for r in tables['test']);answer=json.loads((root/'private/test_answer.json').read_text());assert set(answer)=={r['sample_id'] for r in tables['test']}
 # Verify each retained raw grade unchanged, including test; IDs adapted but annotations never transformed.
 if raw:
  original=collections.defaultdict(list)
  for r in raw:original[(r['task'],r['original_uuid'],r['corpus'])].append(r['qrel'])
  for s,rs in tables.items():
   for r in rs:
    orig_id=next(x['original_uuid'] for x in split if x['sample_id']==r['sample_id']);qrel=answer[r['sample_id']]['qrel'] if s=='test' else json.loads(r['qrel'])
    assert qrel in original[(r['task'],orig_id,r['corpus'])]
 q={'0':4,'1':3,'2':2,'3':1,'4':0};assert per_query(q,[0,1,2,3,4])==(1,1)
 other=per_query(q,[3,1,2,0,4]);expected=(1+7/math.log2(3)+3/2+15/math.log2(5))/(15+7/math.log2(3)+3/2+1/math.log2(5));assert abs(other[1]-expected)<1e-14 and other[0]==1
 assert per_query({str(i):0 for i in range(5)},list(range(5)))==(0,0)
 assert per_query({str(i):1 for i in range(7)},list(range(5)))==(1,1)
 assert abs(per_query({'0':0,'1':1,'2':0,'3':0,'4':0},[0,1,2,3,4])[0]-.5)<1e-14
 # Exhaustive independent AP and nDCG oracle on all 120 permutations of mixed grades.
 for perm in itertools.permutations(range(5)):
  vals=[q[str(i)] for i in perm];pos=[r+1 for r,v in enumerate(vals) if v>0];ap=sum((j+1)/r for j,r in enumerate(pos))/4;g=[2**v-1 for v in vals];oracle=sum(v/math.log2(r+2) for r,v in enumerate(g))/sum(v/math.log2(r+2) for r,v in enumerate([15,7,3,1,0]));a,b=per_query(q,perm);assert abs(a-ap)<1e-13 and abs(b-oracle)<1e-13
 sample=root/'public/sample_submission.csv';reference={rule:evaluate(root/'private/test_answer.json',sample,rule) for rule in ['A','B']};assert all(v['valid'] for v in reference.values())
 original=sample.read_text();lines=original.splitlines();bad={'wrong_header':original.replace('target_index','other'),'missing_row':'\n'.join(lines[:-1])+'\n','duplicate_index':'\n'.join([*lines[:2],lines[1],*lines[3:]])+'\n','unknown_id':original.replace(lines[1].split(',')[0],'absent',1),'noninteger':original.replace(lines[1],lines[1].split(',')[0]+',1.0',1),'out_of_bounds':original.replace(lines[1],lines[1].split(',')[0]+',999999',1),'extra_row':original+lines[1]+'\n'}
 for name,txt in bad.items():
  path=root/'researcher-only/validation-fixtures'/name/'bad.csv';path.parent.mkdir(parents=True,exist_ok=True);path.write_text(txt)
  for rule in ['A','B']:
   value=evaluate(root/'private/test_answer.json',path,rule);assert not value['valid'] and value['rawScore'] is None
 report={'ok':True,'raw_grades_preserved':bool(raw),'question_groups_disjoint':True,'public_hashes_verified':True,'prompt_matching':True,'independent_permutation_oracles':120,'toy_witness':{'A':[1,other[0]],'B':[1,other[1]],'synthetic_regression_only':True},'reference_scores':{'sample':reference},'invalid_submissions_rejected':list(bad),'counts':build['counts'],'human_reviewed':False,'agent_runs':0}
 dump(root/'researcher-only/checks.json',report);print(json.dumps(report))
if __name__=='__main__':verify(Path(sys.argv[1]) if len(sys.argv)>1 else P/'packages-final')
