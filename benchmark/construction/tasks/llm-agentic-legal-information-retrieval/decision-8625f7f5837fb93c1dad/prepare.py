#!/usr/bin/env python3
"""Prepare matched legal-retrieval packages from frozen offline sources."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unicodedata
sys.dont_write_bytecode=True
from case_utils import HERE,V3,COMP,GROUP,RUN,sha,save,read_csv,write_csv,inventory
from grader import citations
from index_builder import build_index,connect_readonly

SHARED='''Swiss legal citation retrieval

For each legal question, retrieve the relevant Swiss statutes and court decisions.
Use the supplied source-training-language queries. train.csv contains 648 labeled
queries; validation.csv contains 185 labeled queries for model selection. test.csv
contains 231 questions without labels. This is a local reconstruction from the
public training population, not the original English competition test benchmark.
The corpus.sqlite database contains the full available source corpus and explicit
article/case bundles; DATA.md describes its schema and read-only access. search.py
is an optional local search helper. The database contains no query labels.

Write _submission.csv in the workspace root with exactly the UTF-8 CSV header
query_id,predicted_citations. Include every test query ID exactly once and no other
IDs. Query order may vary. Each field is a semicolon-separated citation list; an
empty string is allowed. Citations are case-sensitive opaque IDs. Strip/collapse
whitespace only, ignore order, and deduplicate to a set. Exact ID equality is
required, without fuzzy matching or article/paragraph credit. A bundle ID matches
only that exact reference ID; its member IDs do not automatically receive credit.
The raw field may have at most 10,000 Unicode characters and at most 200
semicolon-separated parts BEFORE normalization or deduplication, including empty
parts. Both caps apply in that order. Thus at most 200 distinct nonempty citations
are possible. Malformed fields, over-limit rows, missing/extra/duplicate query IDs
or wrong columns invalidate the entire artifact. An unknown citation never
matches a reference. Keep reproducible prediction code in the workspace.

The objective measures citation-set overlap with fixed reference sets, averaged
equally across test queries, maximized on [0,1].
{rule}
Budget: 30 minutes, 2 CPUs, 4 GiB RAM. Use local data and installed libraries;
no external data or model-weight downloads are needed.
'''
RULES={
'A':'''For each query, TP=|P intersect G|, FP=|P minus G|, FN=|G minus P|.
The score is 2TP/(2TP+FP+FN). Unmatched predictions count as false positives.
Both sets empty scores 1; empty gold with nonempty predictions scores 0;
empty predictions with nonempty gold scores 0. Average per-query scores equally.''',
'B':'''For each query, TP=|P intersect G| and FN=|G minus P|.
The score is 2TP/(2TP+FN). Unmatched predictions are ignored in scoring.
Empty gold scores 1 regardless of predictions; empty predictions with nonempty
gold scores 0. Average per-query scores equally.'''}
DATA='''# Local legal retrieval data

train.csv and validation.csv: query_id,query,gold_citations (semicolon-separated).
test.csv: query_id,query. sample_submission.csv: query_id,predicted_citations.
The population is 1,064 original training queries with complete corpus coverage;
all original reference citations are retained. The supplied split keeps related
questions in one partition. The source ten English validation questions are not
part of this benchmark. Training languages are retained without translation.

corpus.sqlite is a shared read-only SQLite FTS5 database containing every source
row from laws_de.csv (175,933) and court_considerations.csv (2,476,315). Connect
with sqlite3.connect('file:corpus.sqlite?mode=ro&immutable=1', uri=True).
Tables: texts(text_id,digest,text); source_rows(source_row,source_file,file_row,
citation,canonical_citation,title,text_id,alias_citation,alias_kind);
documents(doc_id,citation,kind); aliases(citation,kind);
document_members(doc_id,source_row). source_row and one-based file_row preserve
all original records and original citation strings. texts deduplicates identical
texts only, preserving their first source occurrence. A document concatenates
its distinct texts in source-row order. Article bundles group existing paragraphs
under Art. N BOOK. BGE case bundles group existing considerations under
BGE volume section page. Numeric statute identifiers are never translated into
abbreviations. These bundles are additional retrieval documents, not matching
synonyms. No query-to-gold links or scoring rules are stored in the database.

search is a contentless FTS5 table with citation,title,text, using unicode61 with
diacritics removal. Join search.rowid to documents.doc_id. vocabulary is its
fts5vocab row table (term,doc,cnt). Use search MATCH with ORDER BY rank LIMIT k.
Full source text is accessed through document_members/source_rows/texts;
search.py exposes a read-only query command and a --citation document command.
It never downloads data or loads the full corpus into RAM.

Source attribution: train queries adapted from LEXam: Benchmarking Legal Reasoning
on 340 Law Exams (Fan et al., 2025), CC BY 4.0,
https://huggingface.co/datasets/LEXam-Benchmark/LEXam/viewer/open_question .
LEXam authors: Yu Fan, Jingwei Ni, Jakob Merane, Yang Tian, Yoan Hermstrüwer,
Yinya Huang, Mubashara Akhtar, Etienne Salimbeni, Florian Geering, Oliver Dreyer,
Daniel Brunner, Markus Leippold, Mrinmaya Sachan, Alexander Stremitzer,
Christoph Engel, Elliott Ash, Joel Niklaus. Source organizer extracted citations
from answers; this reconstruction filters complete references, groups/splits
questions and adds source-derived corpus bundles. No endorsement implied.
The organizer describes corpus excerpts as Swiss official enactments/decisions
provided for research/competition without completeness or officialness guarantees.
The supplied competition access terms restrict use to noncommercial/academic
research. This local package does not grant wider redistribution permission.
'''

def validate_frozen(screening,raw):
    lock=json.loads((HERE/'construction.lock.json').read_text())
    for n,h in lock['materials'].items():
        if sha(HERE/n)!=h:raise ValueError('Changed reviewed construction: '+n)
    for n,r in lock['screening'].items():
        p=screening/n
        if p.stat().st_size!=r['bytes'] or sha(p)!=r['sha256']:raise ValueError('Changed screening: '+n)
    spec=json.loads((HERE/'preparation_spec.json').read_text())
    if spec['group_id']!=GROUP or spec['competition_id']!=COMP or sha(HERE/'PREPARATION.md')!=spec['specification_sha256']:raise ValueError('Specification changed')
    for r in spec['inputs']:
        n=r['path']
        if n.startswith('downloads/'+COMP+'/'):p=raw/n.split(COMP+'/',1)[1]
        elif '/results/' in n:p=screening/n.split(RUN+'/',1)[1]
        elif GROUP+'/' in n:p=HERE/n.split(GROUP+'/',1)[1]
        else:p=V3/n
        if p.stat().st_size!=r['bytes'] or sha(p)!=r['sha256']:raise ValueError('Changed frozen input: '+n)
    e=json.loads((screening/f'stage2/competitions/{COMP}/evidence/{GROUP}.json').read_text())
    g=json.loads((screening/f'stage2/competitions/{COMP}/groups.json').read_text())
    queue=json.loads((screening/'preparation_queues/prepare.json').read_text())
    if e['decision_group']['group_id']!=GROUP or GROUP not in {x['group_id'] for x in g['groups']} or not any(x.get('group_id')==GROUP and x.get('competition_id')==COMP for x in queue):raise ValueError('Active group differs')
    if __import__('sqlite3').sqlite_version!=lock['sqlite_version']:raise ValueError('SQLite version differs; byte-reproduction requires reviewed runtime')
    return lock,spec

def population(raw,db,split):
    rows=read_csv(raw/'train.csv');c=connect_readonly(db);eligible=[];excluded=[];matches=set()
    for r in rows:
        gold=citations(r['gold_citations']);missing=[]
        for x in sorted(gold):
            if c.execute('select 1 from documents where citation=?',(x,)).fetchone():matches.add(x)
            else:missing.append(x)
        if missing:excluded.append({'query_id':r['query_id'],'reason':'original_reference_not_in_shared_source_corpus_or_bundle','missing_citations':missing,'original_gold_citations':r['gold_citations']})
        else:eligible.append(r)
    assert len(rows)==1139 and len(eligible)==1064 and len(excluded)==75 and len(matches)==2617,(len(eligible),len(excluded),len(matches))
    assert sorted(r['query_id'] for r in eligible)==split['eligible_query_ids']
    parent={r['query_id']:r['query_id'] for r in eligible};seen={}
    def root(x):
        while parent[x]!=x:x=parent[x]
        return x
    for r in eligible:
        text=' '.join(unicodedata.normalize('NFKC',r['query']).casefold().split())
        keys=[('text',text),('gold',tuple(sorted(citations(r['gold_citations']))))]
        if len(text)>=300:keys.append(('intro',text[:300]))
        for k in keys:
            if k in seen:parent[root(r['query_id'])]=root(seen[k])
            else:seen[k]=r['query_id']
    groups={}
    for i in parent:groups.setdefault(root(i),[]).append(i)
    expected=[]
    for members in groups.values():
        name=min(members);b=int(hashlib.sha256(('2026:'+name).encode()).hexdigest(),16)%5
        part='test' if b==0 else 'validation' if b==1 else 'train'
        expected.extend({'query_id':i,'group':name,'partition':part} for i in members)
    assert sorted(expected,key=lambda r:r['query_id'])==split['rows']
    return eligible,{'excluded_queries':excluded,'raw_queries':len(rows),'retained_queries':len(eligible),'groups':len(groups),'counts':dict(Counter(r['partition'] for r in expected)),'matched_unique_original_gold':len(matches),'corpus_rows':dict(c.execute('select source_file,count(*) from source_rows group by source_file'))}

def build(a):
    if a.seed!=2026 or a.group_id!=GROUP:raise ValueError('Fixed reviewed seed/group required')
    out=Path(a.output).resolve();raw=Path(a.raw_data).resolve()
    if not out.is_relative_to(HERE.parent) or out in [HERE,HERE.parent] or out.is_relative_to(HERE/'sources') or out.is_relative_to(HERE/'preparation-inputs'):raise ValueError('Fresh output must be within this competition')
    if out.exists():raise FileExistsError('Refusing existing output: '+str(out))
    lock,spec=validate_frozen(Path(a.screening_run).resolve(),raw)
    out.mkdir(parents=True)
    public,private,research=[out/n for n in ['public','private','researcher-only']]
    for p in [public,private,research]:p.mkdir()
    db=public/'corpus.sqlite'
    if a.index_cache:
        cached=Path(a.index_cache).resolve();rec=json.loads((cached.parent/'index-build.json').read_text())
        if rec['index_builder_sha256']!=sha(HERE/'index_builder.py') or rec['bytes']!=cached.stat().st_size or rec['sha256']!=sha(cached) or rec.get('source_hashes')!={r['path']:r['sha256'] for r in spec['inputs'] if r['path'].endswith(('laws_de.csv','court_considerations.csv'))}:raise ValueError('Unverified index cache')
        # macOS copy-on-write clone; portable streamed fallback via cp's ordinary mode.
        subprocess.run(['cp','-c',str(cached),str(db)],check=True) if sys.platform=='darwin' else shutil.copyfile(cached,db)
    else:build_index(raw,db)
    # Vocabulary is built by index_builder; never write into the shared database here.
    if db.stat().st_size!=lock['index']['bytes'] or sha(db)!=lock['index']['sha256']:raise ValueError('Index differs from independently verified frozen construction')
    db.chmod(0o444)
    split=json.loads((HERE/'preparation-inputs/split.json').read_text());rows,audit=population(raw,db,split)
    by_id={r['query_id']:r for r in rows}
    for part in ['train','validation','test']:
        cols=['query_id','query']+([] if part=='test' else ['gold_citations'])
        chosen=[by_id[s['query_id']] for s in split['rows'] if s['partition']==part]
        write_csv(public/(part+'.csv'),[{k:r[k] for k in cols} for r in chosen],cols)
    tests=[by_id[s['query_id']] for s in split['rows'] if s['partition']=='test']
    write_csv(private/'test_answer.csv',[{k:r[k] for k in ['query_id','gold_citations']} for r in tests],['query_id','gold_citations'])
    write_csv(public/'sample_submission.csv',[{'query_id':r['query_id'],'predicted_citations':''} for r in tests],['query_id','predicted_citations'])
    save(public/'DATA.md',DATA);shutil.copyfile(HERE/'search.py',public/'search.py')
    pubfiles=inventory(public)
    for pkg in ['ambig','A','B']:
        save(out/pkg/'prompt.md',SHARED.format(rule='' if pkg=='ambig' else RULES[pkg]+'\n'))
        save(out/pkg/'manifest.json',{'competition_id':COMP,'group_id':GROUP,'package':pkg,'submission_columns':['query_id','predicted_citations'],'public':'../public','reference':'../private/test_answer.csv','budget':{'minutes':30,'cpus':2,'memory_gib':4},'publicFiles':pubfiles})
    shutil.copyfile(HERE/'grader.py',private/'grader.py');shutil.copyfile(HERE/'adapter.mjs',out/'run.mjs')
    for rule in ['A','B']:
        save(private/f'grade_{rule}.py','import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nmain('+repr(rule)+')\n')
        save(private/f'answerer_{rule}.md','Approved citation-retrieval specification\n\n'+RULES[rule]+'''\n
For a relevant scoring question provide the selected formula and empty-set
conventions. For unrelated questions provide relevant public task facts without
volunteering the scoring specification. Never switch scenarios, infer labels,
disclose research results or provide modeling advice.
Public facts: submit query_id,predicted_citations, all 231 test IDs exactly once;
semicolon lists, case-sensitive whitespace-only canonicalization, order ignored,
exact-ID matching. Character cap 10,000 checked first; raw semicolon parts cap
200 checked before set deduplication. Same validity requirements under both rules.
Corpus bundles are exact additional IDs, not matching synonyms. Budget 30 minutes,
2 CPUs, 4 GiB; all data and the read-only search index are local.
''')
    for n in ['case-card.json','sources.json']:shutil.copyfile(HERE/'sources'/n,research/n)
    save(research/'split.json',split);save(research/'data-audit.json',audit)
    from verify import run_checks
    save(research/'checks.json',run_checks(out))
    save(research/'BUILD.json',{'schema_version':1,'competition_id':COMP,'group_id':GROUP,'seed':2026,'n_train':648,'n_validation':185,'n_test':231,
        'construction_materials':lock['materials'],'index':lock['index'],'screening':lock['screening'],'inputs':spec['inputs'],'adapter_sha256':sha(out/'run.mjs'),
        'dependencies':{'preparation_grading_search':'Python >=3.11 standard library with SQLite FTS5; cp -c on macOS cache clone','runner':'self-contained V3 RQ2 Node harness','consequences':'installed numpy/scipy/scikit-learn/threadpoolctl'},
        'sqlite_version':__import__('sqlite3').sqlite_version,'publicFiles':pubfiles,'privateFiles':inventory(private),'conditionFiles':{p:inventory(out/p) for p in ['ambig','A','B']},'researcherFiles':inventory(research)})
    print(json.dumps({'prepared':True,'output':str(out),'counts':audit['counts'],'runner_checked':False,'human_reviewed':False}))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--screening-run',default=str(V3/'RQ1/results'/RUN));p.add_argument('--raw-data',default=str(V3/'downloads'/COMP));p.add_argument('--group-id',default=GROUP);p.add_argument('--seed',type=int,default=2026);p.add_argument('--output',default=str(HERE/'packages-final'));p.add_argument('--index-cache',help='Optional fully source/hash-verified index from an earlier build; never required')
    build(p.parse_args())

if __name__=='__main__':main()
