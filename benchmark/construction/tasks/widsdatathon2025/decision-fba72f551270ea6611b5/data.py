"""Read TRAIN_NEW only. XLSX values decoded directly from its XML without installs."""
import sys
sys.dont_write_bytecode=True
import csv,io,zipfile,xml.etree.ElementTree as ET,hashlib,collections
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
FILES={'labels':'TRAIN_NEW/TRAINING_SOLUTIONS.xlsx','categorical':'TRAIN_NEW/TRAIN_CATEGORICAL_METADATA_new.xlsx','quantitative':'TRAIN_NEW/TRAIN_QUANTITATIVE_METADATA_new.xlsx','connectomes':'TRAIN_NEW/TRAIN_FUNCTIONAL_CONNECTOME_MATRICES_new_36P_Pearson.csv'}
def xlsx(blob):
 with zipfile.ZipFile(io.BytesIO(blob)) as z:
  shared=[]
  if 'xl/sharedStrings.xml' in z.namelist():shared=[''.join(t.text or '' for t in x.findall('.//m:t',NS)) for x in ET.fromstring(z.read('xl/sharedStrings.xml'))]
  root=ET.fromstring(z.read('xl/worksheets/sheet1.xml'));rows=[]
  for row in root.findall('.//m:sheetData/m:row',NS):
   cells={}
   for c in row:
    ref=c.get('r');col=''.join(x for x in ref if x.isalpha());index=0
    for letter in col:index=index*26+ord(letter)-64
    value=c.find('m:v',NS);value=value.text if value is not None else ''
    if c.get('t')=='s':value=shared[int(value)]
    elif c.get('t')=='inlineStr':value=''.join(t.text or '' for t in c.findall('.//m:t',NS))
    if c.find('m:f',NS) is not None:raise ValueError('Unexpected formula in source data')
    cells[index-1]=value
   rows.append(cells)
  width=max(rows[0])+1;header=[rows[0].get(i,'') for i in range(width)]
  return header,[[r.get(i,'') for i in range(width)] for r in rows[1:]]
def table(z,name):
 header,rows=xlsx(z.read(name));assert header[0]=='participant_id';assert len({r[0] for r in rows})==len(rows) and all(r[0] for r in rows)
 return header,{r[0]:r[1:] for r in rows}
def load(raw):
 with zipfile.ZipFile(raw) as z:
  missing=set(FILES.values())-set(z.namelist())
  if missing:raise ValueError('Missing required TRAIN_NEW files: '+str(sorted(missing)))
  lh,labels=table(z,FILES['labels']);ch,categories=table(z,FILES['categorical']);qh,quantities=table(z,FILES['quantitative'])
  assert lh==['participant_id','ADHD_Outcome','Sex_F'];ids=sorted(labels);assert set(ids)==set(categories)==set(quantities)
  with z.open(FILES['connectomes']) as f:head=next(csv.reader(io.TextIOWrapper(f)))
  assert head[0]=='participant_id';assert len(head)==len(set(head))
  chunks=[]
  with z.open(FILES['connectomes']) as f:
   for chunk in pd.read_csv(f,dtype={c:('string' if c=='participant_id' else 'float32') for c in head},chunksize=64,keep_default_na=True):chunks.append(chunk)
  frame=pd.concat(chunks,ignore_index=True).set_index('participant_id');assert frame.index.is_unique and set(frame.index)==set(ids)
  X=frame.loc[ids].to_numpy(dtype=np.float32);del chunks,frame
  meta=np.array([[float(v) if v!='' else np.nan for v in quantities[i]+categories[i]] for i in ids],dtype=np.float64)
  y=np.array([[int(v) for v in labels[i]] for i in ids],dtype=np.int8);assert set(y.ravel())=={0,1}
  assert not np.isinf(X).any() and not np.isinf(meta).any()
  rawhash=[hashlib.sha256(x.tobytes()).hexdigest() for x in X]
  duplicates={h:[ids[j] for j,v in enumerate(rawhash) if v==h] for h,n in collections.Counter(rawhash).items() if n>1}
  if duplicates:raise ValueError('Duplicate connectome vectors require a grouped split review: '+str(duplicates))
  report={'n_participants':len(ids),'n_connectome_features':X.shape[1],'metadata_features':qh[1:]+ch[1:],'categorical_features':ch[1:],'joint_labels':dict(collections.Counter(''.join(map(str,r)) for r in y.tolist())),'connectome_missing':int(np.isnan(X).sum()),'metadata_missing':int(np.isnan(meta).sum()),'duplicate_connectome_groups':duplicates,'family_identifiers_available':False,'site_columns':[c for c in ch if 'Site' in c or 'Location' in c],'source_files':FILES,'train_old_used':False,'official_test_used':False,'xlsx_reader':'stdlib zipfile/XML cached cell values, no formulas; string IDs preserved'}
 return ids,meta,X,y,report,head[1:]
def split(ids,meta,y,names):
 ix=np.arange(len(ids));joint=y[:,0]*2+y[:,1];trv,test=train_test_split(ix,test_size=.2,random_state=2026,stratify=joint);train,val=train_test_split(trv,test_size=.25,random_state=2027,stratify=joint[trv]);parts={k:sorted(v.tolist()) for k,v in [('train',train),('validation',val),('test',test)]}
 audit={}
 for k,idx in parts.items():
  audit[k]={'count':len(idx),'joint_labels':dict(collections.Counter(''.join(map(str,r)) for r in y[idx].tolist())),'sites':{c:dict(collections.Counter(str(v) for v in meta[idx,names.index(c)].tolist())) for c in names if 'Site' in c or 'Location' in c}}
 assert not(set(train)&set(val) or set(train)&set(test) or set(val)&set(test))
 return parts,audit
