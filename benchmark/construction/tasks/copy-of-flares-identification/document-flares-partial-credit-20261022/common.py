"""Source-bound verification and a mandatory corpus/scorer/release gate."""
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
REPO=V3.parent
COMP='copy-of-flares-identification'
GROUP=HERE.name
FAMILY=[COMP,'flares_identification','flares-subtask-1-5w1hs-identification']

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text())
def save(path,value):Path(path).write_text(json.dumps(value,indent=2,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n')
def inventory(root):
 result={}
 for p in sorted(Path(root).rglob('*')):
  if p.is_symlink():raise ValueError('Symlink asset')
  if p.is_file():result[str(p.relative_to(root))]={'bytes':p.stat().st_size,'sha256':sha(p)}
 return result
def source(suffix):
 found=[HERE/v['snapshot'] for k,v in read(HERE/'sources.lock.json').items() if k.endswith(suffix)]
 if len(found)!=1:raise ValueError('Nonunique source suffix '+suffix)
 return found[0]
def verify_sources(materials=True):
 locks=read(HERE/'sources.lock.json');loaded={};records={};quotes=[]
 for name,item in locks.items():
  assert sha(REPO/name)==sha(HERE/item['snapshot'])==item['sha256'],name
  if name.endswith('.json'):loaded[name]=read(HERE/item['snapshot'])
  if '/normalized/' in name:records.update({r['source_id']:r for r in loaded[name]['task_documents']})
 for sid,binding in read(HERE/'source-records.lock.json').items():
  row=records[sid]
  assert hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()==binding['canonical_sha256']
  assert hashlib.sha256(row['text'].encode()).hexdigest()==binding['text_sha256']
 def walk(v):
  if isinstance(v,dict):
   sid=v.get('source_id')
   if sid in records:
    rec=records[sid];binding=read(HERE/'source-records.lock.json')[sid]
    if 'quote' in v:assert v['quote'] in rec['text'],(sid,v['quote']);quotes.append(sid)
    for field in ('text_sha256','source_text_sha256'):
     if field in v:assert v[field]==binding['text_sha256']
    for field in ('file_sha256','source_file_sha256'):
     if field in v:assert v[field]==sha(REPO/binding['original'])
   for x in v.values():walk(x)
  elif isinstance(v,list):
   for x in v:walk(x)
 for name,d in loaded.items():
  walk(d)
  if '/raw/' in name and isinstance(d,dict) and 'sha256' in d and 'data' in d:
   assert hashlib.sha256(json.dumps(d['data'],sort_keys=True,ensure_ascii=False).encode()).hexdigest()==d['sha256']
 assert '570 news' in records[COMP+':page:0:data-description']['text']
 assert '190 news' in records['flares-subtask-1-5w1hs-identification:page:0:data-description']['text']
 for comp in FAMILY:
  index=read(source('/raw/'+comp+'/topic_index/000001.json'))
  assert index['data']['topics']==[] and index['data']['totalCount']==0
 if materials:
  lock=read(HERE/'construction.lock.json')
  for name,digest in lock['materials'].items():assert sha(HERE/name)==digest,name
  for name,digest in lock['inputs'].items():assert sha(REPO/name)==digest,name
 return {'ok':True,'source_files':len(locks),'task_records':len(records),'quote_occurrences':len(quotes),'thread_inventory':'All three saved family topic indexes empty; no observed human clarification','organizer_scorer_bytes_recovered':False}

def verify_assets():
 assets=read(HERE/'assets.lock.json')
 first=read(source('/runs/20261022T163329529471Z/receipt.json'))
 reuse=read(source('/runs/20261022T170955909567Z/receipt.json'))
 for receipt in (first,reuse):
  item=next(x for x in receipt['results'] if x['competition_id']==COMP)
  assert item['status']=='acquired_verified' and item['selected_source_bytes']==823
  for name,a in assets.items():
   path=REPO/a['path'];match=next(x for x in item['downloads'] if x['source_name']==name)
   assert path.stat().st_size==a['bytes']==match['downloaded_bytes'] and sha(path)==a['sha256']==match['sha256']
 return {'ok':True,'downloaded_bytes':sum(x['bytes'] for x in assets.values()),'downloaded_file_count':len(assets),'complete_required_corpus_available':False,'complete_required_acquisition_under_10GB_verified':False,'illustrative_downloads_under_10GB':True}

def bound_file(spec):
 path=(HERE/spec['path']).resolve()
 if not path.is_relative_to(HERE) or not path.is_file() or path.is_symlink() or sha(path)!=spec['sha256']:raise ValueError('Missing/changed/unsafe reviewed asset')
 if 'bytes' in spec and path.stat().st_size!=spec['bytes']:raise ValueError('Changed reviewed asset size')
 return path

def scientific_gate():
 missing=['Authentic labeled Spanish news corpus (the downloaded Input text examples are not training data)',
  'Organizer-linked evaluation_metric_template_kaggle_subtask_1.py bytes, exact commit/hash and independently reconciled matching/offset/Unicode/duplicates/empty semantics',
  'Selected release/commit provenance and explicit reconciliation of saved 570/~19322 versus 190/~9034 descriptions, without assumed chronology or substitution',
  'Authentic parent-article identities, duplicate/fragment grouping and source-label/offset bindings',
  'Permitted newspaper-text research/release/rebuild scope and complete required byte inventory strictly below 10000000000']
 manifest=HERE/'reviewed-inputs.lock.json'
 if not manifest.exists():return {'ready':False,'status':'BLOCKED_CORPUS_SCORER_RELEASE','missing':missing,'required_review':'reviewed-inputs.lock.json'}
 proof=read(manifest)
 required=['canonical_corpus','organizer_scorer','scoring_profile','release_provenance','source_record_bindings','text_use_evidence','article_group_evidence']
 if not proof.get('review_complete') or not proof.get('release_comparison') or any(not proof.get(k) for k in required):
  return {'ready':False,'status':'BLOCKED_INCOMPLETE_SCIENTIFIC_REVIEW','missing':missing}
 paths={k:bound_file(proof[k]) for k in required}
 if not proof.get('required_source_files') or not proof.get('complete_required_inventory_reviewed'):return {'ready':False,'status':'BLOCKED_INCOMPLETE_SOURCE_BYTES','missing':missing}
 raw=[bound_file(item) for item in proof['required_source_files']]
 if not sum(p.stat().st_size for p in raw)<10_000_000_000:raise ValueError('Complete source acquisition must be strictly below 10GB')
 profile=read(paths['scoring_profile'])
 if profile.get('status')!='ORGANIZER_RECONCILED' or profile.get('organizer_scorer_sha256')!=sha(paths['organizer_scorer']) or not proof.get('independent_scorer_equivalence_checked'):
  return {'ready':False,'status':'BLOCKED_SCORER_EQUIVALENCE','missing':missing}
 lock=read(HERE/'construction.lock.json')
 if lock.get('reviewed_inputs_sha256')!=sha(manifest):return {'ready':False,'status':'BLOCKED_UNFROZEN_SCIENTIFIC_REVIEW','missing':['Independent review and explicit construction refreeze required; do not change readiness flags']}
 return {'ready':True,'status':'SCIENTIFIC_INPUTS_REVIEWED','review_sha256':sha(manifest),'paths':{k:str(p) for k,p in paths.items()},'provenance':proof}
