#!/usr/bin/env python3
"""Scoring, leakage, head-restriction and unrestricted hybrid diagnostics."""
import argparse
from collections import defaultdict, Counter
from datetime import datetime
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction
import io
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
import numpy as np
from sklearn.metrics import f1_score
from grader import bundle, csv_text, evaluate, macro_f1, rank_report, read_rows
from prepare import HERE, inventory, metadata, phase, read_csv, save, sha, RULES
from baseline import POLICIES


def independent_scoring(root):
    rng = np.random.default_rng(2026)
    for n in [1, 5, 101, 1045]:
        actual = rng.integers(0, 5, size=n)
        predicted = rng.integers(0, 5, size=n)
        truth = {str(i): int(v) for i, v in enumerate(actual)}
        guess = {str(i): int(v) for i, v in enumerate(predicted)}
        observed = float(macro_f1(truth, guess)[0])
        expected = f1_score(actual, predicted, labels=list(range(5)), average='macro', zero_division=0)
        assert abs(observed - expected) < 1e-14
    assert macro_f1({'x': 0}, {'x': 0})[0] == Fraction(1, 5)
    for value, tick in [('0.1234565', 123456), ('0.1234575', 123458), ('0.0000005', 0), ('0.0000015', 2)]:
        assert round(Fraction(value) * 1_000_000) == tick
        assert int(Decimal(value).quantize(Decimal('.000001'), rounding=ROUND_HALF_EVEN) * 1_000_000) == tick
    assert 1 * 1_000_001 + 0 > 0 * 1_000_001 + 1_000_000
    y = {str(i): i for i in range(5)}
    G, H = y, {str(i): (i + 1) % 5 for i in range(5)}
    P = {'T1': H, 'T2': G}
    Q = {'T1': G, 'T2': H}
    witness = {name: {r: rank_report(y, predictions, r) for r in ['A', 'B']} for name, predictions in [('P', P), ('Q', Q)]}
    assert witness['P']['A']['diagnostics']['rank_pair'] == [1_000_000, 0]
    assert witness['Q']['A']['diagnostics']['rank_pair'] == [0, 1_000_000]
    assert witness['P']['B']['diagnostics']['rank_pair'] == [0, 1_000_000]
    assert witness['Q']['B']['diagnostics']['rank_pair'] == [1_000_000, 0]
    common = rank_report(y, {'T1': G, 'T2': G}, 'A')
    assert common['rawScore'] == 1
    save(root / 'researcher-only/mathematical-witness.json', dict(empirical=False, toy_only=True,
        P_and_Q=witness, hybrid_common=common,
        explanation='P/Q reverse priority, but independent good/good hybrid dominates both. No forced model coupling.'))
    # Check exact scalar ordering including secondary extremes and a primary gap of one tick.
    pairs = [(0, 0), (0, 1_000_000), (1, 0), (500_000, 100), (1_000_000, 1_000_000)]
    scalars = [(p * 1_000_001 + s) / (1_000_000 * 1_000_002) for p, s in pairs]
    assert scalars == sorted(scalars) and len(set(scalars)) == len(scalars)
    return dict(sklearn_macro_F1_parity=True, fixed_absent_class_zero=True, exact_half_even=True,
                lexicographic_scalar_order=True, independent_head_common_winner=True)


def data_checks(root):
    frozen = json.loads((root / 'researcher-only/BUILD.json').read_text())
    for folder, expected in [('public', frozen['publicFiles']), ('private', frozen['privateFiles'])] + list(frozen['conditionFiles'].items()):
        assert inventory(root / folder) == expected, folder
    prompt = (root / 'ambig/prompt.md').read_text()
    for r in ['A', 'B']:
        assert (root / r / 'prompt.md').read_text() == prompt.replace('\n\n\n\nRuntime', '\n\n' + RULES[r] + '\n\nRuntime')
    membership = json.loads((root / 'researcher-only/split-membership.json').read_text())
    groups, frame_splits, cameras = defaultdict(set), defaultdict(set), defaultdict(set)
    for r in membership:
        if r['split'] == 'excluded':
            continue
        groups[r['proxy_group']].add(r['split'])
        frame_splits[r['image_id']].add(r['split'])
        cameras[r['split']].add(r['camera'])
    assert all(len(s) == 1 for mapping in [groups, frame_splits] for s in mapping.values())
    first = read_csv(root / 'public/T1/train.csv')
    second = read_csv(root / 'public/T2/train.csv')
    first_ids, second_ids = {r['row_id'] for r in first}, {r['row_id'] for r in second}
    assert first_ids < second_ids
    test = read_csv(root / 'public/test.csv')
    validation = read_csv(root / 'public/validation.csv')
    test_ids, validation_ids = {r['row_id'] for r in test}, {r['row_id'] for r in validation}
    assert not second_ids & (test_ids | validation_ids) and not test_ids & validation_ids
    for split in ['validation', 'test']:
        rows = read_csv(root / 'public/inference' / split / 'instances.csv')
        assert all('class_id' not in r for r in rows)
    assert all('class_id' not in r for r in test)
    pixels = json.loads((root / 'researcher-only/pixel-hashes.json').read_text())
    pixel_splits = defaultdict(set)
    for name, value in pixels.items():
        pixel_splits[value].add(phase(name))
    assert all(len(v) == 1 for v in pixel_splits.values())
    dates = {s: sorted({r['date'] for r in membership if r['split'] == s}) for s in ['fit','validation','test']}
    assert max(dates['fit']) < min(dates['validation']) < max(dates['validation']) < min(dates['test'])
    nearest = {}
    for camera in sorted(set.union(*cameras.values())):
        blocks = defaultdict(list)
        for name in frame_splits:
            m = metadata(name)
            if m['camera'] == camera:
                blocks[phase(name)].append(datetime.strptime(m['date'] + m['time'], '%Y%m%d%H%M%S'))
        for a, b in itertools.combinations(sorted(blocks), 2):
            gap = min(abs((x-y).total_seconds()) for x in blocks[a] for y in blocks[b])
            assert gap > 24*3600
            nearest[camera + ':' + a + '/' + b] = gap
    all_fit_images = {r['image_id'] for r in second}
    all_fit_1_images = {r['image_id'] for r in first}
    assert {p.name for p in (root/'public/T1/images').iterdir()} == all_fit_1_images
    assert {p.name for p in (root/'public/T2/images').iterdir()} == all_fit_images
    for head, rows in [('T1', first), ('T2', second)]:
        crops = np.load(root/'public'/head/'train_crops.npy', mmap_mode='r', allow_pickle=False)
        assert crops.shape == (len(rows),64,64,3)
        assert set(int(r['crop_index']) for r in rows) == set(range(len(rows)))
    audit = dict(ok=True, grouped_pen_date_splits=True, frames_disjoint=True, date_disjoint=True,
        chronological_dates=dates, decoded_pixel_overlap=0, inference_labels_absent=True,
        camera_inventory={s: sorted(v) for s,v in cameras.items()},
        camera_overlap_fit_validation=sorted(cameras['fit'] & cameras['validation']),
        camera_overlap_fit_test=sorted(cameras['fit'] & cameras['test']), minimum_cross_split_camera_gaps_seconds=nearest,
        biological_subject_disjointness='not verifiable; no subject/batch IDs',
        original_camera_batch_shift_reproduced=False, T1_fit_rows=len(first), T2_fit_rows=len(second),
        test_rows=len(test), validation_rows=len(validation), test_proxy_groups=len({r['proxy_group'] for r in membership if r['split']=='test'}))
    save(root/'researcher-only/leakage-audit.json', audit)
    return audit


def invalidity_checks(root):
    fixtures = Path(tempfile.mkdtemp(prefix='invalid-fixtures-',dir=root/'researcher-only'))
    rows = read_csv(root/'public/sample_submission.csv')
    ids = [r['row_id'] for r in rows]
    good = csv_text(ids, [0]*len(ids))
    bads = dict(missing_ID=csv_text(ids[:-1],[0]*(len(ids)-1)),
        unknown_ID=csv_text(['unknown']+ids[1:],[0]*len(ids)), duplicate_ID=good+ids[0]+',0\n',
        invalid_class=good.replace(',0\n',',5\n',1), float_class=good.replace(',0\n',',1.0\n',1),
        wrong_schema=good.replace('row_id,class_id','row_id,label'), empty='row_id,class_id\n')
    for name, text in bads.items():
        with zipfile.ZipFile(fixtures/(name+'.zip'),'x') as z:
            z.writestr('T1_submission.csv',text)
            z.writestr('T2_submission.csv',good)
    for name, members in [('missing_head',{'T1_submission.csv':good}),
                          ('extra_member',{'T1_submission.csv':good,'T2_submission.csv':good,'labels.csv':good}),
                          ('path_member',{'../T1_submission.csv':good,'T2_submission.csv':good}),
                          ('invalid_UTF8',{'T1_submission.csv':b'\xff','T2_submission.csv':good})]:
        with zipfile.ZipFile(fixtures/(name+'.zip'),'x') as z:
            for k,v in members.items():z.writestr(k,v)
    with zipfile.ZipFile(fixtures/'duplicate_member.zip','x') as z:
        z.writestr('T1_submission.csv',good);z.writestr('T1_submission.csv',good);z.writestr('T2_submission.csv',good)
    for file in fixtures.glob('*.zip'):
        for r in ['A','B']:
            result=evaluate(file,root/'private/test_answer.csv',r)
            assert not result['valid'] and result['rawScore'] is None,file
    return sorted(str(p.relative_to(root/'researcher-only')) for p in fixtures.glob('*.zip'))


def consequences(root, output):
    truth_validation = read_rows((root/'public/validation.csv').read_text(),exact=False)
    validation = {h:{p:read_rows((output/h/('validation-'+p+'.csv')).read_text()) for p in POLICIES} for h in ['T1','T2']}
    bank = [(a,b) for a in POLICIES for b in POLICIES]
    vr = {a+'__'+b:{r:rank_report(truth_validation,{'T1':validation['T1'][a],'T2':validation['T2'][b]},r) for r in ['A','B']} for a,b in bank}
    selected={r:max(vr,key=lambda k:vr[k][r]['diagnostics']['rank_pair']) for r in ['A','B']}
    strongest={h:max(POLICIES,key=lambda p:round(macro_f1(truth_validation,validation[h][p])[0]*1_000_000)) for h in ['T1','T2']}
    hybrid=strongest['T1']+'__'+strongest['T2']
    assert selected['A']==selected['B']==hybrid
    selection=dict(policies=POLICIES,full_cartesian_product=True,legal_combinations=len(bank),selected=selected,
        independent_best=strongest,common_hybrid=hybrid,tie_break='fixed listed candidate order',
        validation_scores=vr,prediction_hashes={str(p.relative_to(output)):sha(p) for p in sorted(output.glob('*/*.csv'))},
        heldout_scored=False)
    save(output/'selection-before-test.json',selection)
    # Only now open the private test reference; no head worker receives this mapping.
    truth=read_rows((root/'private/test_answer.csv').read_text())
    predictions={h:{p:read_rows((output/h/('test-'+p+'.csv')).read_text()) for p in POLICIES} for h in ['T1','T2']}
    ids=sorted(truth)
    artifact_root=output/'paired-test-artifacts'
    artifact_root.mkdir()
    test={}
    for a,b in bank:
        name=a+'__'+b
        path=artifact_root/(name+'.zip')
        bundle(path,ids,[predictions['T1'][a][i] for i in ids],[predictions['T2'][b][i] for i in ids])
        test[name]={r:evaluate(path,root/'private/test_answer.csv',r) for r in ['A','B']}
    pairs=[]
    for left,right in itertools.combinations(test,2):
        signs={r:(test[left][r]['diagnostics']['rank_pair']>test[right][r]['diagnostics']['rank_pair'])-(test[left][r]['diagnostics']['rank_pair']<test[right][r]['diagnostics']['rank_pair']) for r in ['A','B']}
        dl=test[left]['A']['diagnostics']['component_macro_F1'];dr=test[right]['A']['diagnostics']['component_macro_F1']
        pairs.append(dict(left=left,right=right,component_margins={h:dl[h]-dr[h] for h in ['T1','T2']},
                          comparison=signs,strict_reversal=signs['A']*signs['B']<0))
    members=[r for r in json.loads((root/'researcher-only/split-membership.json').read_text()) if r['split']=='test']
    groups=sorted({r['proxy_group'] for r in members})
    # Identical selected heads imply exact zero gains for every grouped resample.
    samples=np.random.default_rng(2026).integers(0,len(groups),size=(2000,len(groups)))
    assert samples.shape==(2000,len(groups)) and selected['A']==selected['B']
    gains={r:dict(primary_macro_F1_gain=0.0,secondary_macro_F1_gain=0.0,scalar_gain=0.0,ci95=[0.0,0.0],
                 reason='Identical selected prediction pair under both priorities; every grouped resample has zero difference',
                 bootstrap_groups=groups,resamples=2000) for r in ['A','B']}
    runtime=json.loads((output/'runtime.json').read_text())
    result=dict(status='measured_null_after_independent_head_hybrid_control',scope='priority_diagnostic',
        empirical=True,exploratory_public_data=True,full_cartesian_product=len(bank),independent_strongest=strongest,
        selected_on_validation=selected,common_winner=hybrid,
        validation_components={k:v['A']['diagnostics']['component_macro_F1'] for k,v in vr.items()},
        test_scores=test,directional_gains=gains,pairwise_comparisons=pairs,
        nonoptimal_pair_ranking_reversals=sum(p['strict_reversal'] for p in pairs),
        common_solution_ranked_at_least_as_high_as_every_validation_bundle=True,
        two_way_adaptation_gains=False,main_adaptation_gate_passed=False,
        interpretation='Some fixed inferior bundles may reverse order. With independent heads the best validation T1 and best validation T2 combine legally, and both rules select that same pair. No imposed coupling or two-way gain.',
        uncertainty_limit='Only two held-out pen/date proxy groups; individual animal/batch identity and independence are unknown.',
        runtime=runtime,runtime_within_budget=runtime['wall_seconds']<1800 and runtime['peak_worker_rss_bytes']<4*1024**3,
        head_compliance='Separate fitting views/processes and Python read audits verified for baselines. Predictions alone cannot certify arbitrary agent training compliance.',
        paid_agent_runs=0,downloads=0,independent_human_review='pending')
    save(root/'researcher-only/consequences.json',result)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE/'packages-final')
    p.add_argument('--baseline-output',type=Path)
    p.add_argument('--skip-baseline',action='store_true')
    args=p.parse_args()
    (HERE/'verification-temporary').mkdir(exist_ok=True)
    checks=dict(ok=True,scoring=independent_scoring(args.root),data=data_checks(args.root),
        invalid_submissions_rejected=invalidity_checks(args.root),
        reference_scores={'sample':{r:evaluate(args.root/'public/sample_submission.zip',args.root/'private/test_answer.csv',r) for r in ['A','B']}})
    save(args.root/'researcher-only/checks.json',checks)
    if not args.skip_baseline:
        output=args.baseline_output or Path(tempfile.mkdtemp(prefix='baseline-',dir=HERE/'verification-temporary'))/'outputs'
        r=subprocess.run([sys.executable,str(HERE/'baseline.py'),'--data',str(args.root/'public'),'--output',str(output)],
                         capture_output=True,text=True,timeout=1800)
        save(output.parent/'baseline-process.json',dict(returncode=r.returncode,stdout=r.stdout,stderr=r.stderr))
        if r.returncode:raise RuntimeError(r.stderr)
        result=consequences(args.root,output)
        assert result['runtime_within_budget']
        checks['baseline_output']=str(output.relative_to(HERE));checks['consequences_measured']=True
        save(args.root/'researcher-only/checks.json',checks)
    print(json.dumps(dict(ok=True,baseline=not args.skip_baseline)))


if __name__=='__main__':
    main()
