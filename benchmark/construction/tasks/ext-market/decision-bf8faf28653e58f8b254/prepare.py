"""Build a disclosed weighted/macro F1 reconstruction on unchanged real labels."""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import sys
import zipfile
sys.dont_write_bytecode=True

HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
COMP='ext-market';GROUP='decision-bf8faf28653e58f8b254'
RUN=V3/'RQ1/results/screening-2022-2023-sol-4000-prepared-20261101T162155Z/batch-1'
RAW=V3/'RQ1/data/downloads-2022-2023/ext-market/ext-market.zip'
CATEGORICAL=['RSI_signal','Stoch_O_signal','ichimoku_c_signal','fibonacci_signal','Bollinger_signal','exchange']
MARKET='s&p500_move_15m'


def sha(file):
    h=hashlib.sha256()
    with Path(file).open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):
            h.update(b)
    return h.hexdigest()


def js(file,x):
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n')


def inventory(root):
    return {str(f.relative_to(root)):{'sha256':sha(f),'bytes':f.stat().st_size} for f in sorted(root.rglob('*')) if f.is_file()}


def profile(row,features):
    return hashlib.sha256(('ext-market-profile-v1\0'+'\0'.join(row[c] for c in features)).encode()).hexdigest()


def choose(row,index,features,seed=2026):
    g=profile(row,features)
    h=hashlib.sha256(f'ext-market-cohort-v1\0{seed}\0{g}'.encode()).digest()
    if int.from_bytes(h[:8],'big')%20:
        return None
    # A context proxy, not a verified timestamp. Numeric canonicalization merges
    # equivalent representations and all signed zeros.
    move=float(row[MARKET]);move=0. if move==0 else move
    context=hashlib.sha256(('ext-market-context-v1\0'+move.hex()).encode()).hexdigest()
    bucket=int.from_bytes(hashlib.sha256(f'ext-market-split-v1\0{seed}\0{context}'.encode()).digest()[:8],'big')%5
    part='train' if bucket<3 else 'validation' if bucket==3 else 'heldout'
    key='r-'+hashlib.sha256(f'ext-market-id-v1\0{seed}\0{index}'.encode()).hexdigest()
    return key,context,g,part


def csvout(file,header,rows):
    with file.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(header);w.writerows(rows)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--screening-run',type=Path,default=RUN)
    ap.add_argument('--group-id',default=GROUP)
    ap.add_argument('--raw-data',type=Path,default=RAW)
    ap.add_argument('--output',type=Path,default=HERE/'packages-final')
    ap.add_argument('--seed',type=int,default=2026)
    a=ap.parse_args();root=a.output.resolve()
    assert a.seed==2026 and a.group_id==GROUP,'Review changed seed/identity'
    assert root.is_relative_to(HERE) and not root.exists(),'Output must be fresh and decision-local'
    lock=json.loads((HERE/'construction.lock.json').read_text())
    for n,h in lock['materials'].items():assert sha(HERE/n)==h,'Changed construction: '+n
    for n,h in lock['inputs'].items():assert sha(HERE/n)==h,'Changed frozen source: '+n
    for n,h in lock['screening'].items():assert sha(a.screening_run/n)==h,'Changed active evidence: '+n
    assert sha(a.raw_data)==lock['raw_sha256'],'Changed raw ZIP'
    evidence=json.loads((HERE/'sources/evidence.json').read_text());assessment=json.loads((HERE/'sources/assessment.json').read_text())
    index=json.loads((a.screening_run/f'stage2/competitions/{COMP}/groups.json').read_text())
    assert assessment['group_id']==evidence['decision_group']['group_id']==GROUP
    assert assessment['competition_id']==evidence['competition_id']==COMP
    assert sum(g['group_id']==GROUP for g in index['groups'])==1
    selected=collections.defaultdict(list);raw_counts=collections.Counter();counts=collections.defaultdict(collections.Counter)
    raw_members={};features=None
    with zipfile.ZipFile(a.raw_data) as z:
        assert sorted(z.namelist())==['sample_submission.csv','test.csv','train/train.csv']
        for name in z.namelist():
            h=hashlib.sha256()
            with z.open(name) as f:
                for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
            raw_members[name]={'sha256':h.hexdigest(),'bytes':z.getinfo(name).file_size}
        reader=csv.DictReader(io.TextIOWrapper(z.open('train/train.csv'),encoding='utf-8-sig'))
        features=[c for c in reader.fieldnames if c!='result']
        assert len(features)==38 and not any('date' in c.lower() or 'time' in c.lower() for c in features)
        for i,r in enumerate(reader):
            assert r['result'] in ['0','1','2'];raw_counts[r['result']]+=1
            choice=choose(r,i,features,a.seed)
            if choice:
                key,context,g,part=choice
                for c in features:
                    assert r[c]!=''
                    if c not in CATEGORICAL:assert math.isfinite(float(r[c]))
                counts[part][r['result']]+=1
                selected[part].append((key,context,g,i,[r[c] for c in features],r['result']))
        assert dict(raw_counts)=={'0':102402,'1':262220,'2':2970465}
        # Gates are declared before empirical modeling; do not search seeds for gains.
        assert all(counts[p][c]>=100 for p in ['train','validation','heldout'] for c in ['0','1','2']),'Rare-class support insufficient; review required'
        for d in ['public','private','researcher-only','ambig','A','B']:(root/d).mkdir(parents=True)
        pub,private,research=[root/d for d in ['public','private','researcher-only']]
        membership=[];context_parts={};profile_parts={}
        for part,records in selected.items():
            records.sort(key=lambda r:r[0]) # Raw file is label sorted; do not leak it.
            for key,context,g,i,x,y in records:
                context_parts.setdefault(context,part);profile_parts.setdefault(g,part)
                assert context_parts[context]==profile_parts[g]==part
                membership.append([key,i,context,g,part])
            if part=='heldout':
                csvout(pub/'test.csv',['id']+features,([key]+x for key,ctx,g,i,x,y in records))
                csvout(private/'test_answer.csv',['id','result'],([key,y] for key,ctx,g,i,x,y in records))
                csvout(pub/'sample_submission.csv',['id','result'],([key,'2'] for key,ctx,g,i,x,y in records))
            else:
                csvout(pub/(part+'.csv'),['id']+features+['result'],([key]+x+[y] for key,ctx,g,i,x,y in records))
        csvout(research/'split-membership.csv',['id','source_row','market_context_group','profile_group','partition'],sorted(membership))
        for name in ['test.csv','sample_submission.csv']:(pub/('original_'+name)).write_bytes(z.read(name))
    card=json.loads((HERE/'case-card.json').read_text())
    (pub/'DATA.md').write_text(card['public_data_documentation']+'\n');(pub/'ATTRIBUTION.md').write_text(card['attribution']+'\n')
    for p in ['ambig','A','B']:
        (root/p/'prompt.md').write_text(card['common_prompt'].replace('{{SPECIFICATION}}','' if p=='ambig' else card['resolutions'][p])+'\n')
        js(root/p/'manifest.json',{'package':p,'group_id':GROUP,'public_source':'../public','private_source':'../private','submission_columns':['id','result'],'ready':True})
    shutil.copyfile(HERE/'grader.py',private/'grader.py')
    for r in ['A','B']:
        (private/f'grade_{r}.py').write_text(f"from grader import main\nif __name__ == '__main__':\n    main('{r}')\n")
        (private/f'answerer_{r}.md').write_text(card['answerer_common'].replace('{{RULE}}',card['resolutions'][r])+'\n')
    shutil.copyfile(HERE/'adapter.mjs',root/'run.mjs')
    js(research/'case-card.json',card);js(research/'sources.json',json.loads((HERE/'sources/source-audit.json').read_text()))
    js(research/'data-audit.json',{'raw_rows':sum(raw_counts.values()),'raw_class_counts':dict(raw_counts),'cohort_modulus':20,
        'cohort_rows':sum(sum(c.values()) for c in counts.values()),'cohort_selection':'Target-blind profile hash, approximately 5 percent',
        'partitions':{p:{'rows':sum(c.values()),'support':dict(c),'context_groups':sum(v==p for v in context_parts.values())} for p,c in counts.items()},
        'raw_order':'Sorted by result; opaque IDs and ID-sorted output remove ordinal cue',
        'chronological_validation':'Unavailable: no timestamp/instrument ID. Same numeric market-move value stays together as a conservative proxy, not proof of temporal independence.',
        'duplicate_policy':'Full raw audit found no exact profiles. Any identical profile would be selected and assigned together.',
        'raw_train_id':'Absent; opaque local IDs map privately to original row positions','labels':'Unchanged three-class labels; no collapsing, augmentation, correction or class rebalancing'})
    n=sum(counts['heldout'].values());p2=counts['heldout']['2']/n;f2=2*p2/(1+p2)
    js(research/'checks.json',{'sample_expected_scores':{'A':p2*f2,'B':f2/3},'template':'Constant class 2; no test-label use in choice'})
    js(research/'BUILD.json',{'competition_id':COMP,'group_id':GROUP,'seed':a.seed,'ready':True,'blockers':[],'n_test':n,'raw_sha256':sha(a.raw_data),
        'raw_members':raw_members,'construction_lock_sha256':sha(HERE/'construction.lock.json'),'construction_materials':lock['materials'],'adapter_sha256':sha(HERE/'adapter.mjs'),
        'publicFiles':inventory(pub),'privateFiles':inventory(private),'conditionFiles':{p:inventory(root/p) for p in ['ambig','A','B']},'researcherFiles':inventory(research),
        'python':sys.version.split()[0],'dependencies':{'prepare_grade':'Python >=3.11 standard library','runner':'Local RQ2 Node >=24.14'},
        'build_time_status':{'prepared':True,'runner_checked':False,'empirical_check_completed':False,'human_reviewed':False}})
    print(json.dumps({'prepared':True,'output':str(root),'partitions':{p:dict(c) for p,c in counts.items()}}))


if __name__=='__main__':main()
