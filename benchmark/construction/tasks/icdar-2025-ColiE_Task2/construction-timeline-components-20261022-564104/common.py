"""Local deterministic construction helpers; no imports from the old ICDAR case."""
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile

HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
REPO=V3.parent
COMP='icdar-2025-ColiE_Task2'
GROUP=HERE.name
ARCHIVE=V3/'downloads'/COMP/(COMP+'.zip')
ARCHIVE_SHA='3800c99a16308411ee1d93208134a80defdf174aa7bfeaced8af8077b116587f'

def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
def read(p):return json.loads(Path(p).read_text())
def save(p,x):Path(p).write_text(json.dumps(x,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n')
def inventory(root):
 out={}
 for p in sorted(Path(root).rglob('*')):
  if p.is_symlink():raise ValueError('Symlink')
  if p.is_file():out[p.relative_to(root).as_posix()]={'bytes':p.stat().st_size,'sha256':sha(p)}
 return out
def write_csv(p,fields,rows):
 with Path(p).open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fields,lineterminator='\n');w.writeheader();w.writerows(rows)
def snapshot(suffix):
 found=[r['snapshot'] for name,r in read(HERE/'sources.lock.json').items() if name.endswith(suffix)]
 if len(found)!=1:raise ValueError('Nonunique source suffix '+suffix)
 return HERE/found[0]
def tables(archive):
 out={}
 with zipfile.ZipFile(archive) as z:
  for split in ('train','valid'):
   labels=[]
   for task,upper in [('task2.1',5),('task2.2',10)]:
    records=list(csv.DictReader(io.StringIO(z.read(f'competition_data_task2/{task}/{split}.csv').decode('utf-8'))))
    d={r['id']:r['label'] for r in records}
    assert len(d)==len(records) and set(d.values())<={str(i) for i in range(1,upper+1)}
    labels.append(d)
   assert labels[0].keys()==labels[1].keys()
   out[split]=[{'id':k,'century_label':labels[0][k],'decade_label':labels[1][k]} for k in sorted(labels[0])]
 assert not {r['id'] for r in out['train']}&{r['id'] for r in out['valid']}
 return out
def verify_sources(check_materials=True):
 lock=read(HERE/'sources.lock.json');loaded={}
 for name,r in lock.items():
  assert sha(REPO/name)==sha(HERE/r['snapshot'])==r['sha256'],name
  if name.endswith('.json'):loaded[name]=read(HERE/r['snapshot'])
 task=read(snapshot('/normalized/'+COMP+'/task.json'))
 thread=read(snapshot('/threads/564104.json'))
 records={r['source_id']:r for r in task['task_documents']+thread['discussion']}
 e=read(snapshot('/evidence/'+COMP+'/decision-b18f6528b32217acd6aa.json'))
 for sid,h in e['evidence_source_hashes'].items():
  assert hashlib.sha256(json.dumps(records[sid],sort_keys=True,ensure_ascii=False).encode()).hexdigest()==h,sid
 quotes=[]
 def walk(v):
  if isinstance(v,dict):
   if 'quote' in v and 'source_id' in v and v['source_id'].startswith(COMP+':'):
    assert v['source_id'] in records and v['quote'] in records[v['source_id']]['text']
    quotes.append(v['source_id'])
   for y in v.values():walk(y)
  elif isinstance(v,list):
   for y in v:walk(y)
 for name,d in loaded.items():
  if '/assessment_index.json' not in name and '/source_index.json' not in name:walk(d)
 for name,d in loaded.items():
  if '/raw/' in name and 'sha256' in d and 'data' in d:
   assert hashlib.sha256(json.dumps(d['data'],sort_keys=True,ensure_ascii=False).encode()).hexdigest()==d['sha256']
 card=read(snapshot('/cards/05_icdar-2025-ColiE_Task2.json'))
 assert card['competition_id']==COMP and not card['natural_ambiguity_verified']
 if check_materials:
  for n,h in read(HERE/'construction.lock.json')['materials'].items():assert sha(HERE/n)==h,n
 return {'ok':True,'files':len(lock),'source_records':len(records),'verbatim_quote_occurrences':len(quotes),
         'reported_receipt':'Expected downloads/active-candidates-20261022/runs/<UTC>/receipt.json absent; no receipt.json recovered under downloads. Archive independently verified instead.',
         'history':'Data timeline and Evaluation harmonic conflict; reply reports update; exact chronology and backend not verified'}
