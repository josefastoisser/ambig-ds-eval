"""Case-local streamed I/O; no corpus is loaded into a Python collection."""
import csv
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
COMP='llm-agentic-legal-information-retrieval'
GROUP='decision-8625f7f5837fb93c1dad'
RUN='community-2026-batch-05'

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()

def save(p,v):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(v if isinstance(v,str) else json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')

def read_csv(p):
    with Path(p).open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))

def write_csv(p,rows,cols):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols,lineterminator='\n');w.writeheader();w.writerows(rows)

def inventory(p):
    p=Path(p);out={}
    for f in sorted(p.rglob('*')):
        if f.is_symlink():raise ValueError('Symlink asset')
        if f.is_file():out[f.relative_to(p).as_posix()]={'bytes':f.stat().st_size,'sha256':sha(f)}
    return out
