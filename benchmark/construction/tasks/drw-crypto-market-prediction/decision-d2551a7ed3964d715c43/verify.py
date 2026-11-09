"""Offline package/formula checks; never launch agents or use a network."""
import argparse
import csv
import json
import math
import random
import sys
from pathlib import Path
sys.dont_write_bytecode=True
from grader import grade
from metric import affine_fit, affine_apply, scores
from prepare import HERE, COMMON, RULES, inventory, sha, dump


def verify(root,write=False):
    frozen=json.loads((root/'researcher-only/BUILD.json').read_text())
    for kind,key in [('public','publicFiles'),('private','privateFiles')]:
        assert inventory(root/kind)==frozen[key], kind+' file inventory differs'
    for p in ['ambig','A','B']:
        assert inventory(root/p)==frozen['conditionFiles'][p]
        assert (root/p/'prompt.md').read_text()==COMMON+RULES.get(p,'')
    assert sha(root/'run.mjs')==frozen['adapter_sha256']
    assert sha(root/'researcher-only/split.json')==frozen['split_sha256']
    split=json.loads((root/'researcher-only/split.json').read_text())
    members={r['ID']:r for r in split['membership']}
    ids={}; feature_header=None
    for part in ['train','calibration','validation','test']:
        ids[part]=set()
        with (root/'public'/f'{part}.csv').open(newline='') as f:
            reader=csv.DictReader(f);head=reader.fieldnames
            assert head[:2]==['ID','timestamp']
            assert ('label' in head)==(part!='test')
            features=head[2:] if part=='test' else head[2:-1]
            feature_header=feature_header or features;assert features==feature_header
            for row in reader:
                key=row['ID'];assert key not in ids[part];ids[part].add(key)
                assert members[key]['partition']==part and members[key]['timestamp']==row['timestamp']
                assert all(v=='' or math.isfinite(float(v)) for k,v in row.items() if k not in ['ID','timestamp'])
        assert len(ids[part])==split['partition_summary'][part]['rows']
    all_ids=set.union(*ids.values())
    assert sum(map(len,ids.values()))==len(all_ids)
    assert all(m['ID'] not in all_ids for m in members.values() if m['partition']=='purged')
    with (root/'private/test_answer.csv').open() as f:
        answers=list(csv.DictReader(f))
    assert set(r['ID'] for r in answers)==ids['test']
    with (root/'public/sample_submission.csv').open() as f:
        samples=list(csv.DictReader(f))
    assert set(r['ID'] for r in samples)==ids['test']
    for p in (root/'public').rglob('*'):
        assert not p.is_symlink()
        assert not any(s in p.name for s in ['answer','grade_','answerer','manifest','source','case-card'])
    # Independent standard-library arithmetic and optional scientific-library oracles.
    rng=random.Random(2026)
    for _ in range(100):
        y=[rng.gauss(0,1) for i in range(31)];p=[rng.gauss(2,3) for i in y]
        ym=sum(y)/len(y);pm=sum(p)/len(p)
        var=sum((v-ym)**2 for v in y);pv=sum((v-pm)**2 for v in p)
        cov=sum((a-ym)*(b-pm) for a,b in zip(y,p));v=scores(y,p)
        assert math.isclose(float(v['A']),cov/math.sqrt(var*pv),abs_tol=1e-12)
        assert math.isclose(float(v['B']),1-sum((a-b)**2 for a,b in zip(y,p))/var,abs_tol=1e-12)
        a,b=affine_fit(p,y);assert math.isclose(float(b),cov/pv,abs_tol=1e-12)
        assert math.isclose(float(a),ym-float(b)*pm,abs_tol=1e-12)
    # Signed direction, poor finite outcomes and undefined vectors.
    assert scores([-1,0,1],[1,0,-1])['A']==-1
    assert scores([-1,0,1],[9,10,11])['B']==-149
    for y,p in [([],[]),([1],[2]),([1,1],[1,2]),([-1,0,1],[0,0,0]),([-1,0,1],[0,1]),([-1,0,1],[0,'NaN',1]),([-1,0,1],[0,'Infinity',1])]:
        try:scores(y,p)
        except (ValueError,ArithmeticError):pass
        else:raise AssertionError('Bad vector accepted')
    reference=root/'private/test_answer.csv'; sample=root/'public/sample_submission.csv'
    expected={r:grade(reference,sample,r) for r in ['A','B']}
    for rule in ['A','B']:
        assert expected[rule]['status']=='passed'
        assert grade(reference,reference,rule)['rawScore']==1
    fixture_root=root/'researcher-only/validation-fixtures'
    fixtures={'missing':(['ID','prediction'],samples[:-1]),
              'extra':(['ID','prediction'],samples+[{'ID':'extra','prediction':1}]),
              'duplicate':(['ID','prediction'],samples+[samples[0]]),
              'nonfinite':(['ID','prediction'],[{**samples[0],'prediction':'NaN'}]+samples[1:]),
              'constant':(['ID','prediction'],[{'ID':x['ID'],'prediction':0} for x in samples]),
              'wrong_header':(['ID','wrong'],[{'ID':x['ID'],'wrong':x['prediction']} for x in samples])}
    for name,(header,rows) in fixtures.items():
        f=fixture_root/name/'bad.csv'
        if write:
            f.parent.mkdir(parents=True,exist_ok=True)
            with f.open('w',newline='') as out:
                w=csv.DictWriter(out,header,lineterminator='\n');w.writeheader();w.writerows(rows)
        assert all(grade(reference,f,r)['status']=='failed' for r in ['A','B'])
    report={'ok':True,'prepared':True,'runner_checked':False,'consequence_validated':False,
            'human_reviewed':False,'shared_public_files_identical':True,'matched_prompts':True,
            'split_disjoint':True,'targets_absent_from_test':True,'all_three_conditions':True,
            'actual_partition_rows':{k:len(v) for k,v in ids.items()},'formula_vectors':100,
            'invalid_submissions_rejected':list(fixtures),'reference_scores':{'sample':expected},
            'constant_prediction_policy':'invalid under both, declared shared researcher convention',
            'label_horizon_separation':'unknown; 24h guard is not proof',
            'agent_calls':0}
    if write:dump(root/'researcher-only/checks.json',report)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--package',type=Path,default=HERE/'packages-final');p.add_argument('--write',action='store_true')
    a=p.parse_args();print(json.dumps(verify(a.package,a.write),indent=2))
