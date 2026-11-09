"""Stream the entire frozen corpus into a deterministic disk-backed FTS5 index."""
import csv
import hashlib
import re
import sqlite3
from pathlib import Path

ARTICLE=re.compile(r'^(Art\. \S+)(?: Abs\. \S+)? (.+)$')
CASE=re.compile(r'^(BGE \d+ [IVX]+[a-z]? \d+)(?: |$)')

def canonical(s):return ' '.join(s.split())

def alias(citation,source):
    if source=='laws_de.csv':
        m=ARTICLE.fullmatch(citation)
        return (m[1]+' '+m[2],'article_bundle') if m else (None,None)
    m=CASE.match(citation)
    return (m[1],'case_bundle') if m else (None,None)

def connect_readonly(p):
    c=sqlite3.connect(Path(p).resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    c.execute('pragma cache_size=-65536');c.execute('pragma temp_store=FILE');c.execute('pragma query_only=ON')
    return c

def build_index(raw,out):
    out=Path(out)
    if out.exists():raise FileExistsError(out)
    c=sqlite3.connect(out)
    c.executescript('''
    PRAGMA page_size=4096; PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
    PRAGMA cache_size=-65536; PRAGMA temp_store=FILE; PRAGMA threads=2;
    CREATE TABLE texts(text_id INTEGER PRIMARY KEY,digest BLOB UNIQUE NOT NULL,text TEXT NOT NULL);
    CREATE TABLE source_rows(source_row INTEGER PRIMARY KEY,source_file TEXT NOT NULL,file_row INTEGER NOT NULL,
      citation TEXT NOT NULL,canonical_citation TEXT NOT NULL,title TEXT NOT NULL,text_id INTEGER NOT NULL,
      alias_citation TEXT,alias_kind TEXT,UNIQUE(source_file,file_row));
    ''')
    rowid=0;counts={}
    for name in ['laws_de.csv','court_considerations.csv']:
        with (Path(raw)/name).open(encoding='utf-8',newline='') as f:
            for n,r in enumerate(csv.DictReader(f),1):
                rowid+=1;t=r['text'];h=hashlib.sha256(t.encode()).digest()
                c.execute('INSERT OR IGNORE INTO texts(digest,text) VALUES(?,?)',(h,t))
                tid,existing=c.execute('SELECT text_id,text FROM texts WHERE digest=?',(h,)).fetchone()
                if existing!=t:raise ValueError('Text hash collision')
                cit=canonical(r['citation']);a,kind=alias(cit,name)
                c.execute('INSERT INTO source_rows VALUES(?,?,?,?,?,?,?,?,?)',(rowid,name,n,r['citation'],cit,r.get('title',''),tid,a,kind))
                if rowid%100000==0:c.commit();print('Source rows',rowid,flush=True)
            counts[name]=n
    c.commit()
    c.executescript('''
    CREATE INDEX source_citation ON source_rows(canonical_citation);
    CREATE INDEX source_alias ON source_rows(alias_citation);
    CREATE TABLE documents(doc_id INTEGER PRIMARY KEY,citation TEXT UNIQUE NOT NULL,kind TEXT NOT NULL);
    INSERT INTO documents(citation,kind) SELECT canonical_citation,'source' FROM source_rows
      GROUP BY canonical_citation ORDER BY MIN(source_row);
    CREATE TABLE aliases(citation TEXT PRIMARY KEY,kind TEXT NOT NULL) WITHOUT ROWID;
    INSERT INTO aliases SELECT alias_citation,alias_kind FROM source_rows WHERE alias_citation IS NOT NULL
      GROUP BY alias_citation ORDER BY MIN(source_row);
    INSERT OR IGNORE INTO documents(citation,kind) SELECT citation,kind FROM aliases ORDER BY citation;
    CREATE TABLE document_members(doc_id INTEGER NOT NULL,source_row INTEGER NOT NULL,PRIMARY KEY(doc_id,source_row)) WITHOUT ROWID;
    INSERT INTO document_members SELECT d.doc_id,s.source_row FROM source_rows s JOIN documents d ON d.citation=s.canonical_citation;
    INSERT OR IGNORE INTO document_members SELECT d.doc_id,s.source_row FROM source_rows s JOIN documents d ON d.citation=s.alias_citation;
    CREATE VIRTUAL TABLE search USING fts5(citation,title,text,content='',tokenize='unicode61 remove_diacritics 2');
    ''')
    c.commit()
    # Each document is assembled in source order, with identical text emitted once.
    # Only one document's text is resident in Python, never the complete corpus.
    cursor=c.execute('''SELECT d.doc_id,d.citation,s.title,t.text,t.text_id FROM documents d
      JOIN document_members m ON m.doc_id=d.doc_id JOIN source_rows s ON s.source_row=m.source_row
      JOIN texts t ON t.text_id=s.text_id ORDER BY d.doc_id,s.source_row''')
    current=None;seen=set();pieces=[];titles=[];citation='';n_docs=0
    def insert():
        c.execute('INSERT INTO search(rowid,citation,title,text) VALUES(?,?,?,?)',(current,citation,'\n'.join(titles),'\n'.join(pieces)))
    for did,cit,title,text,tid in cursor:
        if did!=current:
            if current is not None:
                insert();n_docs+=1
                if n_docs%100000==0:print('Indexed documents',n_docs,flush=True)
            current=did;citation=cit;seen=set();pieces=[];titles=[]
        if tid not in seen:seen.add(tid);pieces.append(text)
        if title and title not in titles:titles.append(title)
    if current is not None:insert()
    c.commit();c.execute("INSERT INTO search(search) VALUES('optimize')");c.commit()
    # Stable source order, stable schema/SQLite version: no clock or random metadata.
    c.execute('VACUUM')
    c.execute("CREATE VIRTUAL TABLE vocabulary USING fts5vocab(search,'row')");c.commit();c.close()
    out.chmod(0o444)
    return counts
