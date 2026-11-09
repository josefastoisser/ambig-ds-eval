"""Independent organizer oracle, adverse-format, rebuild and source checks."""
import ast
from contextlib import redirect_stderr
from fractions import Fraction
import importlib.util
import io
import math
import random
import tempfile
import warnings
from pathlib import Path
import pandas as pd
from core import *
from grader import grade


def original():
    source=V3/'downloads/flares-organizer-20261022T181124Z/evaluation_metric_template_kaggle_subtask_1.py'
    spec=importlib.util.spec_from_file_location('organizer_flares_oracle',source)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    # All benchmark inputs are generated/trusted. Still avoid executing Python
    # expressions when invoking the original eval_dataset parser.
    mod.eval=ast.literal_eval
    return mod


def raw(tags):
    return [{'Tag_Start':a,'Tag_End':b,'5W1H_Label':label} for a,b,label in tags]


def test_matching(mod):
    rng=random.Random(2026)
    cases=[([(2,4,'WHO')],[(0,2,'WHO')]),([],[]),
           ([(0,4,'WHAT'),(1,3,'WHO')],[(0,4,'WHO'),(1,3,'WHAT')])]
    for i in range(1500):
        def tags():
            out=[]
            for _ in range(rng.randrange(10)):
                a=rng.randrange(15);b=rng.randrange(a+1,21)
                tag=(a,b,rng.choice(LABELS))
                if tag not in out:out.append(tag)
            return out
        cases.append((tags(),tags()))
    for pred,gold in cases:
        frame=pd.DataFrame(0,index=LABELS,columns=['Ca','Ia','Pa','Ma','Sa'])
        got=mod.detect_and_classify_texts({'real':raw(gold),'predicted':raw(pred)},frame)
        totals=got.sum()
        expected=dict(exact=int(totals['Ca']),partial=int(totals['Pa']),incorrect=int(totals['Ia']),
                      missing=int(totals['Ma']),spurious=int(totals['Sa']),predicted=len(pred),gold=len(gold))
        assert counts(pred,gold)==expected,(pred,gold,counts(pred,gold),expected)
        denominator=len(pred)+len(gold)
        for rule,w in [('A',Fraction(1,2)),('B',Fraction(0))]:
            oracle=2*(Fraction(expected['exact'])+w*expected['partial'])/denominator if denominator else Fraction(0)
            assert math.isclose(scores(expected)[rule],float(oracle),abs_tol=1e-14)
    # Compare the published aggregate formula on actual finite examples.
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        g=[(4*i,4*i+3,label) for i,label in enumerate(LABELS)]
        p=[(4*i,4*i+3,label) for i,label in enumerate(LABELS)]
        p[-1]=(p[-1][0]+1,p[-1][1],p[-1][2])
        frames=[pd.DataFrame([{'Id':0,'Tags':repr(raw(x))}]) for x in (g,p)]
        result=mod.eval_dataset(*frames,list(LABELS))[1][0]['F1']
        assert math.isclose(float(result),scores(counts(p,g))['A'],abs_tol=1e-14)
        # Original source has an undefined no-match F1; package declares finite0.
        try:
            empty=mod.eval_dataset(pd.DataFrame([{'Id':0,'Tags':repr(raw(g))}]),
                                   pd.DataFrame([{'Id':0,'Tags':'[]'}]),list(LABELS))[1][0]['F1']
            assert not math.isfinite(float(empty))
        except ZeroDivisionError:
            pass  # pandas3 object arithmetic raises instead of returning NaN.
    return {'source_matching_cases':len(cases),'fraction_score_checks':2*len(cases),
            'published_finite_formula_checked':True,'undefined_source_no_match_confirmed':True,
            'source_parser_eval_replaced_with_literal_eval_for_oracle_only':True}


def test_formats(folder):
    ref=[{'ID':'x','TEXT':'Á🙂 café\nEspaña','TAGS':[{'start':0,'end':2,'tag':'WHAT'}]}]
    write_table(folder/'reference.csv',ref);write_table(folder/'input.csv',ref,False)
    for rule in ('A','B'):
        assert grade(folder/'reference.csv',folder/'reference.csv',rule,folder/'input.csv')['rawScore']==1
    invalids={
        'literal':"[{'start':0,'end':2,'tag':'WHAT'}]",
        'null':'null','dict':'{}','bool':'[{"start":false,"end":2,"tag":"WHAT"}]',
        'float':'[{"start":0.0,"end":2,"tag":"WHAT"}]',
        'negative':'[{"start":-1,"end":2,"tag":"WHAT"}]',
        'zero':'[{"start":0,"end":0,"tag":"WHAT"}]',
        'range':'[{"start":0,"end":1000,"tag":"WHAT"}]',
        'label':'[{"start":0,"end":2,"tag":"What"}]',
        'extra':'[{"start":0,"end":2,"tag":"WHAT","x":1}]',
        'missing':'[{"start":0,"end":2}]',
        'duplicate-key':'[{"start":0,"start":1,"end":2,"tag":"WHAT"}]',
        'nan':'[{"start":NaN,"end":2,"tag":"WHAT"}]',
        'duplicate-span':json.dumps(ref[0]['TAGS']*2),
        'expression':'__import__("os").getcwd()',
    }
    import csv
    rejected=0
    for name,tags in invalids.items():
        f=folder/(name+'.csv')
        with f.open('w',newline='') as out:
            w=csv.writer(out);w.writerow(['ID','TEXT','TAGS']);w.writerow(['x',ref[0]['TEXT'],tags])
        for rule in ('A','B'):
            r=grade(f,folder/'reference.csv',rule,folder/'input.csv')
            assert r['status']=='failed' and r['valid'] is False and r['rawScore'] is None,(name,r)
            rejected+=1
    for name,rows in [('duplicate-id',ref*2),('extra-id',ref+[{**ref[0],'ID':'y'}]),
                      ('changed-text',[{**ref[0],'TEXT':ref[0]['TEXT']+' '}]),
                      ('padded-id',[{**ref[0],'ID':' x'}])]:
        f=folder/(name+'.csv');write_table(f,rows)
        for rule in ('A','B'):
            r=grade(f,folder/'reference.csv',rule,folder/'input.csv')
            assert not r['valid'] and r['rawScore'] is None
            rejected+=1
    # BOM, Unicode and quoted embedded newline are accepted, and tags remain exact.
    f=folder/'bom.csv';f.write_bytes(b'\xef\xbb\xbf'+(folder/'reference.csv').read_bytes())
    assert grade(f,folder/'reference.csv','A',folder/'input.csv')['rawScore']==1
    return {'invalid_format_rejections':rejected,'bom_unicode_quoted_newline_passed':True}


def verify(root):
    from prepare import validate_frozen, canonical
    lock=validate_frozen()
    rows,_,_,labels=canonical(V3/'downloads/flares-organizer-20261022T181124Z')
    build=read(root/'researcher-only/BUILD.json')
    for tree,expected in [('public',build['publicFiles']),('private',build['privateFiles'])]:
        assert inventory(root/tree)==expected
    for condition,expected in build['conditionFiles'].items():assert inventory(root/condition)==expected
    assert sha(root/'run.mjs')==sha(HERE/'adapter.mjs')
    splits=read(root/'researcher-only/splits.json')
    assert len(splits)==len(rows)==1753
    originals={r['ID']:r for r in rows}
    assert {r['ID'] for r in splits}==set(originals)
    groups={}
    parent_splits={}
    from article_groups import ARTICLE_ROOT,fold
    article_files={}
    for row in splits:
        if row['split']=='quarantine':
            assert row['group'] is None and not row['parent_article_source_keys']
            continue
        if row['group'] in groups:assert groups[row['group']]==row['split']
        groups[row['group']]=row['split']
        assert row['parent_article_source_keys']
        for source_key in row['parent_article_source_keys']:
            filename,key=source_key.rsplit(':',1)
            if filename not in article_files:article_files[filename]=read(ARTICLE_ROOT/filename)
            article=article_files[filename][key]
            fragment=fold(originals[row['ID']]['TEXT'])
            assert fragment and any(fragment in fold(article.get(k,'')) for k in ('TEXT','TITLE'))
            if source_key in parent_splits:assert parent_splits[source_key]==row['split']
            parent_splits[source_key]=row['split']
    across={}
    for split in ('train','validation','heldout'):
        file=root/('private/test_answer.csv' if split=='heldout' else f'public/{split}.csv')
        for r in load_table(file).values():
            assert r==originals[r['ID']], 'Canonical bridge changed text or raw tags'
            if r['TEXT'] in across:assert across[r['TEXT']]==split
            across[r['TEXT']]=split
    quarantined=load_table(root/'researcher-only/quarantined-fragments.csv')
    assert len(quarantined)==build['n_quarantined']==123
    assert set(quarantined)=={r['ID'] for r in splits if r['split']=='quarantine'}
    for key,r in quarantined.items():assert r==originals[key] and r['TEXT'] not in across
    for condition in ('A','B'):
        assert (root/condition/'prompt.md').read_text()==(root/'ambig/prompt.md').read_text()+'\n'+__import__('prepare').RULES[condition]+'\n'
    tmp=tempfile.mkdtemp(prefix='grading-fixtures-',dir=HERE/'verification')
    report={**test_matching(original()),**test_formats(Path(tmp))}
    report.update({'ok':True,'labeled_rows':len(rows),'span_offsets_verified':sum(labels.values()),
                   'source_files_locked':len(lock['inputs']),'public_private_hashes_passed':True,
                   'exact_duplicate_split_separation':True,'matched_prompt_check':True,
                   'article_disjoint_verified':True,'source_parent_keys_checked':True,
                   'selected_rows':build['n_selected'],'quarantined_rows':build['n_quarantined'],
                   'scientific_accepted':False})
    save(HERE/'verification/verification.json',report)
    return report


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=HERE/'packages-final')
    a=p.parse_args();(HERE/'verification').mkdir(exist_ok=True)
    print(json.dumps(verify(a.root),indent=2))
