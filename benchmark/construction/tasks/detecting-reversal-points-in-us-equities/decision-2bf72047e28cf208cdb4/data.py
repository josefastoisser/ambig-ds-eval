"""Literal parsing, lossless typed features and chronological split; no downloads."""
import sys
sys.dont_write_bytecode=True
import csv,io,zipfile,collections,datetime,json
from pathlib import Path
import numpy as np
MEMBER='new_comptetition_data/train.csv'
NUMERIC=['momentum','ratio','sm_momentum','sm_ratio']
CLASSES=['None','H','L']
def load(raw):
 with zipfile.ZipFile(raw) as z:
  with z.open(MEMBER) as f:
   reader=csv.reader(io.TextIOWrapper(f,encoding='utf-8-sig',newline=''));header=next(reader);meta=['train_id','ticker_id','t','class_label'];boolean=[i for i,n in enumerate(header) if n not in meta+NUMERIC];names=[header[i] for i in boolean];numeric=[header.index(n) for n in NUMERIC];ids=[header.index(n) for n in meta]
   # Source count is audited before construction and frozen, not inferred by parsing missing labels.
   X=np.empty((2683,len(boolean)),dtype=np.bool_);rows=[];N=np.empty((2683,4),dtype=np.float64)
   for j,row in enumerate(reader):
    assert len(row)==len(header) and j<2683,'Changed source dimensions'
    vals=[row[i] for i in boolean];assert set(vals)<= {'True','False'},'Unknown Boolean encoding'
    X[j]=np.fromiter((v=='True' for v in vals),dtype=np.bool_,count=len(vals));N[j]=[float(row[i]) for i in numeric]
    Id,ticker,t,label=[row[i] for i in ids];assert label in CLASSES,'Missing or unknown reference label: '+repr(label)
    datetime.date.fromisoformat(t);rows.append({'id':Id,'ticker_id':ticker,'t':t,'class_label':label})
   assert len(rows)==2683 and np.isfinite(N).all()
 assert len({r['id'] for r in rows})==len(rows),'Duplicate ID'
 assert len({(r['ticker_id'],r['t']) for r in rows})==len(rows),'Duplicate ticker/date: group review required'
 assert set(r['class_label'] for r in rows)==set(CLASSES),'Genuine H/L examples required'
 return rows,X,N,names

def split(rows):
 dates=sorted({r['t'] for r in rows});first=dates[int(.6*len(dates))];second=dates[int(.8*len(dates))];d=datetime.date.fromisoformat;gap=datetime.timedelta(days=30)
 train_end=(d(first)-gap).isoformat();validation_end=(d(second)-gap).isoformat();membership=[]
 for r in rows:
  t=r['t'];membership.append('train' if t<train_end else 'validation' if first<=t<validation_end else 'test' if t>=second else 'purged')
 for subset in ['train','validation','test']:
  assert {r['class_label'] for r,s in zip(rows,membership) if s==subset}==set(CLASSES),'Genuine H/L absent in '+subset+'; stop without shifting boundaries'
 return membership,{'date_rule':'60% and 80% of distinct sorted global dates (floor), before labels or model outputs; 30 calendar days excluded before validation and test start; strict upper bound','validation_start':first,'test_start':second,'train_exclusive_end':train_end,'validation_exclusive_end':validation_end,'gap_days':30,'unique_dates':len(dates),'counts':{s:sum(v==s for v in membership) for s in ['train','validation','test','purged']},'class_counts':{s:dict(collections.Counter(r['class_label'] for r,v in zip(rows,membership) if v==s)) for s in ['train','validation','test','purged']},'limitations':'Source feature-generation and target-lookahead code are unavailable. Chronology, embargoes and train-only fitted transformations prevent construction/training leakage; causality of the supplied opaque precomputed features cannot be independently certified.'}
