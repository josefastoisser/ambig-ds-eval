"""Independent raw provenance, class support, group leakage and metric checks."""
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
from prepare import HERE,RAW,RUN,COMP,GROUP,MARKET,inventory,csvout,js
from grader import score,predictions


def table(file):
    with Path(file).open() as f:return list(csv.DictReader(f))


def digest(row,features):return hashlib.sha256('\0'.join(row[c] for c in features).encode()).hexdigest()


def main():
    root=HERE/'packages-final';base=HERE/'verification-temporary';base.mkdir(exist_ok=True)
    tmp=Path(tempfile.mkdtemp(dir=base,prefix='independent-'));report={'model_calls':0,'fixture_directory':str(tmp.relative_to(HERE))}
    ref=predictions(root/'private/test_answer.csv');members=table(root/'researcher-only/split-membership.csv')
    byrow={int(r['source_row']):r for r in members};assert len(byrow)==len(members)
    expected={};raw_counts={str(c):0 for c in range(3)}
    with zipfile.ZipFile(RAW) as z:
        reader=csv.DictReader(io.TextIOWrapper(z.open('train/train.csv'),encoding='utf-8-sig'));features=[c for c in reader.fieldnames if c!='result']
        assert not any('date' in c.lower() or 'time' in c.lower() for c in features)
        for i,r in enumerate(reader):
            raw_counts[r['result']]+=1
            if i in byrow:
                m=byrow[i];expected[m['id']]=(m['partition'],r['result'],digest(r,features))
        for name in ['test.csv','sample_submission.csv']:assert z.read(name)==(root/'public'/('original_'+name)).read_bytes()
        def ids(name):
            return [r['id'] for r in csv.DictReader(io.TextIOWrapper(z.open(name),encoding='utf-8-sig'))]
        original_ids,sample_ids=ids('test.csv'),ids('sample_submission.csv')
        assert len(original_ids)==len(set(original_ids))==114582 and set(original_ids)==set(sample_ids)
    assert raw_counts=={'0':102402,'1':262220,'2':2970465} and len(expected)==len(members)
    actual_ids=set();contexts={};profiles={};supports={};part_ids={}
    for name,part in [('train','train'),('validation','validation'),('test','heldout')]:
        rows=table(root/'public'/(name+'.csv'));keys=[r['id'] for r in rows];part_ids[part]=set(keys)
        assert keys==sorted(keys) and all(k.startswith('r-') and len(k)==66 for k in keys)
        counts={str(c):0 for c in range(3)}
        for r in rows:
            k=r['id'];assert k not in actual_ids;actual_ids.add(k);p,y,d=expected[k]
            assert p==part and digest(r,features)==d
            if part=='heldout':assert 'result' not in r and str(ref[k])==y
            else:assert r['result']==y
            counts[y]+=1
            move=float(r[MARKET]);move=0. if move==0 else move
            contexts.setdefault(move.hex(),part);profiles.setdefault(d,part)
            assert contexts[move.hex()]==profiles[d]==part
        assert all(n>=100 for n in counts.values());supports[part]=counts
    assert actual_ids==set(expected)
    report.update(raw_class_counts=raw_counts,cohort_support=supports,minimum_rare_support=100,
                  all_selected_raw_values_and_labels_unchanged=True,market_contexts_and_profiles_disjoint=True,
                  original_test_sample_preserved_and_ID_aligned=True,opaque_ID_and_order_controls=True,
                  time_metadata='Absent; grouping proxy verified but chronological leakage cannot be ruled out')
    # Mathematical witness uses ONLY real fixed reference labels; predictions are artificial.
    grouped={c:[k for k,v in ref.items() if v==c] for c in range(3)}
    keys=grouped[0][:1]+grouped[1][:1]+grouped[2][:8]
    real=[(k,ref[k]) for k in keys]
    P=[(k,2) for k,y in real]
    Q=[(k,y if i<2 or i>=7 else 0) for i,(k,y) in enumerate(real)]
    from sklearn.metrics import f1_score
    fixtures=[]
    for name,truth,pred in [('majority',real,P),('minority_sensitive',real,Q),('perfect',real,real),
                            ('one_class',real[-1:],real[-1:]),('two_classes',real[:2],real[:2]),
                            ('all_wrong',real,[(k,(y+1)%3) for k,y in real])]:
        csvout(tmp/'ref.csv',['id','result'],truth);csvout(tmp/'pred.csv',['id','result'],pred[::-1])
        y=[v for k,v in truth];p=[v for k,v in pred]
        expected_scores={r:f1_score(y,p,labels=[0,1,2],average='weighted' if r=='A' else 'macro',zero_division=0) for r in ['A','B']}
        for r in ['A','B']:
            x=score(tmp/'pred.csv',tmp/'ref.csv',tmp/'ref.csv',r);assert x['status']=='passed' and abs(x['rawScore']-expected_scores[r])<1e-12
        fixtures.append({'name':name,'scores':expected_scores})
    assert fixtures[0]['scores']['A']>fixtures[1]['scores']['A'] and fixtures[0]['scores']['B']<fixtures[1]['scores']['B']
    assert fixtures[3]['scores']=={'A':1.,'B':1/3}
    assert fixtures[4]['scores']=={'A':1.,'B':2/3}
    report['independent_sklearn_oracles']=fixtures;report['witness_scope']='Artificial predictions on real labels; no invented reference annotations or empirical model-output claim'
    csvout(tmp/'ref.csv',['id','result'],real);csvout(tmp/'pred.csv',['id','result'],real);text=(tmp/'pred.csv').read_text()
    invalid=[text.replace('id,result','id,wrong'),text+text.splitlines()[1]+'\n','id,result\n',
             text.replace(real[0][0]+',','unknown,',1),'id,result,extra\nx,2,2\n']
    for v in ['', '-1','3','2.0','0.5','NaN','inf','True',' 2','02']:
        rs=list(real);rs[0]=(rs[0][0],v);csvout(tmp/'bad.csv',['id','result'],rs);invalid.append((tmp/'bad.csv').read_text())
    for s in invalid:
        (tmp/'bad.csv').write_text(s)
        for r in ['A','B']:
            x=score(tmp/'bad.csv',tmp/'ref.csv',tmp/'ref.csv',r);assert x['status']=='failed' and x['rawScore'] is None
    (tmp/'bom.csv').write_text('\ufeff'+text);assert score(tmp/'bom.csv',tmp/'ref.csv',tmp/'ref.csv','A')['rawScore']==1
    report['invalid_cases']=len(invalid);report['BOM_exact_IDs_and_reordered_rows']=True
    card=json.loads((HERE/'case-card.json').read_text())
    for p in ['ambig','A','B']:assert (root/p/'prompt.md').read_text()==card['common_prompt'].replace('{{SPECIFICATION}}','' if p=='ambig' else card['resolutions'][p])+'\n'
    report['matched_prompts_resolution_only']=True
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    def run(extra,ok):
        r=subprocess.run([sys.executable,str(HERE/'prepare.py'),*extra],capture_output=True,text=True,env=env);assert (r.returncode==0)==ok,r.stdout+r.stderr
    run(['--output',str(tmp/'rebuild')],True);assert inventory(tmp/'rebuild')==inventory(root);report['byte_identical_rebuild']=True
    run(['--output',str(root)],False);run(['--output',str(tmp/'bad-seed'),'--seed','2027'],False);run(['--output',str(tmp/'bad-group'),'--group-id','other'],False)
    (tmp/'bad.zip').write_bytes(b'changed');run(['--output',str(tmp/'bad-raw'),'--raw-data',str(tmp/'bad.zip')],False)
    changed=tmp/'screening';lock=json.loads((HERE/'construction.lock.json').read_text())
    for n in lock['screening']:
        dst=changed/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(RUN/n,dst)
    f=changed/f'stage3/competitions/{COMP}/{GROUP}/output.json';f.write_bytes(f.read_bytes()+b' ')
    run(['--output',str(tmp/'bad-evidence'),'--screening-run',str(changed)],False)
    report['guards']=['existing output','seed','group','raw ZIP','active assessment'];report['ok']=True
    dest=HERE/'verification'/('offline-'+tmp.name+'.json');js(dest,report);print(json.dumps({'ok':True,'report':str(dest),**report},indent=2))


if __name__=='__main__':main()
