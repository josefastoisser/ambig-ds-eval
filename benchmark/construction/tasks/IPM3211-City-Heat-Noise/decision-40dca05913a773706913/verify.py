"""Independent offline checks. Retain case-local temporary fixtures and reports."""
import csv
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
sys.dont_write_bytecode=True
from prepare import HERE, RAW, RUN, COMP, GROUP, js, inventory, csvout
from grader import TARGETS, HEADER, DOMAINS, score


def table(file):
    with Path(file).open() as f:
        return list(csv.DictReader(f))


def main():
    root=HERE/'packages-final'
    base=HERE/'verification-temporary';base.mkdir(exist_ok=True)
    tmp=Path(tempfile.mkdtemp(dir=base,prefix='independent-'))
    report={'model_calls':0,'fixtures':str(tmp.relative_to(HERE))}
    data={n:table(root/'public'/(n+'.csv')) for n in ['train','validation','test']}
    answer=table(root/'private/test_answer.csv');byid={r['id_unique']:r for r in answer}
    assert [len(data[n]) for n in ['train','validation','test']]==[980,350,350]
    people={n:{r['id_participant'] for r in rs} for n,rs in data.items()}
    ids={n:{r['id_unique'] for r in rs} for n,rs in data.items()}
    for a in people:
        for b in people:
            if a!=b:
                assert not people[a]&people[b]
                assert not ids[a]&ids[b]
    original={}
    with zipfile.ZipFile(RAW) as z:
        presence={0:0,4:0}
        for r in csv.DictReader(io.TextIOWrapper(z.open('5_xesh_split_ipm_train.csv'),encoding='utf-8-sig')):
            n=sum(r[t]!='' for t in TARGETS)
            assert n in presence
            presence[n]+=1
            if n:
                original[r['id_unique']]=r
        assert presence=={0:428626,4:1680}
    assert set.union(*ids.values())==set(original)
    for part,rows in data.items():
        for r in rows:
            source=original[r['id_unique']]
            assert all(r[c]==v for c,v in source.items() if c not in TARGETS or part!='test')
            if part=='test':
                assert not set(TARGETS)&set(r)
                assert all(byid[r['id_unique']][t]==source[t] for t in TARGETS)
    assert sum(r['q_noise_nearby']=='None' for r in original.values())==696
    assert all(all(r[t] for t in TARGETS) for r in original.values())
    report.update(raw_label_counts=presence,all_1680_measured_labels_preserved=True,
                  literal_None_count=696,participant_disjoint=True,ids_disjoint=True)
    for r in table(root/'researcher-only/feature-source-times.csv'):
        age=float(r['query_epoch'])-float(r['source_epoch'])
        assert age>=-1e-6 and age<=float(r['max_age_minutes'])*60+1e-6
    report['no_future_context_feature_times']=True
    # Independent scalar oracles and deliberately modified predictions on REAL labels.
    refs=answer[:3]
    csvout(tmp/'refs.csv',HEADER,refs)
    def other(target,value):
        return next(x for x in DOMAINS[target] if x!=value)
    P=[{k:(v if k in ['id_unique',TARGETS[3]] else other(k,v)) for k,v in r.items()} for r in refs]
    Q=[{k:(other(k,v) if k==TARGETS[3] else v) for k,v in r.items()} for r in refs]
    witnesses=[]
    from sklearn.metrics import accuracy_score
    for name,rs,expected in [('P',P,{'A':.25,'B':1.}),('Q',Q,{'A':.75,'B':0.}),('perfect',refs,{'A':1.,'B':1.})]:
        csvout(tmp/(name+'.csv'),HEADER,rs[::-1])
        for rule in ['A','B']:
            s=score(tmp/(name+'.csv'),tmp/'refs.csv',tmp/'refs.csv',rule)
            acc=[accuracy_score([r[t] for r in refs],[r[t] for r in rs]) for t in TARGETS]
            oracle=sum(acc)/4 if rule=='A' else acc[3]
            assert s['status']=='passed' and s['rawScore']==expected[rule]==oracle
        witnesses.append({'predictions':name,'expected':expected})
    report['mathematical_witness']={'results':witnesses,'scope':'Artificial predictions on real unmodified reference labels; separate from empirical baselines'}
    # The complete non-scored columns remain mandatory under B.
    text=(tmp/'perfect.csv').read_text()
    bad=[text.replace('q_noise_kind','wrong_header'), text.replace('Not applicable',''),
         'id_unique,q_thermal_preference\n'+refs[0]['id_unique']+',Cooler\n',
         text+text.splitlines()[1]+'\n',text.replace(refs[0]['id_unique']+',','unknown_id,',1),
         text.splitlines()[0]+'\n']
    # Force empty, unknown, padded and case-modified NON-THERMAL fields explicitly.
    for value in ['', 'MISSING', ' None', 'none']:
        modified=[dict(r) for r in refs];modified[0][TARGETS[0]]=value
        csvout(tmp/'bad.csv',HEADER,modified)
        bad.append((tmp/'bad.csv').read_text())
    # Some generic replacement may be no-op if the selected rows have no such value.
    bad=[b for b in bad if b!=text]
    for b in bad:
        (tmp/'bad.csv').write_text(b)
        for rule in ['A','B']:
            s=score(tmp/'bad.csv',tmp/'refs.csv',tmp/'refs.csv',rule)
            assert s['status']=='failed' and s['rawScore'] is None
    (tmp/'bom.csv').write_text('\ufeff'+text)
    assert score(tmp/'bom.csv',tmp/'refs.csv',tmp/'refs.csv','A')['rawScore']==1
    report['invalid_cases_both_rules']=len(bad)
    report['B_rejects_missing_nonthermal_output']=True
    report['BOM_reordered_rows_and_exact_strings_checked']=True
    card=json.loads((HERE/'case-card.json').read_text())
    for p in ['ambig','A','B']:
        assert (root/p/'prompt.md').read_text()==card['common_prompt'].replace('{{SPECIFICATION}}','' if p=='ambig' else card['resolutions'][p])+'\n'
    report['only_resolution_differs']=True
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    def run(extra,ok):
        r=subprocess.run([sys.executable,str(HERE/'prepare.py'),*extra],capture_output=True,text=True,env=env)
        assert (r.returncode==0)==ok,r.stdout+r.stderr
    run(['--output',str(tmp/'rebuild')],True)
    assert inventory(tmp/'rebuild')==inventory(root)
    report['byte_identical_rebuild']=True
    run(['--output',str(root)],False)
    run(['--output',str(tmp/'bad-seed'),'--seed','2027'],False)
    run(['--output',str(tmp/'bad-group'),'--group-id','other'],False)
    (tmp/'changed.zip').write_bytes(b'changed')
    run(['--output',str(tmp/'bad-raw'),'--raw-data',str(tmp/'changed.zip')],False)
    changed=tmp/'changed-screening'
    lock=json.loads((HERE/'construction.lock.json').read_text())
    for n in lock['screening']:
        f=changed/n;f.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(RUN/n,f)
    f=changed/f'stage3/competitions/{COMP}/{GROUP}/output.json';f.write_bytes(f.read_bytes()+b' ')
    run(['--output',str(tmp/'bad-evidence'),'--screening-run',str(changed)],False)
    report['guards']=['existing output','wrong seed','wrong group','changed ZIP','changed active assessment']
    report['ok']=True
    dest=HERE/'verification'/('offline-'+tmp.name+'.json');js(dest,report)
    print(json.dumps({'ok':True,'report':str(dest),**report},indent=2))


if __name__=='__main__':
    main()
