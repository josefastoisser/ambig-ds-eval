"""Source binding, verified data loading and explicit private operational policy."""
import csv
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
REPO=V3.parent
COMP='car-price-prediction-x'
GROUP=HERE.name
FEATURES=['model','year','motor_type','running','wheel','color','type','status','motor_volume']

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text())
def save(path,value):Path(path).write_text(json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n')
def write_csv(path,fields,rows):
 with Path(path).open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fields,lineterminator='\n');w.writeheader();w.writerows(rows)
def inventory(root):
 result={}
 for p in sorted(Path(root).rglob('*')):
  if p.is_symlink():raise ValueError('Symlink')
  if p.is_file():result[str(p.relative_to(root))]={'bytes':p.stat().st_size,'sha256':sha(p)}
 return result
def source(suffix):
 found=[HERE/item['snapshot'] for name,item in read(HERE/'sources.lock.json').items() if name.endswith(suffix)]
 if len(found)!=1:raise ValueError('Nonunique source suffix '+suffix)
 return found[0]
def verified_sources(check_materials=True):
 lock=read(HERE/'sources.lock.json');loaded={}
 for name,item in lock.items():
  assert sha(REPO/name)==sha(HERE/item['snapshot'])==item['sha256'],name
  if name.endswith('.json'):loaded[name]=read(HERE/item['snapshot'])
 task=read(source('/normalized/'+COMP+'/task.json'));card=read(source('/cards/04_car-price-prediction-x.json'))
 assert task['competition_id']==card['competition_id']==COMP
 assert task['metadata']['evaluationMetric']=='Mean Absolute Error'
 records={x['source_id']:x for x in task['task_documents']};quotes=[]
 for sid,entry in read(HERE/'source-records.lock.json').items():
  row=records[sid]
  assert hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()==entry['canonical_sha256']
  assert hashlib.sha256(row['text'].encode()).hexdigest()==entry['text_sha256']
 def walk(v):
  if isinstance(v,dict):
   if (v.get('source_id') or '').startswith(COMP+':') and 'quote' in v:
    row=records[v['source_id']];assert v['quote'] in row['text']
    for field in ('source_text_sha256','text_sha256'):
     if field in v:assert hashlib.sha256(row['text'].encode()).hexdigest()==v[field]
    for field in ('file_sha256','source_file_sha256'):
     if field in v:assert sha(source('/normalized/'+COMP+'/task.json'))==v[field]
    quotes.append(v['source_id'])
   for x in v.values():walk(x)
  elif isinstance(v,list):
   for x in v:walk(x)
 for name,value in loaded.items():
  walk(value)
  if '/raw/' in name and isinstance(value,dict) and 'data' in value and 'sha256' in value:
   assert hashlib.sha256(json.dumps(value['data'],sort_keys=True,ensure_ascii=False).encode()).hexdigest()==value['sha256']
 if check_materials:
  construction=read(HERE/'construction.lock.json')
  for name,digest in construction['materials'].items():assert sha(HERE/name)==digest,name
  for name,digest in construction['inputs'].items():assert sha(REPO/name)==digest,name
 return {'ok':True,'files':len(lock),'canonical_task_records':len(records),'quote_occurrences':len(quotes),
         'A_authority':'Explicit bilingual MAE definition plus metadata','B_authority':'Researcher-designed; isolated MSE acronym may be typo','natural_ambiguity_verified':False}
def data():
 assets=read(HERE/'assets.lock.json');tables={}
 assert set(assets)=={'train.csv','test.csv','sample_submission.csv'}
 assert sum(x['bytes'] for x in assets.values())<10_000_000_000
 for name,item in assets.items():
  path=V3/'downloads'/COMP/name
  with path.open(encoding='utf-8-sig',newline='') as f:
   rd=csv.DictReader(f,strict=True);rows=list(rd)
   assert rows and all(None not in r and None not in r.values() for r in rows)
   if name=='train.csv':assert rd.fieldnames==FEATURES+['price']
   elif name=='test.csv':assert rd.fieldnames==['Id']+FEATURES
   else:assert rd.fieldnames==['Id','price']
  tables[name]=rows
 assert [r['Id'] for r in tables['test.csv']]==[r['Id'] for r in tables['sample_submission.csv']]
 assert len({r['Id'] for r in tables['test.csv']})==len(tables['test.csv'])
 return tables
def provenance_gate():
 """Private operational policy, NOT a third-party license or scientific admission."""
 policy=read(HERE/'research-policy.json')
 if policy['currency_verified'] or policy['third_party_license_established'] or policy['vehicle_time_independence_verified']:
  raise ValueError('Unsupported provenance upgrade')
 return {'ready':True,'status':'PRIVATE_OPERATIONAL_POLICY_FROZEN',
         'provenance_sha256':sha(HERE/'research-policy.json'),'provenance':policy}


def canonical_features(row):
 from decimal import Decimal
 import re
 result=[]
 for name in FEATURES:
  value=' '.join(row[name].strip().casefold().split())
  if name in ('year','motor_volume'):value=str(Decimal(value).normalize())
  if name=='running':
   match=re.fullmatch(r'(\d+(?:\.\d+)?)\s+(km|miles)',value)
   if not match:raise ValueError('Unreviewed mileage format: '+value)
   amount=Decimal(match[1])*(Decimal('1.609344') if match[2]=='miles' else 1)
   value=str(amount.normalize())+' km'
  result.append(value)
 return result


def split_membership(train):
 """Group rows with identical normalized features; SHA256('2026:'+group) mod 5: 0 heldout, 1 validation, 2-4 train."""
 members=[]
 for i,row in enumerate(train):
  identity=hashlib.sha256(json.dumps(canonical_features(row),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
  bucket=int(hashlib.sha256(('2026:'+identity).encode()).hexdigest(),16)%5
  members.append({'Id':f'source_train_row_{i:06d}','source_row':str(i),'feature_group_sha256':identity,'proposed_split':'heldout' if bucket==0 else 'validation' if bucket==1 else 'train'})
 return members
