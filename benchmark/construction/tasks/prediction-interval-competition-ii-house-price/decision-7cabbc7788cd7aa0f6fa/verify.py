"""Frozen masks, exact raw rows, common loss and submission boundary checks."""
import argparse
import csv
import io
import json
import math
import sys
import zipfile
from pathlib import Path
import numpy as np
import pandas as pd
sys.dont_write_bytecode=True
from prepare import PAIR,RAW,COMP,SHARED,RULES,sha,dump,inventory,write_csv
from data import load_dataset,EXCLUDED
from grader import metrics,evaluate,losses

def independent_winkler(y,l,u):
    # Separate quantile pinball identity at q=.05 and q=.95.
    def pinball(q,r):return q*r if r>=0 else (q-1)*r
    return 20*(pinball(.05,y-l)+pinball(.95,y-u))

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=PAIR/'packages-final');root=p.parse_args().root.resolve()
    build=json.loads((root/'researcher-only/BUILD.json').read_text())
    for folder,key in [('public','publicFiles'),('private','privateFiles')]:assert inventory(root/folder)==build[key]
    for c in ['ambig','A','B']:
        assert inventory(root/c)==build['conditionFiles'][c]
        assert (root/c/'prompt.md').read_text()==SHARED+('\n'+RULES[c]+'\n' if c!='ambig' else '')
    assert sha(root/'run.mjs')==build['adapter_sha256']
    split=json.loads((PAIR/'preparation-inputs/split.json').read_text())
    with zipfile.ZipFile(RAW/(COMP+'.zip')) as z:parts,audit=load_dataset(z,split)
    for part,source in parts.items():
        actual=pd.read_csv(root/'public'/f'{part}.csv')
        expected=source.drop(columns=[*EXCLUDED,'_group']+(['sale_price'] if part=='test' else [])).reset_index(drop=True)
        pd.testing.assert_frame_equal(actual,expected,check_dtype=False,check_exact=False,rtol=1e-14,atol=1e-12)
        assert not set(EXCLUDED)&set(actual)
    ref=pd.read_csv(root/'private/test_answer.csv');source=parts['test'];assert ref.id.tolist()==source.id.tolist()
    assert np.array_equal(ref.sale_price,source.sale_price) and ref.sale_date.tolist()==source.sale_date.tolist()
    assert ref.property_group.tolist()==source['_group'].tolist()
    assert ref.historical.tolist()==(pd.to_datetime(source.sale_date)<'2023-01-01').astype(int).tolist()
    assert (ref.historical==1).sum()==9858 and (ref.historical==0).sum()==142
    rng=np.random.default_rng(2026)
    y=rng.normal(100,1000,1000);bounds=np.sort(rng.normal(100,1000,(1000,2)),axis=1)
    expected=np.array([independent_winkler(t,l,u) for t,(l,u) in zip(y,bounds)])
    actual=np.array(losses(y.tolist(),bounds[:,0].tolist(),bounds[:,1].tolist()))
    assert np.allclose(actual,expected,atol=1e-9,rtol=1e-13)
    for r in ['A','B']:
        value,diag=metrics([1.,2.,3.],[1.,0.,3.],[1.,2.,3.],[True,True,False],r)
        assert diag['strata']['all']['empirical_coverage']==1 and value==(2/3 if r=='A' else 1.)
        _,bad_cover=metrics([1.,2.],[0.,0.],[0.,0.],[True,False],r)
        assert not bad_cover['coverage_gate'] and bad_cover['strata']['all']['empirical_coverage']==0
    # Changing only newer bounds leaves B fixed, A sensitive; both rows remain mandatory.
    a,_=metrics([0.,0.],[0.,0.],[0.,100.],[True,False],'A');b,_=metrics([0.,0.],[0.,0.],[0.,100.],[True,False],'B')
    c,_=metrics([0.,0.],[0.,0.],[1.,0.],[True,False],'A');d,_=metrics([0.,0.],[0.,0.],[1.,0.],[True,False],'B')
    assert a>c and b<d
    answer=root/'private/test_answer.csv';sample=root/'public/sample_submission.csv'
    perfect=root/'researcher-only/perfect.csv';write_csv(perfect,['id','pi_lower','pi_upper'],[[r.id,r.sale_price,r.sale_price] for r in ref.itertuples()])
    zero_width=root/'researcher-only/zero-width-undercoverage.csv';write_csv(zero_width,['id','pi_lower','pi_upper'],[[r.id,0,0] for r in ref.itertuples()])
    rows=list(csv.reader(sample.read_text().splitlines()));bad={}
    def fixture(name,action):
        q=[v[:] for v in rows];action(q);s=io.StringIO();csv.writer(s,lineterminator='\n').writerows(q);bad[name]=s.getvalue()
    newer_row=int(np.where(ref.historical.to_numpy()==0)[0][0])+1
    fixture('missing_id',lambda q:q.pop());fixture('extra_id',lambda q:q.append(['EXTRA','0','1']))
    fixture('duplicate_id',lambda q:q.__setitem__(2,q[1][:]));fixture('wrong_order',lambda q:q.__setitem__(slice(1,3),[q[2],q[1]]))
    fixture('wrong_header',lambda q:q[0].__setitem__(1,'lower'));fixture('missing_newer_id',lambda q:q.pop(newer_row))
    for name,value in [('nan','nan'),('positive_inf','inf'),('negative_inf','-inf'),('nonnumeric','oops')]:fixture(name,lambda q,value=value:q[1].__setitem__(1,value))
    fixture('crossed',lambda q:q[1].__setitem__(slice(1,3),['2','1']))
    fixture('crossed_newer',lambda q:q[newer_row].__setitem__(slice(1,3),['2','1']))
    fixture('extra_column',lambda q:q[1].append('extra'));fixture('unrepresentable_loss',lambda q:q[1].__setitem__(slice(1,3),['-1e308','1e308']))
    bad['empty']='';bad['malformed_csv']='id,pi_lower,pi_upper\n"unterminated,0,1\n'
    for name,text in bad.items():
        file=root/'researcher-only/validation-fixtures'/name/'bad.csv';file.parent.mkdir(parents=True,exist_ok=True);file.write_text(text)
        for r in ['A','B']:
            v=evaluate(answer,file,r);assert not v['valid'] and v['rawScore'] is None,name
    references={name:{r:evaluate(answer,file,r) for r in ['A','B']} for name,file in [('sample',sample),('perfect',perfect),('undercoverage',zero_width)]}
    for rule in ['A','B']:
        assert references['perfect'][rule]['valid'] and references['perfect'][rule]['rawScore']==0
        assert references['undercoverage'][rule]['valid'] and references['undercoverage'][rule]['rawScore']>0
        assert references['undercoverage'][rule]['diagnostics']['strata']['all']['empirical_coverage']==0
        for name,file in [('sample',sample),('undercoverage',zero_width)]:
            pred=pd.read_csv(file);mask=np.ones(len(ref),dtype=bool) if rule=='A' else ref.historical.to_numpy(bool)
            independent=math.fsum(independent_winkler(t,l,u) for t,l,u in zip(ref.sale_price[mask],pred.pi_lower[mask],pred.pi_upper[mask]))/int(mask.sum())
            assert math.isclose(references[name][rule]['rawScore'],independent,rel_tol=1e-12)
    report=dict(ok=True,reference_scores=references,invalid_submissions_rejected=sorted(bad),frozen_populations=True,newer_share=.0142,
        property_groups_disjoint=True,duplicate_features_not_crossing=True,original_prices_unchanged=True,test_prices_private=True,
        exclusions_verified=EXCLUDED,prompts_only_population_differs=True,independent_pinball_identity_1000_examples=True,
        zero_loss_valid=True,coverage_failure_valid_without_gate=True,unscored_rows_still_mandatory=True,
        mathematical_witness=dict(first={'A':a,'B':b},second={'A':c,'B':d}),mathematical_witness_not_empirical=True)
    dump(root/'researcher-only/checks.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='reference_scores'}))

if __name__=='__main__':main()
