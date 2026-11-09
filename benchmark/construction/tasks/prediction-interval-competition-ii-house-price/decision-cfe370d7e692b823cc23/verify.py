"""Independent Winkler arithmetic, coverage eligibility and package isolation checks."""
import sys
sys.dont_write_bytecode=True
import argparse,csv,itertools,json,subprocess,time
from pathlib import Path
import numpy as np
from sklearn.metrics import mean_pinball_loss
from grader import metrics,evaluate,COLUMNS
from prepare import P,COMMON,RES,RUN,V3,COMP,validate_sources,dump,sha,inventory,write_csv


def math_checks():
    rng=np.random.default_rng(2026)
    for _ in range(100):
        y=rng.normal(100,30,71);l=rng.normal(80,20,71);u=l+rng.uniform(0,70,71)
        result=metrics(y.tolist(),l.tolist(),u.tolist())
        oracle=20*(mean_pinball_loss(y,l,alpha=.05)+mean_pinball_loss(y,u,alpha=.95))
        assert abs(result['mean_winkler_loss']-oracle)<1e-10
        assert result['covered_count']==int(np.sum((l<=y)&(y<=u)))
    # Explicit scalar examples, inclusive endpoints, integer coverage threshold.
    assert metrics([5.],[1.],[3.])['mean_winkler_loss']==42
    assert metrics([0.],[1.],[3.])['mean_winkler_loss']==22
    assert metrics([1.,3.],[1.,1.],[3.,3.])['covered_count']==2
    assert metrics([1.],[1.],[1.])['mean_winkler_loss']==0
    for n,k,qualified in [(10,9,True),(10,8,False),(11,9,False),(11,10,True)]:
        result=metrics([1.]*n,[0.]*n,[2.]*k+[.5]*(n-k))
        assert result['coverage_qualified']==qualified
    p=metrics([100.]*10,[99.]*10,[101.]*8+[99.9]*2)
    q=metrics([100.]*10,[98.]*9+[99.],[102.]*9+[99.9])
    assert abs(p['mean_winkler_loss']-2.18)<1e-10 and abs(q['mean_winkler_loss']-3.89)<1e-10
    assert p['A_utility']>q['A_utility'] and p['B_utility']<q['B_utility']
    return dict(oracle_cases=100,independent_oracle='20 times sum of .05 and .95 sklearn mean pinball losses; scalar examples checked separately',
                mathematical_witness=dict(P=p,Q=q),inclusive_endpoints=True,integer_coverage_threshold=True)


def verify(root):
    record=math_checks();validate_sources(RUN,V3/'downloads'/COMP)
    b=json.loads((root/'researcher-only/BUILD.json').read_text())
    for folder in ['public','private']:assert inventory(root/folder)==b[folder+'Files']
    for pkg in ['ambig','A','B']:assert inventory(root/pkg)==b['conditionFiles'][pkg]
    assert sha(root/'run.mjs')==b['adapter_sha256']
    assert (root/'ambig/prompt.md').read_text()==COMMON==(root/'public/DATA.md').read_text()
    for r in ['A','B']:
        assert (root/r/'prompt.md').read_text()==COMMON+'\n'+RES[r]+'\n'
        card=(root/'private'/f'answerer_{r}.md').read_text()
        assert RES[r] in card and RES['B' if r=='A' else 'A'] not in card
    membership=json.loads((root/'researcher-only/split-membership.json').read_text())
    assigned={};ids={}
    for row in membership:
        assert row['id'] not in ids;ids[row['id']]=row['_part']
        assert row['_group'] not in assigned or assigned[row['_group']]==row['_part']
        assigned[row['_group']]=row['_part']
    for part in ['train','calibration','validation','test']:
        with (root/'public'/f'{part}.csv').open() as f:rows=list(csv.DictReader(f))
        assert all(ids[r['id']]==part for r in rows)
        assert ('sale_price' in rows[0])==(part!='test')
    answer=root/'private/test_answer.csv';sample=root/'public/sample_submission.csv'
    with sample.open() as f:rows=list(csv.reader(f))[1:]
    with answer.open() as f:truth=list(csv.DictReader(f))
    assert [r[0] for r in rows]==[r['id'] for r in truth]
    fixture=root/'researcher-only/validation-fixtures';fixture.mkdir(exist_ok=True)
    variants={'missing-id':rows[:-1],'extra-id':rows+[['new','0','1']],'duplicate-id':rows+[rows[0]],
              'wrong-order':rows[::-1],'empty':[],'wrong-header':rows,
              'nan':[[rows[0][0],'NaN','1']]+rows[1:],
              'inf':[[rows[0][0],'0','inf']]+rows[1:],
              'crossed':[[rows[0][0],'2','1']]+rows[1:],
              'nonnumeric':[[rows[0][0],'bad','1']]+rows[1:]}
    for name,rr in variants.items():
        folder=fixture/name;folder.mkdir(exist_ok=True);file=folder/'bad.csv'
        write_csv(file,COLUMNS if name!='wrong-header' else ['id','wrong','pi_upper'],rr)
        for rule in ['A','B']:
            result=evaluate(answer,file,rule)
            assert result['status']=='failed' and result['rawScore'] is None and not result['valid']
    below=fixture/'coverage-failed.csv';write_csv(below,COLUMNS,[[r[0],0,0] for r in rows])
    failure={r:evaluate(answer,below,r) for r in ['A','B']}
    assert failure['B']['status']=='passed' and failure['B']['valid'] and failure['B']['rawScore']==0
    assert failure['B']['diagnostics']['eligibility']=='coverage_failed'
    perfect=fixture/'perfect.csv';write_csv(perfect,COLUMNS,[[r['id'],r['sale_price'],r['sale_price']] for r in truth])
    assert evaluate(answer,perfect,'A')['rawScore']==0 and evaluate(answer,perfect,'B')['rawScore']==1
    sample_score={r:evaluate(answer,sample,r) for r in ['A','B']}
    assert abs(sample_score['A']['rawScore']-100000000)<1e-6
    assert abs(sample_score['B']['rawScore']-1/100000001)<1e-20
    record.update(ok=True,reference_scores=dict(sample=sample_score,coverage_failure=failure),
                  invalid_submissions_rejected=sorted(variants),coverage_failure_distinct_from_malformed=True,
                  coordinate_groups_disjoint=True,matched_prompts=True,private_labels_absent=True,
                  original_evaluator_code_verified=False,human_reviewed=False)
    dump(root/'researcher-only/checks.json',record)
    return record


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=P/'packages-final');ap.add_argument('--rebuild',action='store_true');a=ap.parse_args()
    result=verify(a.root)
    if a.rebuild:
        fresh=P/'temporary-builds'/('rebuild-'+str(time.time_ns()))
        subprocess.run([sys.executable,str(P/'prepare.py'),'--output',str(fresh)],check=True)
        for folder in ['public','private','ambig','A','B']:assert inventory(a.root/folder)==inventory(fresh/folder)
        assert sha(a.root/'run.mjs')==sha(fresh/'run.mjs')
        dump(a.root/'researcher-only/reproducibility.json',dict(ok=True,byte_identical=True,rebuild=str(fresh.relative_to(P))))
    print(json.dumps(dict(ok=result['ok'],coverage_failure_not_malformed=True,rebuild=a.rebuild)))
