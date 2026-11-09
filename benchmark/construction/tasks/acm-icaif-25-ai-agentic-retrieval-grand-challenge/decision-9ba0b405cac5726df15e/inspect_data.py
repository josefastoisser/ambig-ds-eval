"""Streaming source audit; caches corpus text once, never evaluates predictions."""
import json,zipfile,hashlib,re,collections,sys,time
from pathlib import Path
P=Path(__file__).resolve().parent
RAW=P.parents[3]/'downloads'/P.parent.name
CACHE=P/'source-cache'
def sha(x): return hashlib.sha256(x).hexdigest()
def dump(p,x): p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,sort_keys=True)+'\n')
def inspect(raw=RAW,cache=CACHE):
 cache.mkdir(exist_ok=True); records=[]; hist={}; started=time.monotonic()
 with zipfile.ZipFile(raw/(raw.name+'.zip')) as z:
  for task in ['document','chunk']:
   counts=collections.Counter(); n=0
   with z.open(task+'_ranking_kaggle_dev.jsonl') as f:
    for line in f:
     x=json.loads(line); s=x['messages'][0]['content']; q=s.split('Question:',1)[1].split('\n',1)[0].strip()
     pattern=r'\[Document Index (\d+)\] ([^\n]+)' if task=='document' else r'\[Chunk Index (\d+)\] (.*?)(?=\[Chunk Index \d+\]|\nTask:|\Z)'
     candidates={m.group(1):m.group(2).strip() for m in re.finditer(pattern,s,re.S)}
     assert set(candidates)==set(x['qrel']), (x['uuid'],len(candidates),len(x['qrel']))
     assert all(type(v)==int and 0<=v<=4 for v in x['qrel'].values())
     b=json.dumps(candidates,ensure_ascii=False,sort_keys=True).encode(); corpus=sha(b)
     dest=cache/'corpora'/(corpus+'.json')
     if not dest.exists(): dest.parent.mkdir(exist_ok=True);dest.write_bytes(b)
     records.append(dict(sample_id=task+'_'+x['uuid']+'_'+corpus[:12],original_uuid=x['uuid'],task=task,question=q,question_key=sha(re.sub(r'\W+',' ',q.lower()).strip().encode()),corpus=corpus,qrel=x['qrel']))
     counts.update(x['qrel'].values());n+=1
   hist[task]={'queries':n,'grades':dict(counts)};print(task,hist[task],flush=True)
 raw_count=len(records); unique={}; conflicts=set()
 for r in records:
  if r['sample_id'] in unique and r!=unique[r['sample_id']]: conflicts.add(r['question_key'])
  unique[r['sample_id']]=r
 records=[r for r in unique.values() if r['question_key'] not in conflicts]
 dump(cache/'records.json',records)
 # Query groups prevent identical questions crossing tasks or partitions. Shared unlabelled candidate text is allowed.
 byq=collections.defaultdict(list)
 for r in records: byq[r['question_key']].append(r['sample_id'])
 report={'tasks':hist,'query_groups':len(byq),'cross_task_groups':sum(len(v)>1 for v in byq.values()),'corpora':len(list((cache/'corpora').glob('*.json'))),'corpus_bytes':sum(p.stat().st_size for p in (cache/'corpora').glob('*.json')),'seconds':time.monotonic()-started,'duplicate_ids':len(records)-len(set(r['sample_id'] for r in records)), 'duplicate_rows_collapsed':raw_count-len(unique), 'conflicting_question_keys_excluded':sorted(conflicts), 'conflicting_group_rows_excluded':len(unique)-len(records)}
 dump(cache/'audit.json',report); print(json.dumps(report),flush=True)
if __name__=='__main__':inspect()
