#!/usr/bin/env python3
"""Verify saved evidence byte hashes, IDs, quoted text, canonical record digests."""
import hashlib,json,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file());REPO=V3.parent
COMP='event-based-eye-tracking-ais2024'
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(Path(p).read_bytes())
def canonical(x,compact=True):return json.dumps(x,sort_keys=True,ensure_ascii=False,**({'separators':(',',':')} if compact else {})).encode()
def audit():
 rank=V3/'RQ1/reports/community-2024-quality-rereview-20261021T105415Z/ranked_cases/03_event-based-eye-tracking-ais2024.json'
 a=json.loads(rank.read_text());assert a['competition_id']==COMP and a['group_id'] is None
 underlying=REPO/a['underlying_record_path'];obs=next(x for x in json.loads(underlying.read_text()) if x['competition_id']==COMP)
 assert not obs['observed_human_question'] and not obs['thread_ids']
 task=REPO/obs['source_paths'][0];t=json.loads(task.read_text());assert sha(task)==obs['task_sha256']
 evidence=REPO/a['underlying_assessment']['evidence_path'];assert json.loads(evidence.read_text())['task_documents']==t['task_documents']
 records={d['source_id']:d for d in t['task_documents']}
 for q in obs['evidence']:assert q['quote'] in records[q['source_id']]['text']
 for sid,h in obs['source_hashes'].items():assert digest(canonical(records[sid]))==h
 files=[rank,underlying,task,evidence]
 for p in sorted((task.parent/'threads').glob('*.json')):
  th=json.loads(p.read_text());assert th['competition_id']==COMP
  for rec in th['discussion']:
   assert rec['source_id']==f"{COMP}:thread:{th['thread_id']}:{rec['comment_id']}";records[rec['source_id']]=rec
  files.append(p)
 raw=task.parents[2]/'raw'/COMP
 rawchecks=[]
 for p in sorted(raw.rglob('*.json')):
  x=json.loads(p.read_text());files.append(p)
  if 'sha256' in x and 'data' in x:
   methods=[k for k,c in [('compact',True),('spaced',False)] if digest(canonical(x['data'],c))==x['sha256']]
   assert methods,p;rawchecks.append({'path':str(p.relative_to(REPO)),'embedded_payload_sha256':x['sha256'],'serialization':methods})
 index=V3/'RQ1/reports/manual-community-2024-20261020T201500Z/source_index.json';idx=json.loads(index.read_text());files.append(index)
 for sid,rec in records.items():assert digest(canonical(rec,False))==idx[sid]['record_sha256'],sid
 # Original manual review has no assessment for this document-only observation.
 assessment=V3/'RQ1/reports/manual-community-2024-20261020T201500Z/assessment_index.json';files.append(assessment)
 assert not [x for x in json.loads(assessment.read_text()) if COMP in json.dumps(x)]
 for name in ['results.json','verification.json']:files.append(V3/'downloads/kaggle-top4/acquisition-20261021T124433Z'/name)
 return {'original_group_id':None,'observed_human_question':False,'source_ids':sorted(records),'verified_quotes':obs['evidence'],'compact_record_hashes':{sid:digest(canonical(x)) for sid,x in records.items()},'legacy_spaced_record_hashes':{sid:digest(canonical(x,False)) for sid,x in records.items()},'raw_payload_checks':rawchecks,'inputs':{str(p.relative_to(REPO)):sha(p) for p in files},'coverage':'Nine saved openings; current API pagination complete, historical edits/deletions unknown. No original screened metric-priority group or original manual assessment exists.','recovered_primary_priority':'Organizers report arXiv:2404.11770v1 (2024-04-17), sections 2.2 and 3: p10 primary. Browser transcript, not raw Git blob; commit SHA unavailable because shell DNS fails.'}
if __name__=='__main__':
 result=audit();(HERE/'sources/source-audit.json').write_text(json.dumps(result,indent=2)+'\n')
 # Freeze copies for review; input locations remain validated separately.
 for rel in result['inputs']:
  p=REPO/rel;dst=HERE/'sources/saved'/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dst)
 print(json.dumps({'source_ids':len(result['source_ids']),'quotes':len(result['verified_quotes']),'inputs':len(result['inputs']),'raw_payload_checks':len(result['raw_payload_checks'])}))
