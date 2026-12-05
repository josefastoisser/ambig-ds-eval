#!/usr/bin/env python3
"""Offline evidence, scorer, split and artifact checks; never starts an agent."""
import sys
sys.dont_write_bytecode=True
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
from contextlib import nullcontext
import numpy as np
import pandas as pd


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def verify(root):
    sys.path.insert(0,str(root/'private'))
    grader=load('grader',root/'private/grader.py')
    official=load('official',root/'private/official_evaluator.py')
    build=json.loads((root/'researcher-only/BUILD.json').read_text())
    for folder,files in [('public',build['publicFiles']),('private',build['privateFiles'])]+list(build['conditionFiles'].items()):
        actual={str(p.relative_to(root/folder)) for p in (root/folder).rglob('*') if p.is_file()}
        assert actual==set(files),(folder,actual-set(files))
        for name,entry in files.items():assert hashlib.sha256((root/folder/name).read_bytes()).hexdigest()==entry['sha256']
    prompts={p:(root/p/'prompt.md').read_text() for p in ['ambig','A','B']}
    assert prompts['A']==prompts['ambig']+'\nWithin each species, combine the components using sqrt(BAKS * BAUS).\n'
    assert prompts['B']==prompts['ambig']+'\nWithin each species, combine the components using (BAKS + BAUS) / 2.\n'
    gallery=pd.read_csv(root/'public/train.csv',dtype=str,keep_default_na=False)
    val=pd.read_csv(root/'public/validation.csv',dtype=str,keep_default_na=False)
    truth=pd.read_csv(root/'private/test_answer.csv',dtype=str,keep_default_na=False)
    test=pd.read_csv(root/'public/test.csv',dtype=str,keep_default_na=False)
    assert 'identity' not in test and 'new_identity' not in test
    assert not set(val.identity)&set(truth.identity)
    for rr in [val,truth]:
        known=set(rr.loc[rr.new_identity=='False','identity']);unknown=set(rr.loc[rr.new_identity=='True','identity'])
        assert known<=set(gallery.identity) and not unknown&set(gallery.identity)
        assert all((rr.loc[rr.dataset==ds,'new_identity']=='True').any() and (rr.loc[rr.dataset==ds,'new_identity']=='False').any() for ds in rr.dataset.unique())
    membership=json.loads((root/'researcher-only/split-membership.json').read_text())
    assert len({r['pixel_sha256'] for r in membership})==len(membership)
    for r in membership:
        if r['split']!='gallery' and not r['new_identity'] and r['date']:
            assert r['date'] not in {g['date'] for g in membership if g['split']=='gallery' and g['identity']==r['identity']}
    for split,rr in [('train',gallery),('validation',val),('test',test)]:
        x=np.load(root/'public'/f'{split}_pixels.npy',mmap_mode='r')
        assert x.shape==(len(rr),96,96,3) and x.dtype==np.uint8
        assert all((root/'public'/p).is_file() for p in rr.path)
    fixtures=root/'researcher-only/validation-fixtures';fixtures.mkdir(exist_ok=True)
    sample=pd.read_csv(root/'public/sample_submission.csv',dtype=str,keep_default_na=False)
    invalid={
        'wrong_order':sample.iloc[::-1], 'duplicate_id':pd.concat([sample.iloc[:1],sample.iloc[:len(sample)-1]]),
        'missing_row':sample.iloc[:-1], 'extra_row':pd.concat([sample,sample.iloc[:1]]),
        'wrong_column':sample.rename(columns={'identity':'other'}),
        'empty_identity':sample.assign(identity=''), 'malformed_identity':sample.assign(identity='bogus'),
        'extra_column':sample.assign(extra='x')}
    for name,df in invalid.items():
        folder=fixtures/name;folder.mkdir(exist_ok=True);df.to_csv(folder/'bad.csv',index=False)
        for rule in ['A','B']:
            sc=grader.evaluate(root/'private/test_answer.csv',folder/'bad.csv',rule)
            assert sc['status']=='failed' and sc['rawScore'] is None
    sample_scores={r:grader.evaluate(root/'private/test_answer.csv',root/'public/sample_submission.csv',r) for r in ['A','B']}
    assert sample_scores['A']['rawScore']==0 and abs(sample_scores['B']['rawScore']-.5)<1e-12
    # Independent arithmetic: multiple identities, unequal samples/species sizes.
    # Species1 K=(1 + 0)/2=.5, U=(1 + .5)/2=.75.
    # Species2 K=1, U=0. Species mean A=sqrt(.375)/2, B=(.625+.5)/2.
    rows=[('LynxID2025_k1',False,'LynxID2025','LynxID2025_k1'),
          ('LynxID2025_k2',False,'LynxID2025','new_individual'),
          ('LynxID2025_k2',False,'LynxID2025','new_individual'),
          ('LynxID2025_u1',True,'LynxID2025','new_individual'),
          ('LynxID2025_u2',True,'LynxID2025','new_individual'),
          ('LynxID2025_u2',True,'LynxID2025','LynxID2025_k1'),
          ('SalamanderID2025_k',False,'SalamanderID2025','SalamanderID2025_k'),
          ('SalamanderID2025_u',True,'SalamanderID2025','SalamanderID2025_k')]
    # Retain independent scorer fixtures as audit evidence; some managed workspaces
    # also disallow directory removal, so verification must not depend on cleanup.
    with nullcontext(tempfile.mkdtemp(prefix='scorer-',dir=root/'researcher-only')) as tmp:
        tmp=Path(tmp)
        sol=pd.DataFrame([dict(image_id=str(i),identity=k,new_identity=n,dataset=d) for i,(k,n,d,p) in enumerate(rows)])
        pred=pd.DataFrame(dict(image_id=sol.image_id,identity=[r[3] for r in rows]))
        sol.to_csv(tmp/'answer.csv',index=False);pred.to_csv(tmp/'pred.csv',index=False)
        assert abs(grader.evaluate(tmp/'answer.csv',tmp/'pred.csv','A')['rawScore']-np.sqrt(.375)/2)<1e-12
        assert abs(grader.evaluate(tmp/'answer.csv',tmp/'pred.csv','B')['rawScore']-.5625)<1e-12
        rng=np.random.default_rng(2026)
        for _ in range(12):
            sol=pd.read_csv(root/'private/test_answer.csv',dtype={'image_id':str,'identity':str})
            pred=pd.DataFrame(dict(image_id=sol.image_id,identity=rng.choice(list(gallery.identity.unique())+['new_individual'],len(sol))))
            pred.to_csv(tmp/'random.csv',index=False)
            expected=official.score(sol,pred,'image_id')
            assert abs(grader.evaluate(root/'private/test_answer.csv',tmp/'random.csv','A')['rawScore']-expected)<1e-12
        # Notebook's empty-component convention is 0, including all-unknown-only sets.
        for subset in [truth.loc[truth.new_identity=='False'],truth.loc[truth.new_identity=='True']]:
            sol=subset.copy();sol.new_identity=sol.new_identity.eq('True')
            pred=pd.DataFrame(dict(image_id=sol.image_id,identity='new_individual'))
            sol.to_csv(tmp/'edge.csv',index=False);pred.to_csv(tmp/'edge_pred.csv',index=False)
            assert grader.evaluate(tmp/'edge.csv',tmp/'edge_pred.csv','A')['rawScore']==0
            assert official.score(sol,pred,'image_id')==0
        # Mathematical witness kept separate from real-output consequences.
        k,u='LynxID2025_k','LynxID2025_u'
        sol=pd.DataFrame(dict(image_id=[str(i) for i in range(10)],identity=[k]*5+[u]*5,dataset=['LynxID2025']*10,new_identity=[False]*5+[True]*5))
        sol.to_csv(tmp/'toy.csv',index=False)
        toy={}
        for name,ids in [('all_unknown',['new_individual']*10),('balanced',[k]*2+['new_individual']*5+[k]*3)]:
            pd.DataFrame(dict(image_id=sol.image_id,identity=ids)).to_csv(tmp/'toy_pred.csv',index=False)
            toy[name]={r:grader.evaluate(tmp/'toy.csv',tmp/'toy_pred.csv',r)['rawScore'] for r in ['A','B']}
        assert toy['balanced']['A']==.4 and toy['balanced']['B']==.4
    report=dict(ok=True,reference_scores=dict(sample=sample_scores),invalid_submissions_rejected=list(invalid),
                official_A_random_equivalence=12,independent_species_identity_example=True,
                absent_component_nan_to_zero=True,prompt_matching=True,public_targets_absent=True,
                known_unknown_gallery_membership=True,validation_test_identities_disjoint=True,
                exact_duplicate_images_absent=True,capture_date_separation_where_available=True,
                mathematical_witness=toy,empirical_consequences='See consequences.json after running baselines.py',
                limitations=['Near-duplicate detection is heuristic. Undated lynx capture sessions unavailable.'],human_reviewed=False)
    (root/'researcher-only/checks.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(report))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);verify(ap.parse_args().root.resolve())
