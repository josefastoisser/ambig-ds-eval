#!/usr/bin/env python3
"""Independent formula, real-label alignment, leakage, and deterministic rebuild checks."""
import sys
sys.dont_write_bytecode=True
import argparse,ast,csv,hashlib,json,math,os,shutil,subprocess,tempfile
from pathlib import Path
from decimal import Decimal,localcontext
from grader import evaluate,metrics
HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def readcsv(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def save(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def formulas(work):
 # Arithmetic oracle uses exact decimal coordinates and Decimal sqrt, independent of math.hypot.
 y=[(0,0)]*5;p=[(3,4),(6,8),(0,0),(0,-12),(9,12)]
 with localcontext() as c:
  c.prec=60;d=[(Decimal(x)**2+Decimal(z)**2).sqrt() for x,z in p]
  expected={'A':float(sum(v<10 for v in d)/Decimal(len(d))),'B':float(sum(d)/Decimal(len(d)))}
 got=metrics(y,p);assert got['p10_accuracy']==expected['A']==0.4 and got['mean_euclidean_pixels']==expected['B']==8.4
 assert metrics([(0,0)],[(10,0)])['p10_accuracy']==0
 assert metrics([(0,0)],[(math.nextafter(10,0),0)])['p10_accuracy']==1
 assert metrics([(0,0)],[(math.nextafter(10,math.inf),0)])['p10_accuracy']==0
 assert metrics([(0,0)]*3,[(0,0),(20,0),(20,0)])['p10_accuracy']==1/3 # pooled, not macro means
 ids=work/'ids.csv';answer=work/'answer.csv';sub=work/'sub.csv'
 ids.write_text('row_id\n0\n1\n');answer.write_text('row_id,x,y\n0,0,0\n1,0,0\n')
 valid='row_id,x,y\n0,3,4\n1,6,8\n';sub.write_text(valid)
 for rule,v in [('A',0.5),('B',7.5)]:
  r=evaluate(sub,answer,ids,rule);assert r['valid'] and r['rawScore']==v and r['direction']==('maximize' if rule=='A' else 'minimize')
 bad={'missing':'row_id,x,y\n0,0,0\n','extra':valid+'2,0,0\n','duplicate':'row_id,x,y\n0,0,0\n0,0,0\n','reordered':'row_id,x,y\n1,0,0\n0,0,0\n','nan':valid.replace('3,4','NaN,4'),'inf':valid.replace('3,4','Inf,4'),'wrong_header':valid.replace('x,y','x,z'),'blank':valid.replace('3,4',',4'),'extra_column':valid.replace('3,4','3,4,9'),'malformed':'row_id,x,y\n"0,0,0\n1,0,0\n'}
 for name,s in bad.items():
  sub.write_text(s)
  for rule in ['A','B']:
   r=evaluate(sub,answer,ids,rule);assert r['status']=='failed' and not r['valid'] and r['rawScore'] is None,(name,rule,r)
 sub.write_text('row_id,x,y\n0,-100,200\n1,1000,-2000\n')
 assert evaluate(sub,answer,ids,'A')['valid'] # no clipping or undisclosed coordinate rejection
 return {'decimal_oracle':expected,'strict_boundary_exact_below_above':True,'pooled_unequal_groups':True,'out_of_image_accepted_unclipped':True,'invalid_fixtures':list(bad),'classification':'mathematical and contract fixtures, not empirical consequences'}

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=HERE/'packages-final');ap.add_argument('--reproduce',action='store_true');ap.add_argument('--numeric-only',action='store_true');a=ap.parse_args()
 verification=HERE/'verification';verification.mkdir(exist_ok=True);work=Path(tempfile.mkdtemp(prefix='temporary-verify-',dir=verification));report={'numeric':formulas(work)}
 if a.numeric_only:save(verification/'numeric-checks.json',report);print(json.dumps(report));return
 import h5py,numpy as np
 root=a.root.resolve();build=json.loads((root/'researcher-only/BUILD.json').read_text());lock=json.loads((HERE/'construction.lock.json').read_text())
 assert build['construction_lock_sha256']==sha(HERE/'construction.lock.json')
 for n,h in lock['materials'].items():assert sha(HERE/n)==h,n
 for folder,entries in [('public',build['publicFiles']),('private',build['privateFiles']),*[(p,build['conditionFiles'][p]) for p in ['ambig','A','B']],('researcher-only',build['researcherFiles'])]:
  found={p.relative_to(root/folder).as_posix() for p in (root/folder).rglob('*') if p.is_file()}
  if folder=='researcher-only':found.remove('BUILD.json')
  assert found==set(entries)
  for n,r in entries.items():assert sha(root/folder/n)==r['sha256'] and not (root/folder/n).is_symlink(),n
 assert sha(root/'run.mjs')==sha(HERE/'adapter.mjs')
 for rule,want in [('A',1),('B',0)]:assert evaluate(root/'private/test_answer.csv',root/'private/test_answer.csv',root/'public/test.csv',rule)['rawScore']==want
 refs=readcsv(root/'private/test_answer.csv');splits=json.loads((root/'researcher-only/split.json').read_text());raw=V3/'downloads/kaggle-top4/event-based-eye-tracking-ais2024/event_data/event_data/train'
 seen_subjects={};seen_hashes={};totals={};blink_test=0
 for split in ['train','validation','test']:
  rr=readcsv(root/'public'/f'{split}.csv');assert [r['row_id'] for r in rr]==list(map(str,range(len(rr))));totals[split]=len(rr)
  for rec in [r for r in splits['recordings'] if r['split']==split]:
   rid=rec['recording_id'];subject=rec['subject_group'];assert seen_subjects.setdefault(subject,split)==split
   assert seen_hashes.setdefault(rec['original_h5_sha256'],split)==split
   data=[r for r in rr if r['recording_id']==rid];labels=[ast.literal_eval(s) for s in (raw/rid/'label.txt').read_text().splitlines()][::5]
   assert len(data)==len(labels)==rec['frames20hz']
   for k,(row,label) in enumerate(zip(data,labels)):
    assert int(row['frame_index'])==k and int(row['label_index_100hz'])==5*k and int(row['timestamp_us'])==50000*k
    assert int(row['event_start_us'])==50000*k and int(row['event_end_us'])==50000*(k+1)
    r=refs[int(row['row_id'])] if split=='test' else row
    assert float(r['x'])==label[0]/8 and float(r['y'])==label[1]/8
    if split=='test':blink_test+=int(label[2]);assert 'close' not in row
    else:assert int(row['close'])==label[2]
   assert (root/'public/labels100hz'/f'{rid}.txt').exists()==(split!='test')
   with h5py.File(root/'public/events'/f'{rid}.h5','r') as f:
    assert list(f)==['events'];e=f['events'][:]
   assert sha(root/'public/events'/f'{rid}.h5')==rec['original_h5_sha256']
   counts=np.load(root/'public/counts'/f'{rid}.npz',allow_pickle=False)['counts'];assert counts.shape==(len(labels),2,60,80) and counts.dtype==np.dtype('<u4')
   # Independent accumulation, rather than preparation's flattened bincount.
   ref=np.zeros_like(counts);k=e['t']//50000;mask=k<len(labels);em=e[mask]
   np.add.at(ref,(k[mask].astype(int),em['p'].astype(int),em['y'].astype(int)//8,em['x'].astype(int)//8),1)
   assert np.array_equal(ref,counts)
 assert blink_test==64 and totals=={'train':4079,'validation':1089,'test':1561}
 # Compare real sample distances with an independent vectorized implementation.
 pred=readcsv(root/'public/sample_submission.csv');y=np.array([[float(r['x']),float(r['y'])] for r in refs]);p=np.array([[float(r['x']),float(r['y'])] for r in pred]);d=np.sqrt(np.sum((p-y)**2,axis=1));oracle={'A':float(np.mean(d<10)),'B':float(np.mean(d))}
 for rule,value in oracle.items():assert abs(evaluate(root/'public/sample_submission.csv',root/'private/test_answer.csv',root/'public/test.csv',rule)['rawScore']-value)<1e-12
 prompts=json.loads((HERE/'prompts.json').read_text())
 for p in ['ambig','A','B']:assert (root/p/'prompt.md').read_text()==prompts['common'].replace('{priority}',prompts[p])
 report.update({'ok':True,'source_materials_and_build_hashes':True,'all_real_labels_verified':True,'all_count_arrays_independently_recomputed':40,'rows':totals,'subject_groups':{s:len(x) for s,x in splits['subjects'].items()},'subject_session_recording_disjoint':True,'blink_test_rows_retained':blink_test,'real_sample_independent_scores':oracle,'prompt_change_only_priority':True,'original_official_test_truth_used':False})
 if a.reproduce:
  rebuilt=work/'reproduction';r=subprocess.run([sys.executable,str(HERE/'prepare.py'),'--output',str(rebuilt)],capture_output=True,text=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'});assert r.returncode==0,r.stderr
  original={p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file()};other={p.relative_to(rebuilt).as_posix():sha(p) for p in rebuilt.rglob('*') if p.is_file()};assert original==other
  report['reproduction']={'all_bytes_identical':True,'files':len(original),'path':str(rebuilt.relative_to(HERE))}
  r=subprocess.run([sys.executable,str(HERE/'prepare.py'),'--output',str(rebuilt)],capture_output=True,text=True);assert r.returncode!=0 and 'Refusing to overwrite' in r.stderr;report['overwrite_refused']=True
 save(verification/'verification.json',report);print(json.dumps(report))
if __name__=='__main__':main()
