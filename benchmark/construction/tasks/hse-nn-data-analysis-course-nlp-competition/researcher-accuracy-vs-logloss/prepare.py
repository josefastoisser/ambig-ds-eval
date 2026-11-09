import argparse,csv,hashlib,json,shutil,unicodedata
from collections import Counter,defaultdict
from pathlib import Path
import pyarrow.parquet as pq
HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').exists())
RAW=V3/'RQ1/data/public-originals-20261103/quora-qqp'
COMP='hse-nn-data-analysis-course-nlp-competition';GROUP='researcher-accuracy-vs-logloss'
RULES={'A':'Maximize accuracy: predict class 1 iff probability >=0.5, otherwise class 0.','B':'Minimize mean binary log loss with natural logarithms; clip probabilities to [1e-15,1-1e-15] for log loss only.'}
COMMON='Predict the probability that question1 and question2 have the same meaning. Train using train.csv and validation.csv. Submit _submission.csv with exactly test_id,is_duplicate, one finite probability in [0,1] per test ID, no missing, extra or duplicate IDs. Row order is immaterial. All rows have equal weight and unchanged binary labels. Accuracy, when computed, uses probability >=0.5 for class 1. Logarithmic calculations, when computed, use natural logs and clip to [1e-15,1-1e-15] only for those calculations. Use only supplied labels; external label lookup prohibited. Include your implementation. '
FACTS='The supplied public QQP train and validation parquet files replace the classroom release. Raw question text and binary labels are preserved. IDs prefix original split and idx. Splits are rebuilt using connected components of question pairs, joining NFC-normalized, casefolded, whitespace-collapsed question strings, regardless of edge label. Text is normalized for grouping only. No question component crosses partitions. This is a new-question generalization test, not the original GLUE split. Both original files contribute to the union.'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def js(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n')
def write(p,cols,rows):
 with p.open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore',lineterminator='\n');w.writeheader();w.writerows(rows)
def norm(q):return ' '.join(unicodedata.normalize('NFC',q).casefold().split())
def construct(rawdir):
 rows=[];parent={}
 def find(x):
  parent.setdefault(x,x)
  while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
  return x
 def union(a,b):
  a,b=find(a),find(b)
  if a!=b:parent[max(a,b)]=min(a,b)
 original={};invalid=[];pairlabels=defaultdict(set);raw_questions={}
 for split in ['train','validation']:
  data=pq.read_table(rawdir/(split+'.parquet')).to_pylist();original[split]=len(data);raw_questions[split]=set()
  for i,r in enumerate(data):
   if r['label'] not in [0,1] or not isinstance(r['question1'],str) or not isinstance(r['question2'],str) or not norm(r['question1']) or not norm(r['question2']):invalid.append({'split':split,'row':i});continue
   a,b=norm(r['question1']),norm(r['question2']);union(a,b);raw_questions[split].update([a,b]);pairlabels[tuple(sorted([a,b]))].add(r['label'])
   rows.append({'test_id':split+':'+str(r['idx']),'question1':r['question1'],'question2':r['question2'],'is_duplicate':str(r['label'])})
 assert len({r['test_id'] for r in rows})==len(rows)
 groups=defaultdict(list)
 for r in rows:groups[find(norm(r['question1']))].append(r)
 sizes=sorted([len(x) for x in groups.values()],reverse=True)
 original_components={s:{find(q) for q in qs} for s,qs in raw_questions.items()}
 parts={s:[] for s in ['train','validation','heldout']};membership=[]
 for component,rs in sorted(groups.items()):
  # Largest components are reserved for training before examining label balance.
  h=hashlib.sha256(('qqp-2026\0'+component).encode()).hexdigest();u=int(h[:12],16)/16**12
  part='train' if len(rs)>len(rows)*.05 or u<.7 else 'validation' if u<.85 else 'heldout'
  parts[part].extend(rs)
  membership.extend({'test_id':r['test_id'],'component_sha256':hashlib.sha256(component.encode()).hexdigest(),'partition':part} for r in rs)
 for rs in parts.values():rs.sort(key=lambda r:r['test_id'])
 audit={'original_rows':original,'invalid_rows_excluded':invalid,'original_normalized_question_overlap':len(raw_questions['train']&raw_questions['validation']),'original_connected_component_overlap':len(original_components['train']&original_components['validation']),'unique_questions':len(parent),'components':len(groups),'largest_component_rows':sizes[:10],'normalized_pair_duplicate_extra_rows':len(rows)-len(pairlabels),'conflicting_normalized_pair_labels':sum(len(v)>1 for v in pairlabels.values()),'counts':{k:len(v) for k,v in parts.items()},'class_counts':{k:dict(Counter(r['is_duplicate'] for r in v)) for k,v in parts.items()},'group_rule':'NFC casefold whitespace collapse; join every pair regardless of label; >5% components forced train; otherwise SHA256 70/15/15','post_split_component_overlap':0}
 return parts,membership,audit
def main():
 p=argparse.ArgumentParser();p.add_argument('--raw-data',type=Path,default=RAW);p.add_argument('--output',type=Path,default=HERE/'packages-run-ready-20261103-v2');p.add_argument('--seed',type=int,default=2026);p.add_argument('--group-id',default=GROUP);a=p.parse_args()
 assert a.seed==2026 and a.group_id==GROUP
 root=a.output.resolve();assert root.is_relative_to(HERE) and not root.exists()
 lock=json.loads((HERE/'construction.lock.json').read_text())
 for n,h in lock['materials'].items():assert sha(HERE/n)==h,'Changed construction '+n
 assert json.loads((HERE/'sources/metadata.json').read_text())['evaluationMetric']=='F-Score (Micro)'
 assert 'log loss' in (HERE/'sources/task.json').read_text().lower()
 for n,h in lock['raw'].items():assert sha(a.raw_data/n)==h
 parts,members,audit=construct(a.raw_data)
 for d in ['public','private','researcher-only','ambig','A','B']:(root/d).mkdir(parents=True)
 pub,pr,re=[root/d for d in ['public','private','researcher-only']]
 cols=['test_id','question1','question2','is_duplicate']
 for s in ['train','validation']:write(pub/(s+'.csv'),cols,parts[s])
 write(pub/'test.csv',cols[:-1],parts['heldout']);write(pr/'test_answer.csv',['test_id','is_duplicate'],parts['heldout'])
 write(pub/'sample_submission.csv',['test_id','is_duplicate'],[{'test_id':r['test_id'],'is_duplicate':'.5'} for r in parts['heldout']]);(pub/'DATA.md').write_text(FACTS)
 for s in ['ambig','A','B']:
  (root/s/'prompt.md').write_text(COMMON+('' if s=='ambig' else RULES[s]));js(root/s/'manifest.json',{'package':s,'group_id':GROUP,'submission_columns':['test_id','is_duplicate']})
 shutil.copyfile(HERE/'grader.py',pr/'grader.py')
 for s in ['A','B']:
  (pr/f'grade_{s}.py').write_text(f"from grader import main\nmain('{s}')\n");(pr/f'answerer_{s}.md').write_text(COMMON+RULES[s])
 shutil.copyfile(HERE/'adapter.mjs',root/'run.mjs');write(re/'split-membership.csv',['test_id','component_sha256','partition'],members);js(re/'split-audit.json',audit)
 shutil.copyfile(HERE/'case-card.json',re/'case-card.json')
 js(re/'BUILD.json',{'group_id':GROUP,'lock_sha256':sha(HERE/'construction.lock.json'),'files':{str(f.relative_to(root)):sha(f) for f in sorted(root.rglob('*')) if f.is_file()}})
 print(json.dumps(audit))
if __name__=='__main__':main()
