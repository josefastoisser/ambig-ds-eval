#!/usr/bin/env python3
"""Stream-compare every raw record with DB text and independently audit alias links."""
import csv
import hashlib
import json
import re
import sys
import time
sys.dont_write_bytecode=True
from case_utils import HERE,V3,COMP,save
from index_builder import connect_readonly

def audit(db):
    c=connect_readonly(db);start=time.monotonic();counts={};h=hashlib.sha256()
    for name in ['laws_de.csv','court_considerations.csv']:
        actual=c.execute('''select s.file_row,s.citation,s.title,t.text,s.alias_citation from source_rows s
          join texts t on t.text_id=s.text_id where s.source_file=? order by s.file_row''',(name,))
        with (V3/'downloads'/COMP/name).open(encoding='utf-8',newline='') as f:
            n=0
            for n,r in enumerate(csv.DictReader(f),1):
                stored=next(actual);expected=(n,r['citation'],r.get('title',''),r['text'])
                assert stored[:4]==expected,(name,n)
                for value in [name,*expected]:
                    b=str(value).encode();h.update(len(b).to_bytes(8,'big'));h.update(b)
                canon=' '.join(r['citation'].split());alias=None
                if name=='laws_de.csv':
                    tokens=canon.split()
                    if len(tokens)>=3 and tokens[0]=='Art.':
                        alias=' '.join(tokens[:2]+tokens[4:] if len(tokens)>3 and tokens[2]=='Abs.' else tokens)
                else:
                    m=re.match(r'^BGE ([0-9]+) ([IVX]+[a-z]?) ([0-9]+)(?: |$)',canon)
                    if m:alias='BGE '+' '.join(m.groups())
                assert stored[4]==alias,(name,n,canon,stored[4],alias)
            assert next(actual,None) is None;counts[name]=n
    # Complete exact source-citation and alias-member links, in both directions.
    assert c.execute('''select count(*) from source_rows s where not exists
      (select 1 from document_members m join documents d on d.doc_id=m.doc_id where m.source_row=s.source_row and d.citation=s.canonical_citation)''').fetchone()[0]==0
    assert c.execute('''select count(*) from source_rows s where alias_citation is not null and not exists
      (select 1 from document_members m join documents d on d.doc_id=m.doc_id where m.source_row=s.source_row and d.citation=s.alias_citation)''').fetchone()[0]==0
    assert c.execute('''select count(*) from document_members m join documents d on d.doc_id=m.doc_id
      join source_rows s on s.source_row=m.source_row where d.citation!=s.canonical_citation and (s.alias_citation is null or d.citation!=s.alias_citation)''').fetchone()[0]==0
    return {'ok':True,'every_source_row_exactly_compared':True,'rows':counts,'independent_alias_parser':True,'exact_raw_and_alias_links':True,'streamed_logical_source_digest':h.hexdigest(),'elapsed_seconds':time.monotonic()-start,'no_gold_associations':True}

if __name__=='__main__':
    db=HERE/'packages-final/public/corpus.sqlite' if len(sys.argv)==1 else sys.argv[1]
    result=audit(db);save(HERE/'packages-final/researcher-only/full-corpus-audit.json',result);print(json.dumps(result,indent=2))
