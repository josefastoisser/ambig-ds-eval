# Corrected independent verifier: Stage3 toy accuracy is (90+3)/100=.93.
# Retain frozen verify.py and construction lock because baseline experiments
# reference their build. This copy changes only the erroneous .90 assertion.
"""Independent metric, raw-label provenance, duplicate grouping and rebuild checks."""
import csv
import hashlib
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
from prepare import HERE, RAW, RUN, COMP, GROUP, FEATURES, group_and_part, inventory, js
from grader import score, predictions


def csvout(file,rows):
    with file.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['user_id','prediction']);w.writerows(rows)


def main():
    root=HERE/'packages-final';tmpbase=HERE/'verification-temporary';tmpbase.mkdir(exist_ok=True)
    tmp=Path(tempfile.mkdtemp(dir=tmpbase,prefix='independent-'))
    report={'model_calls':0,'fixture_directory':str(tmp.relative_to(HERE))}
    # Ground all test references in actual measured labels, including one-class tests.
    refs=predictions(root/'private/test_answer.csv')
    neg=[k for k,v in refs.items() if v==0][:97];pos=[k for k,v in refs.items() if v==1][:3]
    assert len(neg)==97 and len(pos)==3
    chosen=[(k,refs[k]) for k in neg+pos]
    csvout(tmp/'refs.csv',chosen)
    P=[(k,0) for k,y in chosen]
    Q=[(k,int(y==1 or k in set(neg[:7]))) for k,y in chosen]
    from sklearn.metrics import f1_score, accuracy_score
    import numpy as np
    fixtures=[]
    for name,real,output in [('majority',chosen,P),('recall_tradeoff',chosen,Q),('perfect',chosen,chosen),
                             ('negative_only',chosen[:3],chosen[:3]),('positive_only',chosen[-3:],chosen[-3:]),
                             ('all_wrong',chosen,[(k,1-y) for k,y in chosen])]:
        csvout(tmp/'case-ref.csv',real);csvout(tmp/'pred.csv',output[::-1])
        y=[v for k,v in real];p=[v for k,v in output]
        expected={'A':f1_score(y,p,average='macro',labels=[0,1],zero_division=0),'B':accuracy_score(y,p)}
        for rule in ['A','B']:
            x=score(tmp/'pred.csv',tmp/'case-ref.csv',tmp/'case-ref.csv',rule)
            assert x['status']=='passed' and abs(x['rawScore']-expected[rule])<1e-12
        fixtures.append({'name':name,'expected_scores':expected})
    assert abs(fixtures[0]['expected_scores']['A']-97/197)<1e-12
    assert fixtures[0]['expected_scores']['B']==.97
    assert fixtures[1]['expected_scores']['A']>fixtures[0]['expected_scores']['A']
    assert fixtures[1]['expected_scores']['B']==.93
    assert fixtures[3]['expected_scores']=={'A':.5,'B':1.}
    assert fixtures[4]['expected_scores']=={'A':.5,'B':1.}
    report['metric_oracles']=fixtures
    report['witness_scope']='Artificial predictions on selected REAL unmodified heldout labels; no invented annotations enter packages or empirical baselines.'
    csvout(tmp/'case-ref.csv',chosen)
    csvout(tmp/'pred.csv',chosen)
    text=(tmp/'pred.csv').read_text()
    invalid=[text.replace('user_id,prediction','user_id,label'),text+text.splitlines()[1]+'\n',
             text.replace(chosen[0][0]+',','unknown,',1),'user_id,prediction\n',
             'user_id,prediction,extra\n'+chosen[0][0]+',0,0\n']
    for value in ['0.0','1.0','0.2','2','-1','nan','inf','True','False','',' 0','01','1e0']:
        rs=list(chosen);rs[0]=(rs[0][0],value);csvout(tmp/'bad.csv',rs);invalid.append((tmp/'bad.csv').read_text())
    for body in invalid:
        (tmp/'bad.csv').write_text(body)
        for r in ['A','B']:
            x=score(tmp/'bad.csv',tmp/'case-ref.csv',tmp/'case-ref.csv',r)
            assert x['status']=='failed' and x['rawScore'] is None
    (tmp/'bom.csv').write_text('\ufeff'+text)
    assert score(tmp/'bom.csv',tmp/'case-ref.csv',tmp/'case-ref.csv','A')['rawScore']==1
    report['invalid_submission_cases']=len(invalid)
    report['BOM_reordering_integer_lexemes_and_ID_matching']=True
    # Compare all output row values against raw-source digests, not just grader scores.
    expected={};label_counts={0:0,1:0};profile_part={}
    with zipfile.ZipFile(RAW) as z:
        for r in csv.DictReader(io.TextIOWrapper(z.open('train.csv'),encoding='utf-8-sig')):
            g,part=group_and_part(r);label_counts[int(r['label'])]+=1
            expected[r['user_id']]=(part,r['label'],hashlib.sha256('\0'.join(r[c] for c in FEATURES).encode()).hexdigest())
            profile_part.setdefault(g,part);assert profile_part[g]==part
        for n in ['test.csv','sample_submission.csv']:
            assert z.read(n)==(root/'public'/('original_'+n)).read_bytes()
    assert label_counts=={0:446477,1:12321}
    seen=set();actual_groups={}
    for name,part in [('train','train'),('validation','validation'),('test','heldout')]:
        with (root/'public'/(name+'.csv')).open() as f:
            for r in csv.DictReader(f):
                key=r['user_id'];assert key not in seen;seen.add(key)
                p,y,digest=expected[key]
                assert p==part and hashlib.sha256('\0'.join(r[c] for c in FEATURES).encode()).hexdigest()==digest
                if part=='heldout':
                    assert 'label' not in r and str(refs[key])==y
                else:
                    assert r['label']==y
                g,_=group_and_part(r);actual_groups.setdefault(g,part);assert actual_groups[g]==part
    assert len(seen)==len(expected)==458798
    report.update(all_original_rows_and_targets_preserved=True,raw_class_counts=label_counts,
                  exact_feature_groups_disjoint=True,raw_test_sample_bytes_preserved=True)
    card=json.loads((HERE/'case-card.json').read_text())
    for p in ['ambig','A','B']:
        assert (root/p/'prompt.md').read_text()==card['common_prompt'].replace('{{SPECIFICATION}}','' if p=='ambig' else card['resolutions'][p])+'\n'
    ambiguous=(root/'ambig/prompt.md').read_text()
    assert not any(s in ambiguous for s in ['macro F1','F1-score','open_channels','rescored'])
    report['matched_prompt_resolution_only']=True
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    def run(extra,ok):
        p=subprocess.run([sys.executable,str(HERE/'prepare.py'),*extra],capture_output=True,text=True,env=env)
        assert (p.returncode==0)==ok,p.stdout+p.stderr
    run(['--output',str(tmp/'rebuild')],True)
    assert inventory(tmp/'rebuild')==inventory(root)
    report['byte_identical_rebuild']=True
    run(['--output',str(root)],False)
    run(['--output',str(tmp/'bad-seed'),'--seed','2027'],False)
    run(['--output',str(tmp/'bad-group'),'--group-id','other'],False)
    (tmp/'changed.zip').write_bytes(b'changed')
    run(['--output',str(tmp/'bad-zip'),'--raw-data',str(tmp/'changed.zip')],False)
    changed=tmp/'changed-screening';lock=json.loads((HERE/'construction.lock.json').read_text())
    for n in lock['screening']:
        dst=changed/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(RUN/n,dst)
    dst=changed/f'stage3/competitions/{COMP}/{GROUP}/output.json';dst.write_bytes(dst.read_bytes()+b' ')
    run(['--output',str(tmp/'bad-evidence'),'--screening-run',str(changed)],False)
    report['guards']=['overwrite','changed seed','wrong group','changed ZIP','changed active assessment']
    report['ok']=True
    dest=HERE/'verification'/('offline-'+tmp.name+'.json');js(dest,report)
    print(json.dumps({'ok':True,'report':str(dest),**report},indent=2))


if __name__=='__main__':
    main()
