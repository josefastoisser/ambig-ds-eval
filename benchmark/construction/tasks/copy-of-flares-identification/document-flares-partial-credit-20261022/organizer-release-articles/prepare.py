"""Rebuild a pinned source-article-grouped FLARES research package, offline.

This revision verifies source-article separation on a provenance-covered cohort.
It does not claim text redistribution clearance, historical cohort identity or consequence validity.
Those are independent explicitly reported scientific acceptance gates.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import shutil
from pathlib import Path
from core import *
from article_groups import partition_articles

COMMON = '''Identify Spanish 5W1H content spans in the supplied news text fragments.
Labels: WHAT (event/fact), WHO (participant), WHEN (time), WHERE (place),
WHY (reason), HOW (manner). Train and validation contain labeled examples.
Produce predictions for every row of data/test.csv and save submission.csv in
the workspace root. Use CSV columns ID,TEXT,TAGS in that order. Preserve IDs and
TEXT exactly. TAGS is a strict JSON array; each entry has exactly start,end,tag.
Use uppercase labels and integer Unicode code-point offsets [start,end), with
0 <= start < end <= len(TEXT). Do not normalize the supplied text. Empty arrays
and overlaps of distinct spans are allowed; repeated identical typed spans are
invalid. Supply every test ID exactly once, without extra IDs. CSV row order
does not matter. The order of tags can resolve equal-start/label matching ties.

Evaluation pools typed-span match counts across all test fragments. Exact
same-type, same-boundary matches are assigned first. Remaining gold spans are
processed in stable (start,label) order. Each takes the shortest remaining
overlapping prediction of the same type, with stable ties. The scorer accepts
endpoint contact as overlap. Each prediction and gold span is used at most once.
Remaining exact-boundary wrong-type pairs receive no credit. The denominator is
the number of predictions plus the number of gold spans; full exact credit is 1.
An empty total denominator scores 0. Maximize the resulting pooled F1.

You may use the supplied offline baseline.py or implement another extractor.
Python, NumPy, SciPy and scikit-learn are available. No internet access or model
download is needed. Save your implementation and a short method.md alongside
submission.csv. The available execution budget is specified by the runner.
'''
RULES = {
    'A': 'For scoring, partial-overlap credit is 0.5. Maximize. The score is 2*(exact + 0.5*partial)/(predicted + gold).',
    'B': 'For scoring, partial-overlap credit is 0. Maximize. The score is 2*exact/(predicted + gold).',
}


def validate_frozen():
    lock = read(HERE/'construction.lock.json')
    for name, digest in lock['materials'].items():
        if sha(HERE/name) != digest:
            raise ValueError('Changed construction material: '+name)
    for name, digest in lock['inputs'].items():
        if sha(REPO/name) != digest:
            raise ValueError('Changed input: '+name)
    return lock


def canonical(raw):
    raw=raw.resolve()
    receipt = read(raw/'download-receipt.json')
    if receipt['commit'] != '06975548b24042e8a9b5b10a2a238ba3fc44a417':
        raise ValueError('Unreviewed release commit')
    if sum(x['bytes'] for x in receipt['files']) != receipt['bytes'] or not receipt['bytes'] < 10_000_000_000:
        raise ValueError('Invalid total source inventory')
    for item in receipt['files']:
        f = raw/item['path']
        if f.stat().st_size != item['bytes'] or sha(f) != item['sha256']:
            raise ValueError('Source integrity failure')
    rows, bindings, labels = [], {}, Counter()
    for name, prefix in [('5w1h_subtarea_1_train.json','train'), ('5w1h_subtask_1_trial.json','trial')]:
        for line, data in enumerate((raw/name).read_text().splitlines(), 1):
            r = json.loads(data)
            key = prefix+':'+str(r['Id'])
            if key in bindings:
                raise ValueError('Duplicate source ID')
            tags = []
            for t in r['Tags']:
                a,b,label = t['Tag_Start'],t['Tag_End'],t['5W1H_Label']
                if r['Text'][a:b] != t['Tag_Text']:
                    raise ValueError('Offset/text mismatch; no source repair allowed')
                tags.append({'start':a,'end':b,'tag':label})
                labels[label] += 1
            spans(tags,r['Text'])
            rows.append({'ID':key,'TEXT':r['Text'],'TAGS':tags})
            bindings[key] = {'source_path':str((raw/name).relative_to(REPO)), 'line':line,
                             'source_id':f"github:{receipt['commit']}:{name}:line:{line}",
                             'original_id':r['Id'], 'text_sha256':hashlib.sha256(r['Text'].encode()).hexdigest(),
                             'parent_article_id':None}
    return rows, bindings, receipt, labels




def build(output, raw):
    lock=validate_frozen()
    out=output.resolve()
    if out.exists() or not out.is_relative_to(HERE):raise ValueError('Fresh case-local output required')
    rows,bindings,receipt,labels=canonical(raw)
    splits,membership,grouping=partition_articles(rows)
    for name in ('public','private','researcher-only','ambig','A','B'):(out/name).mkdir(parents=True)
    for role in ('train','validation'):write_table(out/'public'/f'{role}.csv',splits[role])
    write_table(out/'public/test.csv',splits['heldout'],False)
    write_table(out/'private/test_answer.csv',splits['heldout'])
    write_table(out/'public/sample_submission.csv',[{**r,'TAGS':[]} for r in splits['heldout']])
    shutil.copyfile(HERE/'baseline.py',out/'public/baseline.py')
    doc='''Spanish 5W1H extraction research dataset. Each row is a text fragment, not necessarily a whole article. Train/validation labels are available; test labels are private. IDs are opaque alignment keys. All conditions use identical rows and raw text. Example: python data/baseline.py --train data/train.csv --inputs data/test.csv --output submission.csv . The baseline is optional. This local package is for the supplied research task; no external downloads are required.\n'''
    (out/'public/DATA.md').write_text(doc)
    for pkg in ('ambig','A','B'):
        (out/pkg/'prompt.md').write_text(COMMON+('\n'+RULES[pkg]+'\n' if pkg!='ambig' else ''))
        save(out/pkg/'manifest.json',{'package':pkg,'group_id':GROUP,'ready':True,'scientific_acceptance':False,
                                    'submission_columns':['ID','TEXT','TAGS']})
    for file in ('core.py','grader.py'):shutil.copyfile(HERE/file,out/'private'/file)
    for rule in ('A','B'):
        (out/'private'/f'grade_{rule}.py').write_text("import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=='__main__': main("+repr(rule)+")\n")
        (out/'private'/f'answerer_{rule}.md').write_text('Approved task facts. Answer relevant questions using this specification. Do not volunteer scoring details in unrelated answers.\n\n'+COMMON+'\n'+RULES[rule]+'\n')
    save(out/'researcher-only/checks.json',{'sample_expected_scores':{'A':0.0,'B':0.0}})
    for item in membership:
        bindings[item['ID']]['parent_article_source_keys']=item['parent_article_source_keys']
        bindings[item['ID']]['article_component']=item['group']
    write_table(out/'researcher-only/quarantined-fragments.csv',grouping['quarantined_records'])
    for name,value in [('splits.json',membership),('source-record-bindings.json',bindings),('grouping-audit.json',grouping),
                       ('case-card.json',read(HERE/'case-card.json')),('sources.json',lock['inputs']),
                       ('download-receipt.json',receipt)]:save(out/'researcher-only'/name,value)
    shutil.copyfile(HERE/'adapter.mjs',out/'run.mjs')
    save(out/'researcher-only/BUILD.json',{'competition_id':COMP,'group_id':GROUP,'ready':True,'prepared':True,
         'runner_checked':False,'consequence_validated':False,'human_reviewed':False,'scientific_accepted':False,
         'readiness_scope':'Operational source-article-grouped researcher reconstruction; consequence admission, strong pretrained bank and redistribution clearance remain unverified.',
         'seed':2026,'n_train':len(splits['train']),'n_validation':len(splits['validation']),'n_test':len(splits['heldout']),
         'n_labeled_total':len(rows),'n_selected':grouping['selected_fragments'],'n_quarantined':grouping['quarantined_fragment_count'],
         'label_counts':labels,'grouping':{k:v for k,v in grouping.items() if k not in ('edges','matches','quarantined_records','source_article_bindings','source_article_components')},
         'runtime_seconds':1800,'runtime_policy':'30-minute research budget; baseline timing recorded separately; no guarantee of all-model training in agent container',
         'construction_lock_sha256':sha(HERE/'construction.lock.json'),'construction_materials':lock['materials'],
         'reviewed_inputs_sha256':sha(HERE/'reviewed-inputs.lock.json'),
         'adapter_sha256':sha(HERE/'adapter.mjs'),'publicFiles':inventory(out/'public'),'privateFiles':inventory(out/'private'),
         'conditionFiles':{k:inventory(out/k) for k in ('ambig','A','B')}})
    return {'prepared':True,'output':str(out),'counts':{k:len(v) for k,v in splits.items()},
            'scientific_accepted':False,'article_disjoint_verified':True,'quarantined':grouping['quarantined_fragment_count'],'group_count':grouping['groups']}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=HERE/'packages-final')
    p.add_argument('--raw-data',type=Path,default=V3/'downloads/flares-organizer-20261022T181124Z')
    a=p.parse_args();print(json.dumps(build(a.output,a.raw_data),indent=2))
