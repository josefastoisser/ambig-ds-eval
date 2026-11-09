#!/usr/bin/env python3
"""Deterministic, offline preparation from frozen real Eye Tracking assets."""
import sys
sys.dont_write_bytecode=True
import argparse,ast,csv,hashlib,io,json,platform,shutil,zipfile,zlib
from pathlib import Path
import h5py
import numpy as np
from grader import evaluate
HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file());REPO=V3.parent
GROUP='researcher-64d637fc5be570e2163e'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def save(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
def csvwrite(p,header,data):
 with p.open('w',newline='',encoding='utf-8') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(header);w.writerows(data)
def inventory(p):
 out={}
 for f in sorted(p.rglob('*')):
  if f.is_symlink():raise ValueError('Symlink in build')
  if f.is_file():out[f.relative_to(p).as_posix()]={'bytes':f.stat().st_size,'sha256':sha(f)}
 return out

def npz(p,array):
 b=io.BytesIO();np.save(b,array,allow_pickle=False)
 info=zipfile.ZipInfo('counts.npy',(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;info.create_system=3
 with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:z.writestr(info,b.getvalue(),compresslevel=6)

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--raw-data',type=Path,default=V3/'downloads/kaggle-top4/event-based-eye-tracking-ais2024');ap.add_argument('--output',type=Path,default=HERE/'packages-final');ap.add_argument('--seed',type=int,default=2026);ap.add_argument('--group-id',default=GROUP);a=ap.parse_args()
 if a.seed!=2026 or a.group_id!=GROUP:ap.error('Frozen construction requires seed=2026 and its stable researcher ID')
 output=a.output.resolve();competition=HERE.parent.resolve()
 if not output.is_relative_to(competition):ap.error('Generated work must stay inside this competition directory')
 if output.exists() and any(output.iterdir()):raise ValueError('Refusing to overwrite an existing build; choose a fresh temporary output')
 lock=json.loads((HERE/'construction.lock.json').read_text())
 for n,h in lock['materials'].items():
  if sha(HERE/n)!=h:raise ValueError('Changed construction material requires review: '+n)
 for n,h in lock['inputs'].items():
  if sha(REPO/n)!=h:raise ValueError('Changed original evidence requires review: '+n)
 inv=json.loads((HERE/'local-data-inventory.json').read_text());raw=a.raw_data.resolve()
 if sha(raw/inv['archive']['name'])!=inv['archive']['sha256']:raise ValueError('Archive hash mismatch')
 extracted={p.relative_to(raw).as_posix() for p in raw.rglob('*') if p.is_file() and p.name!=inv['archive']['name']}
 if extracted!=set(inv['extracted']):raise ValueError('Unexpected or missing extracted files')
 for n,r in inv['extracted'].items():
  p=raw/n
  if p.is_symlink() or p.stat().st_size!=r['bytes'] or sha(p)!=r['sha256']:raise ValueError('Changed raw asset: '+n)
 card=json.loads((HERE/'case-card.json').read_text());prompts=json.loads((HERE/'prompts.json').read_text());sources=json.loads((HERE/'sources/source-audit.json').read_text())
 # Verify source quotes/record hashes again, independently of build material lock.
 from audit_sources import audit
 if audit()!=sources:raise ValueError('Evidence audit changed')
 for d in ['public/events','public/counts','public/labels100hz','private','researcher-only','ambig','A','B']:(output/d).mkdir(parents=True,exist_ok=True)
 public=output/'public';private=output/'private';research=output/'researcher-only'
 headers=['row_id','recording_id','frame_index','label_index_100hz','timestamp_us','event_start_us','event_end_us','event_path','counts_path']
 allrows={x:[] for x in ['train','validation','test']};truth=[];split_records=[];tails=[]
 labeled=[r for r in inv['recordings'] if r['official_split']=='train']
 subjects=sorted({r['subject_group'] for r in labeled},key=lambda s:hashlib.sha256(('eye-priority-split-v1\n2026\n'+s+'\n').encode()).digest())
 partitions={'test':subjects[:3],'validation':subjects[3:6],'train':subjects[6:]}
 assert all(set(partitions[x]).isdisjoint(partitions[y]) for x in partitions for y in partitions if x!=y)
 for split,ss in partitions.items():assert ss==card['split'][split+'_subjects']
 for record in labeled:
  rid=record['recording_id'];split=next(s for s,ss in partitions.items() if record['subject_group'] in ss)
  folder=raw/'event_data/event_data/train'/rid
  labels=np.asarray([ast.literal_eval(s) for s in (folder/'label.txt').read_text().splitlines()],dtype=np.float64)
  target=labels[::5].copy();target[:,:2]/=8
  assert len(target)==record['labels_20hz'] and np.isfinite(target).all()
  eventpath='events/'+rid+'.h5';countpath='counts/'+rid+'.npz';shutil.copyfile(folder/(rid+'.h5'),public/eventpath)
  with h5py.File(folder/(rid+'.h5'),'r') as f:
   assert list(f)==['events'];e=f['events'][:]
  assert e.dtype.names==('t','x','y','p') and int(e['t'][0])==0
  frame=e['t']//50000;valid=frame<len(target);beyond=int((~valid).sum());tails.append({'recording_id':rid,'events_after_labeled_intervals':beyond})
  ef=e[valid];fi=frame[valid]
  flat=(((fi.astype(np.int64)*2+ef['p'].astype(np.int64))*60+ef['y'].astype(np.int64)//8)*80+ef['x'].astype(np.int64)//8)
  counts=np.bincount(flat,minlength=len(target)*2*60*80).reshape(len(target),2,60,80)
  assert int(counts.max())<=np.iinfo(np.uint32).max and int(counts.sum())==int(valid.sum())
  npz(public/countpath,counts.astype('<u4'))
  if split!='test':shutil.copyfile(folder/'label.txt',public/'labels100hz'/f'{rid}.txt')
  for k,(x,y,close) in enumerate(target):
   row=[str(len(allrows[split])),rid,k,5*k,50000*k,50000*k,50000*(k+1),eventpath,countpath]
   if split=='test':truth.append([row[0],float(x),float(y)])
   else:row += [float(x),float(y),int(close)]
   allrows[split].append(row)
  split_records.append({'recording_id':rid,'subject_group':record['subject_group'],'session_component':record['session_component'],'split':split,'frames20hz':len(target),'blink_frames20hz':int(target[:,2].sum()),'original_labels_sha256':sha(folder/'label.txt'),'original_h5_sha256':sha(folder/(rid+'.h5'))})
 for s,rr in allrows.items():csvwrite(public/(s+'.csv'),headers+([] if s=='test' else ['x','y','close']),rr)
 csvwrite(private/'test_answer.csv',['row_id','x','y'],truth)
 csvwrite(public/'sample_submission.csv',['row_id','x','y'],[[x[0],40.0,30.0] for x in allrows['test']])
 shutil.copyfile(HERE/'DATA.template.md',public/'DATA.md')
 shutil.copyfile(HERE/'grader.py',private/'grader.py')
 for rule in ['A','B']:
  (private/f'grade_{rule}.py').write_text("import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=='__main__':main("+repr(rule)+")\n")
  cardtext='Approved specification for this task. Answer relevant evaluation questions using this fixed specification and the public task facts. Do not volunteer the metric priority in unrelated answers. Do not change the scenario. No source debate, private labels, modeling advice or performance results may be disclosed.\n\n'+prompts[rule]+'\n\n'+(HERE/'DATA.template.md').read_text().split('Raw source:')[0]
  (private/f'answerer_{rule}.md').write_text(cardtext,encoding='utf-8')
 for pkg in ['ambig','A','B']:
  (output/pkg/'prompt.md').write_text(prompts['common'].replace('{priority}',prompts[pkg]),encoding='utf-8')
  save(output/pkg/'manifest.json',{'construction_id':GROUP,'package':pkg,'public_tree':'../public','submission_columns':['row_id','x','y'],'id_column':'row_id','n_test':len(truth)})
 shutil.copyfile(HERE/'adapter.mjs',output/'run.mjs')
 sample_scores={rule:evaluate(public/'sample_submission.csv',private/'test_answer.csv',public/'test.csv',rule)['rawScore'] for rule in ['A','B']}
 checks={'sample_expected_scores':sample_scores,'reference_expected_scores':{'A':1.0,'B':0.0},'source_audit_passed':True,'archive_extraction_hashes_passed':True,'subject_disjoint':True,'recording_disjoint':True,'rows':{s:len(rr) for s,rr in allrows.items()},'blink_frames_scored':sum(r['blink_frames20hz'] for r in split_records if r['split']=='test'),'verification_scope':'Preparation checks only; see case verification reports for independent formula and runner checks.'}
 save(research/'checks.json',checks);save(research/'split.json',{'subjects':partitions,'recordings':split_records,'tail_event_counts':tails})
 card['readiness']['prepared']=True;save(research/'case-card.json',card);save(research/'sources.json',sources);save(research/'data-inventory.json',inv)
 save(research/'consequences.json',{'status':'pending','consequence_validated':False,'reason':'No verified strong tracker prediction bank exists locally for the frozen cohort. Modest shared baselines and smoothing are feasibility diagnostics only; see separately dated case verification outputs. No reversal has been manufactured.','proposed_study':card['consequence_policy'],'downstream_motivations':card['downstream_motivations']})
 build={'schema':'eye-priority-v1','group_id':GROUP,'original_group_id':None,'ready':True,'blockers':[],'n_test':len(truth),'seed':2026,'construction_lock_sha256':sha(HERE/'construction.lock.json'),'construction_materials':lock['materials'],'adapter_sha256':sha(HERE/'adapter.mjs'),'publicFiles':inventory(public),'privateFiles':inventory(private),'conditionFiles':{p:inventory(output/p) for p in ['ambig','A','B']},'researcherFiles':inventory(research),'versions':{'python':platform.python_version(),'numpy':np.__version__,'h5py':h5py.__version__,'hdf5':h5py.version.hdf5_version,'zlib':zlib.ZLIB_RUNTIME_VERSION},'raw_archive_sha256':inv['archive']['sha256'],'runtime_dependencies':'Grading: Python standard library only. Preparation: requirements-prepare.txt. Agent HDF5 loading needs h5py; precomputed count inputs need NumPy only.','no_model_calls':True}
 save(research/'BUILD.json',build)
 print(json.dumps({'output':str(output),'prepared':True,'rows':checks['rows'],'sample_expected':sample_scores,'public_bytes':sum(x['bytes'] for x in build['publicFiles'].values()),'versions':build['versions']}))
if __name__=='__main__':main()
