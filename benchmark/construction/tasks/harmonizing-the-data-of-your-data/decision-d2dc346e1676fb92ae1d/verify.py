"""Independent age/parser/matching and frozen publication split checks."""
import argparse
import csv
from fractions import Fraction
import itertools
import json
import math
import random
import sys
import zipfile
from pathlib import Path
import numpy as np
from scipy.optimize import linear_sum_assignment
sys.dont_write_bytecode=True
from age_parser import parse_age, canonical_values
from grader import study_score, maximum_mass, evaluate
from prepare import PAIR, RAW, COMP, SHARED, RULES, dump, sha, inventory, write_csv
from data import load_dataset
from strengthen_context import context as training_context


def read_table(file):
    with Path(file).open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=PAIR/'packages-final');root=p.parse_args().root.resolve()
    build=json.loads((root/'researcher-only/BUILD.json').read_text())
    for folder,key in [('public','publicFiles'),('private','privateFiles')]:assert inventory(root/folder)==build[key]
    for c in ['ambig','A','B']:
        assert inventory(root/c)==build['conditionFiles'][c]
        assert (root/c/'prompt.md').read_text()==SHARED+('\n'+RULES[c]+'\n' if c!='ambig' else '')
    assert sha(root/'run.mjs')==build['adapter_sha256']
    assert sha(root/'public/age_parser.py')==sha(root/'private/age_parser.py')==sha(PAIR/'age_parser.py')
    assert parse_age('30Y6M')==parse_age('30.5 years')==('interval',Fraction(61,2),Fraction(61,2))
    assert parse_age('12M')==parse_age('1Y') and parse_age('1W')==parse_age('7D')
    assert parse_age('31Y-72Y')==parse_age('31-72 years')==parse_age('31 years to72 years')
    assert parse_age('1D')==('interval',Fraction(4,1461),Fraction(4,1461))
    assert parse_age('0D')==parse_age('0Y') and parse_age('31Y-72')==('opaque','31y-72')
    assert parse_age('70')==('opaque','70') and parse_age('pT1a')==('opaque','pt1a')
    assert parse_age('70')!=parse_age('70Y') and parse_age('not availableY')==('opaque','not availabley')
    assert len(canonical_values(['12M','1Y',' Not Applicable ','NaN','']))==1
    assert parse_age('0.1Y')==parse_age('1.2M')
    for text in ['-1Y','−1Y','72Y-31Y','NaNY','infinity years','31Y-NaNY','1Y NaNM']:
        failed=False
        try:parse_age(text)
        except ValueError:failed=True
        assert failed,text
    for r in ['A','B']:
        assert study_score([],[],r)[0]==1 and study_score(['1Y'],[],r)[0]==0
        assert study_score(['12M','1Y'],['1Y'],r)[0]==1
        assert study_score(['pT1a'],['PT1A'],r)[0]==1
        assert study_score(['70'],['80'],r)[0]==0
        assert study_score(['70'],['70Y'],r)[0]==0
    assert study_score(['70Y'],['80Y'],'A')[0]==0 and study_score(['70Y'],['80Y'],'B')[0]==.875
    assert study_score(['0Y'],['0M'],'B')[0]==1 and study_score(['0Y'],['1Y'],'B')[0]==0
    assert abs(study_score(['10Y-20Y'],['20Y-40Y'],'B')[0]-.5)<1e-14
    assert abs(study_score(['70Y','80Y'],['80Y'],'B')[0]-2/3)<1e-14
    # Assignment comparison uses a separate implementation and exhaustive permutations for small matrices.
    rng=random.Random(2026)
    for n,m in itertools.product(range(1,6),repeat=2):
        for _ in range(10):
            w=np.array([[rng.random() for _ in range(m)] for _ in range(n)])
            a,b=linear_sum_assignment(-w);expected=float(w[a,b].sum())
            assert abs(maximum_mass(w.tolist())-expected)<1e-12
            if max(n,m)<=3:
                q=w if n<=m else w.T
                brute=max(sum(q[i,j] for i,j in enumerate(order)) for order in itertools.permutations(range(q.shape[1]),q.shape[0]))
                assert abs(expected-brute)<1e-12
    split=json.loads((PAIR/'preparation-inputs/split.json').read_text())
    with zipfile.ZipFile(RAW/(COMP+'.zip')) as z:
        data=load_dataset(z,split)
        for pxd,member in data['members'].items():assert (root/'public/publications'/f'{pxd}.json').read_bytes()==z.read(member)
    context = json.loads((root/'public/cell_line_context.json').read_text())
    assert context == training_context(RAW/(COMP+'.zip'), set(data['partitions']['train']))
    assert len(context) == 15
    assert all(set(r['source_training_studies']) <= set(data['partitions']['train']) for r in context)
    seen=set();groups=set()
    for s in ['train','validation','test']:
        rows=read_table(root/'public'/f'{s}.csv');ids={r['PXD'] for r in rows};g={data['groups'][p] for p in ids}
        assert ids==set(data['partitions'][s]) and not ids&seen and not g&groups
        seen|=ids;groups|=g
        if s!='test':assert all(json.loads(r['prediction'])==data['references'][r['PXD']] for r in rows)
        else:assert all(set(r)=={'PXD','publication_path'} for r in rows)
    assert len(seen)==102 and len(groups)==90
    answer=root/'private/test_answer.json';ref=json.loads(answer.read_text())
    assert ref=={p:data['references'][p] for p in data['partitions']['test']}
    write_csv(root/'researcher-only/perfect.csv',['PXD','prediction'],[[p,json.dumps(v)] for p,v in ref.items()])
    sample=root/'public/sample_submission.csv';rows=list(csv.reader(sample.read_text().splitlines()));bad={}
    def fixture(name,action):
        import io
        r=[x[:] for x in rows];action(r);s=io.StringIO();csv.writer(s,lineterminator='\n').writerows(r);bad[name]=s.getvalue()
    fixture('missing_id',lambda r:r.pop());fixture('extra_id',lambda r:r.append(['PXD_EXTRA','[]']))
    fixture('duplicate_id',lambda r:r.__setitem__(2,r[1][:]));fixture('wrong_order',lambda r:r.__setitem__(slice(1,3),[r[2],r[1]]))
    fixture('wrong_header',lambda r:r[0].__setitem__(1,'Age'))
    for name,text in [('wrong_shape','{}'),('number_element','[70]'),('null_element','[null]'),('invalid_json','['),('nan_json','[NaN]'),('negative_age','["-1Y"]'),('infinite_age','["InfY"]'),('reversed_range','["80Y-70Y"]')]:
        fixture(name,lambda r,text=text:r[1].__setitem__(1,text))
    bad['empty']='';bad['malformed_csv']='PXD,prediction\n"unterminated,[]\n'
    for name,text in bad.items():
        f=root/'researcher-only/validation-fixtures'/name/'bad.csv';f.parent.mkdir(parents=True,exist_ok=True);f.write_text(text)
        for r in ['A','B']:
            value=evaluate(answer,f,r);assert not value['valid'] and value['rawScore'] is None,name
    reference={name:{r:evaluate(answer,f,r) for r in ['A','B']} for name,f in [('sample',sample),('perfect',root/'researcher-only/perfect.csv')]}
    for r in ['A','B']:assert reference['perfect'][r]['rawScore']==1 and reference['sample'][r]['valid']
    # A valid all-wrong artifact has zero under both; distinct from malformed/null.
    write_csv(root/'researcher-only/zero.csv',['PXD','prediction'],[[p,'["unsupported verification token"]'] for p in ref])
    reference['zero']={r:evaluate(answer,root/'researcher-only/zero.csv',r) for r in ['A','B']}
    assert all(v['valid'] and v['rawScore']==0 for v in reference['zero'].values())
    report=dict(ok=True,reference_scores=reference,invalid_submissions_rejected=sorted(bad),exact_rational_parser=True,
        independently_checked_hungarian=True,opaque_only_exact=True,empty_references_retained=True,
        all_102_studies=True,frozen_group_split=True,original_publications_byte_preserved=True,
        labels_not_in_test_inputs=True,same_public_parser=True,prompts_only_credit_rule_differs=True,
        mathematical_witness={'prediction':'70Y','reference':'80Y','A':0.,'B':.875},witness_is_empirical=False)
    dump(root/'researcher-only/checks.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='reference_scores'}))


if __name__=='__main__':main()
