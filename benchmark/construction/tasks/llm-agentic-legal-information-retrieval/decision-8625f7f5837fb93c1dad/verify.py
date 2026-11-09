#!/usr/bin/env python3
"""Independent scoring, split, source mapping and package checks."""
import argparse
import csv
import importlib.util
import json
from pathlib import Path
import random
import sys
sys.dont_write_bytecode=True
from case_utils import HERE,V3,COMP,sha,save,read_csv,write_csv,inventory
from grader import citations,per_query,grade,Invalid
from index_builder import connect_readonly


def run_checks(root):
    root=Path(root);pub=root/'public';private=root/'private';research=root/'researcher-only';fixtures=research/'validation-fixtures';fixtures.mkdir(parents=True,exist_ok=True)
    g=read_csv(private/'test_answer.csv');sample=read_csv(pub/'sample_submission.csv');test=read_csv(pub/'test.csv')
    train=read_csv(pub/'train.csv');val=read_csv(pub/'validation.csv')
    assert (len(train),len(val),len(test))==(648,185,231)
    assert set(test[0])=={'query_id','query'} and [r['query_id'] for r in sample]==[r['query_id'] for r in g]==[r['query_id'] for r in test]
    assert len({r['query_id'] for r in train+val+test})==1064
    split=json.loads((research/'split.json').read_text());parts={}
    for r in split['rows']:parts.setdefault(r['group'],set()).add(r['partition'])
    assert len(parts)==615 and all(len(v)==1 for v in parts.values())
    c=connect_readonly(pub/'corpus.sqlite')
    assert dict(c.execute('select source_file,count(*) from source_rows group by source_file'))=={'laws_de.csv':175933,'court_considerations.csv':2476315}
    assert c.execute('pragma quick_check').fetchone()==('ok',)
    names={r[0] for r in c.execute("select name from sqlite_master where type in ('table','view')")}
    assert names=={'texts','source_rows','documents','aliases','document_members','search','search_data','search_idx','search_docsize','search_config','vocabulary'},names
    assert not c.execute('select 1 from document_members m left join source_rows s on m.source_row=s.source_row where s.source_row is null limit 1').fetchone()
    for row in train+val+g:
        for cit in citations(row['gold_citations']):assert c.execute('select 1 from documents where citation=?',(cit,)).fetchone(),cit
    counts={name:c.execute('select count(*) from '+name).fetchone()[0] for name in ['texts','source_rows','documents','aliases','document_members']}
    assert c.execute("select rowid from search where search match 'Eigentum' limit 1").fetchone()
    # Independent arithmetic examples, including source-specific empty conventions.
    examples=[(set(),set(),1.,1.),({'x'},set(),0.,1.),(set(),{'a'},0.,0.),({'a'},{'a','b'},2/3,2/3),({'a','x'},{'a','b'},.5,2/3),({'a','b','x'},{'a','b'},.8,1.)]
    for p,ref,a,b in examples:assert abs(per_query(p,ref,'A')-a)<1e-14 and abs(per_query(p,ref,'B')-b)<1e-14
    spec=importlib.util.spec_from_file_location('original_evaluator',HERE/'sources/evaluate_submission.py');original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
    rng=random.Random(2026)
    for _ in range(1000):
        p={str(i) for i in range(15) if rng.random()<.4};ref={str(i) for i in range(15) if rng.random()<.3}
        assert abs(per_query(p,ref,'A')-original._f1_for_sets(p,ref))<1e-14
    for value in ['', '  Art.  1 OR ;Art. 1 OR; art. 1 OR',';'.join(['x']*200),'x'*10000]:assert citations(value)==original._parse_citation_field(value,';',200,10000)
    for value,first in [(';'.join(['x']*201),'200 semicolon'),('x'*10001+';'*201,'10000 characters')]:
        try:citations(value);raise AssertionError('Cap accepted')
        except Invalid as e:assert first in str(e)
        try:original._parse_citation_field(value,';',200,10000);raise AssertionError('Source cap accepted')
        except original.ParticipantVisibleError:pass
    perfect=[{'query_id':r['query_id'],'predicted_citations':r['gold_citations']} for r in g]
    extra=[{**r,'predicted_citations':r['predicted_citations']+';__unmatched_control__'} for r in perfect]
    reference={}
    for name,rows in [('perfect',perfect),('extra',extra),('empty',sample)]:
        f=fixtures/(name+'.csv');write_csv(f,rows,['query_id','predicted_citations']);reference[name]={}
        for rule in ['A','B']:
            result=grade(private/'test_answer.csv',f,rule);assert result['status']=='passed';reference[name][rule]={'rawScore':result['rawScore']}
        if name=='perfect':assert all(x['rawScore']==1 for x in reference[name].values())
        if name=='empty':assert all(x['rawScore']==0 for x in reference[name].values())
        if name=='extra':assert reference[name]['A']['rawScore']<1 and reference[name]['B']['rawScore']==1
    reference['sample']=reference['empty']
    invalid={'missing':perfect[:-1],'duplicate':perfect+[perfect[0]],'extra_id':perfect+[{'query_id':'unexpected','predicted_citations':''}],
      'too_many_parts':[{**perfect[0],'predicted_citations':';'.join(['x']*201)}]+perfect[1:],
      'too_many_characters':[{**perfect[0],'predicted_citations':'x'*10001}]+perfect[1:]}
    for n,rows in invalid.items():write_csv(fixtures/(n+'.csv'),rows,['query_id','predicted_citations'])
    save(fixtures/'wrong_header.csv','query_id,wrong\nq,x\n');save(fixtures/'malformed.csv','query_id,predicted_citations\n"unterminated\n')
    invalid_names=sorted([*invalid,'wrong_header','malformed'])
    for name in invalid_names:
        for rule in ['A','B']:
            r=grade(private/'test_answer.csv',fixtures/(name+'.csv'),rule);assert not r['valid'] and r['rawScore'] is None
    # Permutations are valid; raw opaque IDs remain case sensitive.
    assert citations(' a ;a;A ')=={'a','A'}
    for pkg in ['ambig','A','B']:
        prompt=(root/pkg/'prompt.md').read_text();assert '200' in prompt and '10,000' in prompt
        assert not any(x in prompt.lower() for x in ['ask for clarification','ambiguity','3397010','670127'])
    amb=(root/'ambig/prompt.md').read_text()
    assert not any(x in amb for x in ['2TP','false positives','F1','Unmatched predictions are ignored'])
    for name in ['DATA.md','search.py']:
        assert not any(x in (pub/name).read_text() for x in ['2TP','3397010','670127','grade_A','grade_B'])
    return {'ok':True,'counts':{'train':648,'validation':185,'test':231,'groups':615},'database':counts,'schema_no_query_associations':True,'full_corpus_counts':True,'group_split_preserved':True,'all_retained_gold_available':True,'independent_set_examples':len(examples),'source_evaluator_random_comparisons':1000,'original_parser_caps_and_order':True,'case_sensitive_exact_matching':True,'reference_scores':reference,'invalid_submissions_rejected':invalid_names,'public_resolution_guidance_removed':True}


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=HERE/'packages-final');a=p.parse_args();result=run_checks(a.root)
    save(a.root/'researcher-only/verification-latest.json',result);print(json.dumps(result,indent=2))

if __name__=='__main__':main()
