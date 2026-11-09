#!/usr/bin/env python3
"""Read-only audit of the exact downloaded Eye Tracking archive and extraction."""
import ast,csv,hashlib,json,zipfile
from pathlib import Path
import numpy as np
import h5py
HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
RAW=V3/'downloads/kaggle-top4/event-based-eye-tracking-ais2024'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def audit(raw):
 archive=raw/'event-based-eye-tracking-ais2024.zip'
 assert sha(archive)=='d87245424e861056f367021ab700ead0dafe158ff461fa43cc3078a7d4361b37'
 out={'archive':{'name':archive.name,'bytes':archive.stat().st_size,'sha256':sha(archive)},'extracted':{},'recordings':[]}
 with zipfile.ZipFile(archive) as z:
  for info in z.infolist():
   if info.is_dir():continue
   name=info.filename;assert not Path(name).is_absolute() and '..' not in Path(name).parts
   h=hashlib.sha256()
   with z.open(info) as f:
    for b in iter(lambda:f.read(2**20),b''):h.update(b)
   p=raw/name;assert p.is_file() and not p.is_symlink() and p.stat().st_size==info.file_size and sha(p)==h.hexdigest(),name
   out['extracted'][name]={'bytes':info.file_size,'sha256':h.hexdigest(),'archive_crc32':info.CRC}
 root=raw/'event_data/event_data'
 for split in ['train','test']:
  for d in sorted((root/split).iterdir(),key=lambda d:tuple(map(int,d.name.split('_')))):
   labels=np.array([ast.literal_eval(s) for s in (d/('label.txt' if split=='train' else 'label_zeros.txt')).read_text().splitlines()],dtype=np.float64)
   assert labels.ndim==2 and labels.shape[1]==3 and np.isfinite(labels).all()
   assert set(np.unique(labels[:,2])).issubset({0,1})
   assert ((labels[:,:2]>=0)&(labels[:,:2]<[640,480])).all()
   if split=='test':assert not labels.any()
   with h5py.File(d/(d.name+'.h5'),'r') as f:
    assert list(f)==['events'] and not dict(f.attrs)
    e=f['events'][:];assert e.dtype.names==('t','x','y','p') and e.ndim==1
    assert all(e.dtype.fields[n][0]==np.dtype('<u8') for n in e.dtype.names)
    assert (e['t'][1:]>=e['t'][:-1]).all() and int(e['t'][0])==0
    assert (e['x']<640).all() and (e['y']<480).all() and (e['p']<=1).all()
    record={'recording_id':d.name,'subject_group':d.name.split('_')[0],'session_component':d.name.split('_')[1], 'official_split':split,'labels_100hz':len(labels),'labels_20hz':len(labels[::5]),'blink_labels_100hz':int(labels[:,2].sum()),'blink_labels_20hz':int(labels[::5,2].sum()),'label_xy_range':[labels[:,:2].min(0).tolist(),labels[:,:2].max(0).tolist()], 'events':len(e),'event_t_us':[int(e['t'][0]),int(e['t'][-1])],'event_xy_range':[[int(e[n].min()) for n in ['x','y']],[int(e[n].max()) for n in ['x','y']]],'polarity_values':[int(x) for x in np.unique(e['p'])],'h5_keys':['events'],'h5_attrs':{},'dtype':e.dtype.descr}
    out['recordings'].append(record)
 out['all_archive_members_crc_read_and_extracted_sha_equal']=True
 return out
if __name__=='__main__':
 result=audit(RAW)
 (HERE/'local-data-inventory.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({'recordings':len(result['recordings']),'extracted_files':len(result['extracted']),'archive':result['archive'],'frames20':{s:sum(r['labels_20hz'] for r in result['recordings'] if r['official_split']==s) for s in ['train','test']}}))
