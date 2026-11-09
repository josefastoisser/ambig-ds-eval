#!/usr/bin/env python3
"""Verify reconstructed Dice, COCO agreement and fixed image-only consequences."""
import argparse
import csv
from fractions import Fraction
import itertools
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from prepare import HERE, COMMON, RULES, inventory, load, save, sha, write_csv
from mask_codec import compress_counts, foreground_runs, runs_to_rle, polygons_to_rle, encode, decode
from grader import N, COLUMNS, grade, evaluate_image, match_pairs, optimal_value


def primitive_reference(y, p):
    # Independent set definition with the shared reference-empty convention.
    if not y:
        return 0.0 if p else 1.0
    return 2*len(y & p)/(len(y)+len(p)) if y & p else 0.0


def bit_runs(bits):
    runs = []
    for bit in sorted(bits):
        if runs and runs[-1][1] == bit:
            runs[-1] = (runs[-1][0],bit+1)
        else:
            runs.append((bit,bit+1))
    return runs


def ref(bits, key='obs', rid='r'):
    return {'id':key,'height':2048,'width':2048,
            'instances':[{'reference_id':rid,'segmentation_rle':runs_to_rle(bit_runs(bits))}] if bits else []}


def pred(bits, key='obs', suffix='p'):
    return {'id':key+'_'+suffix,'runs':bit_runs(bits)}


def assignment_oracle(w):
    choices = list(range(len(w[0]))) + [None]
    eligible = []
    for assignment in itertools.product(choices, repeat=len(w)):
        used = [j for j in assignment if j is not None]
        if len(set(used))!=len(used) or any(j is not None and w[i][j]<=0 for i,j in enumerate(assignment)):
            continue
        value = sum((w[i][j] for i,j in enumerate(assignment) if j is not None),Fraction(0))
        key = tuple(len(w[0]) if j is None else j for j in assignment)
        eligible.append((value,key,assignment))
    value = max(x[0] for x in eligible)
    chosen = min((x for x in eligible if x[0]==value),key=lambda x:x[1])[2]
    return value,[(i,j) for i,j in enumerate(chosen) if j is not None]


def verify(root):
    root = Path(root)
    build = load(root/'researcher-only/BUILD.json')
    assert sha(HERE/'construction.lock.json')==build['construction_lock_sha256']
    for name, expected in [('public',build['publicFiles']),('private',build['privateFiles'])]:
        assert inventory(root/name)==expected,name
    for pkg, expected in build['conditionFiles'].items():
        assert inventory(root/pkg)==expected
        assert (root/pkg/'prompt.md').read_text()==COMMON+('\n'+RULES[pkg]+'\n' if pkg!='ambig' else '')
    for name, entry in build['researchFiles'].items():
        assert sha(root/'researcher-only'/name)==entry['sha256']
    split = load(root/'researcher-only/split-membership.json')
    records = split['records']
    tr_dates = {r['date'] for r in records if r['split']=='train'}
    te_dates = {r['date'] for r in records if r['split']=='test'}
    assert not tr_dates & te_dates
    assert not set(split['train_physical_images']) & set(split['test_physical_images'])
    assert len({r['id'] for r in records})==len(records)
    with (root/'public/test.csv').open() as f:
        reader=csv.DictReader(f);assert reader.fieldnames==['id','image_path','jpeg_path'];test=list(reader)
    truth = load(root/'private/test_answer.json')
    assert [r['id'] for r in test]==[r['id'] for r in truth]
    assert len(truth)==build['n_test']
    import numpy as np
    for row in test:
        a=np.load(root/'public'/row['image_path'],allow_pickle=False)
        assert a.shape==(2048,2048) and a.dtype==np.uint8
    verification=root/'researcher-only/verification'
    verification.mkdir(exist_ok=True)
    fixtures=Path(tempfile.mkdtemp(prefix='fixtures-',dir=verification))
    reference_file=fixtures/'truth.json'
    save(reference_file,[ref({1,2,3,4})])
    def file(name, values):
        p=fixtures/(name+'.csv');write_csv(p,values,COLUMNS);return p
    exact=file('exact',[{'filament_id':'obs_p','segmentation_rle':runs_to_rle([(1,5)])}])
    assert all(grade(exact,reference_file,s)['rawScore']==1 for s in ['A','B'])
    empty=file('no_instances',[])
    zero=file('empty_mask',[{'filament_id':'obs_empty','segmentation_rle':compress_counts([N])}])
    disjoint=file('disjoint',[{'filament_id':'obs_q','segmentation_rle':runs_to_rle([(8,10)])}])
    for p in [empty,zero,disjoint]:
        for s in ['A','B']:
            r=grade(p,reference_file,s);assert r['status']=='passed' and r['rawScore']==0
    save(fixtures/'no_truth.json',[{'id':'obs','height':2048,'width':2048,'instances':[]}])
    for p,expected in [(empty,1),(zero,1),(exact,0)]:
        assert all(grade(p,fixtures/'no_truth.json',s)['rawScore']==expected for s in ['A','B'])
    # Exhaustive sparse binary pair fixtures; full-image complements remain unchanged.
    examples=0
    for ybits in range(16):
        for pbits in range(16):
            y={i for i in range(4) if ybits & 1<<i};p={i for i in range(4) if pbits & 1<<i}
            detail=evaluate_image(ref(y),[pred(p)])
            for s in ['A','B']:
                assert math.isclose(detail['score_'+s],primitive_reference(y,p),abs_tol=1e-12)
                examples+=1
    rng=random.Random(2026)
    matching_examples=0
    for nr,nc in itertools.product(range(1,4),repeat=2):
        for _ in range(12):
            w=[[Fraction(rng.randrange(5),rng.randrange(1,8)) for j in range(nc)] for i in range(nr)]
            value,pairs=assignment_oracle(w)
            assert optimal_value(w)==value and match_pairs(w)==pairs,(w,match_pairs(w),pairs)
            matching_examples+=1
    assert match_pairs([[Fraction(1,10)]])==[(0,0)]  # no PQ-style IoU>.5 gate
    assert match_pairs([[Fraction(1,2),Fraction(1,2)],[Fraction(1,2),Fraction(1,2)]])==[(0,0),(1,1)]
    # Unmatched instances don't enter the mean; pair/image means stay separate.
    multi={'id':'obs','height':2048,'width':2048,'instances':ref({1,2})['instances']+
           [{'reference_id':'r2','segmentation_rle':runs_to_rle([(10,13)])}]}
    assert evaluate_image(multi,[pred({1,2})])['score_A']==1
    assert evaluate_image(multi,[pred({1,2})])['score_B']==0.5
    assert evaluate_image(multi,[pred({1,2}),pred({30},suffix='unmatched')])['score_B']==0.5
    images=[ref({1,2},'first'),multi]
    save(fixtures/'averaging_truth.json',images)
    avgfile=file('averaging',[{'filament_id':'first_p','segmentation_rle':runs_to_rle([(1,3)])},
        {'filament_id':'obs_p1','segmentation_rle':runs_to_rle([(1,2)])},
        {'filament_id':'obs_p2','segmentation_rle':runs_to_rle([(10,11)])}])
    assert math.isclose(grade(avgfile,fixtures/'averaging_truth.json','A')['rawScore'],(1+(2/3+1/2)/2)/2)
    # Independent mask-level matching/averaging oracle, with unequal coverage.
    mask_examples = 0
    for _ in range(192):
        ys = [{i for i in range(12) if rng.randrange(3)==0} or {0} for k in range(rng.randrange(1,4))]
        ps = [{i for i in range(12) if rng.randrange(4)==0} for k in range(rng.randrange(0,4))]
        refobj = {'id':'obs','height':2048,'width':2048,'instances':[
            {'reference_id':f'r{k}','segmentation_rle':runs_to_rle(bit_runs(y))} for k,y in enumerate(ys)]}
        prediction = [pred(p,suffix=f'p{k}') for k,p in enumerate(ps)]
        active = [(k,p) for k,p in enumerate(ps) if p]
        w = [[Fraction(2*len(y & p),len(y)+len(p)) for k,p in active] for y in ys]
        total, chosen = assignment_oracle(w)
        result = evaluate_image(refobj,prediction)
        got = [(p['reference_id'],p['filament_id']) for p in result['matched_pairs']]
        expected = [(f'r{i}',f'obs_p{active[j][0]}') for i,j in chosen]
        assert got==expected
        assert math.isclose(result['score_A'],float(total)/len(chosen) if chosen else 0)
        assert math.isclose(result['score_B'],float(total)/len(ys))
        assert result['score_B']<=result['score_A']+1e-12
        assert result['empty_rows_ignored']==sum(not p for p in ps)
        mask_examples += 1
    # Screened full-domain witness, encoded through the actual CSV contract.
    y1 = {1+2048*c for c in range(1,11)}
    y2 = {3+2048*c for c in range(1,11)}
    toy = {'id':'obs','height':2048,'width':2048,'instances':[
        {'reference_id':'r1','segmentation_rle':runs_to_rle(bit_runs(y1))},
        {'reference_id':'r2','segmentation_rle':runs_to_rle(bit_runs(y2))}]}
    save(fixtures/'witness_truth.json',[toy])
    witness_p = file('witness_P',[{'filament_id':'obs_p1','segmentation_rle':toy['instances'][0]['segmentation_rle']}])
    witness_q = file('witness_Q',[{'filament_id':'obs_q1','segmentation_rle':runs_to_rle(bit_runs({1+2048*c for c in range(1,7)}))},
        {'filament_id':'obs_q2','segmentation_rle':runs_to_rle(bit_runs({3+2048*c for c in range(1,7)}))}])
    witness_reports = {name:{rule:grade(artifact,fixtures/'witness_truth.json',rule) for rule in ['A','B']}
        for name,artifact in [('P',witness_p),('Q',witness_q)]}
    witness = {rule:{'P':witness_reports['P'][rule]['rawScore'],'Q':witness_reports['Q'][rule]['rawScore'],
        'P_minus_Q':witness_reports['P'][rule]['rawScore']-witness_reports['Q'][rule]['rawScore']} for rule in ['A','B']}
    assert witness['A']['P_minus_Q']==0.25 and witness['B']['P_minus_Q']==-0.25
    save(fixtures/'witness_reports.json',witness_reports)
    invalid_cases={
        'unknown_image':'filament_id,segmentation_rle\nunknown_p,PPP8\n',
        'duplicate_id':'filament_id,segmentation_rle\nobs_p,PPP8\nobs_p,PPP8\n',
        'missing_suffix':'filament_id,segmentation_rle\nobs_,PPP8\n',
        'no_suffix_separator':'filament_id,segmentation_rle\nobs,PPP8\n',
        'wrong_schema':'id,prediction\nobs,[]\n',
        'duplicate_header':'filament_id,filament_id\nobs_p,PPP8\n',
        'extra_column':'filament_id,segmentation_rle,x\nobs_p,PPP8,0\n',
        'missing_column':'filament_id,segmentation_rle\nobs_p\n',
        'empty_id':'filament_id,segmentation_rle\n,PPP8\n',
        'blank_counts':'filament_id,segmentation_rle\nobs_p,\n',
        'bad_character':'filament_id,segmentation_rle\nobs_p,!!!!\n',
        'wrong_size':'filament_id,segmentation_rle\nobs_p,1\n',
        'negative_run':'filament_id,segmentation_rle\nobs_p,O\n',
        'oversized_domain':'filament_id,segmentation_rle\nobs_p,'+compress_counts([N+1])+'\n',
        'truncated_counts':'filament_id,segmentation_rle\nobs_p,P\n',
        'noncanonical_count':'filament_id,segmentation_rle\nobs_p,PPPPPPP8\n',
        'malformed_quotes':'filament_id,segmentation_rle\nobs_p,"PPP8\n',
        'empty_file':'',
        'id_whitespace':'filament_id,segmentation_rle\n obs_p,PPP8\n',
        'too_many_instances':'filament_id,segmentation_rle\n'+''.join(f'obs_{i},PPP8\n' for i in range(257))}
    for name,content in invalid_cases.items():
        (fixtures/(name+'.csv')).write_text(content)
        for s in ['A','B']:
            r=grade(fixtures/(name+'.csv'),reference_file,s);assert r['status']=='failed' and r['rawScore'] is None,name
    (fixtures/'bom.csv').write_bytes(b'\xef\xbb\xbf'+exact.read_bytes())
    (fixtures/'crlf.csv').write_bytes(exact.read_bytes().replace(b'\n',b'\r\n'))
    assert all(grade(fixtures/'bom.csv',reference_file,s)['rawScore']==1 for s in ['A','B'])
    assert all(grade(fixtures/'crlf.csv',reference_file,s)['rawScore']==1 for s in ['A','B'])
    suffix=file('suffix_with_underscores',[{'filament_id':'obs_p_extra','segmentation_rle':runs_to_rle([(1,5)])}])
    assert all(grade(suffix,reference_file,s)['rawScore']==1 for s in ['A','B'])
    # Independent C implementation: all selected original polygons, not toy-only QA.
    binary=verification/'verify_codec'
    compiler=subprocess.run(['clang','-O2',str(HERE/'verify_codec.c'),str(HERE/'sources/maskApi.c'),'-lm','-o',str(binary)],capture_output=True,text=True)
    if compiler.returncode:
        raise RuntimeError('COCO verification compilation failed: '+compiler.stderr)
    original_train=load(root/'public/train_annotations.json')
    original_test=load(root/'private/raw_test_annotations.json')
    originals=[a for r in original_train+original_test for a in r['annotations']]
    polys=[poly for a in originals for poly in a['segmentation']]
    payload=''.join(f'{len(poly)//2} 2048 2048 '+' '.join(map(str,poly))+'\n' for poly in polys)
    result=subprocess.run([str(binary)],input=payload,text=True,capture_output=True)
    assert result.returncode==0,result.stderr
    encoded=result.stdout.splitlines();assert len(encoded)==len(polys)
    for poly,coco in zip(polys,encoded):
        assert polygons_to_rle([poly])==coco
    for a in originals:
        assert sum(e-s for s,e in foreground_runs(polygons_to_rle(a['segmentation'])))==a['area']
    for bits in [set(),{0},set(range(16)),{1,4,7,11}]:
        rle=runs_to_rle(bit_runs(bits),4,4)
        assert encode(decode(rle,4,4))==rle
    reference_scores={name:{s:grade(path,root/'private/test_answer.json',s) for s in ['A','B']}
        for name,path in [('sample',root/'public/sample_submission.csv'),('perfect',root/'private/perfect_submission.csv')]}
    expected_perfect=1.0
    assert all(x['rawScore']==expected_perfect for x in reference_scores['perfect'].values())
    check={'ok':True,'same_full_resolution_domain':True,'date_disjoint':True,'physical_image_disjoint':True,
        'all_selected_annotation_batches_preserved':True,'matched_prompt_delta_only':True,
        'independent_pair_examples':examples,'exact_matching_oracle_examples':matching_examples,
        'mask_assignment_and_denominator_examples':mask_examples,
        'compiled_COCO_polygon_examples':len(polys),'source_polygon_areas_verified':len(originals),
        'RLE_roundtrip':True,'invalid_cases_rejected':list(invalid_cases),'BOM_CRLF_accepted':True,
        'reference_containing_no_match_zero_in_both_rules':True,'reference_empty_conventions_verified':True,
        'unmatched_predictions_ignored_in_both_rules':True,'empty_rows_as_absent':True,
        'only_reference_denominator_differs':True,'equal_observation_average':True,'mathematical_witness':witness,'reference_scores':reference_scores}
    save(fixtures/'report.json',check)
    save(root/'researcher-only/checks.json',check)
    consequences(root)
    return check


def consequences(root):
    import numpy as np
    import scipy
    from scipy import ndimage
    with (root/'public/test.csv').open() as f:
        observations=list(csv.DictReader(f))
    target=root/'researcher-only/consequence-predictions'
    target.mkdir(exist_ok=True)
    rows_by_candidate={'highpass_full':[], 'highpass_confidence_top2':[]}
    cached, confidence_records = {}, []
    yy,xx=np.ogrid[:2048,:2048]
    disk=(xx-1023.5)**2+(yy-1023.5)**2<=970**2
    # This disk is a prediction heuristic only; scoring includes the entire image.
    for row in observations:
        key=row['image_path']
        if key not in cached:
            pixels=np.load(root/'public'/key,allow_pickle=False).astype(np.float32)
            residual=pixels-ndimage.gaussian_filter(pixels,sigma=16)
            labels,n=ndimage.label((residual < -10)&disk,structure=np.ones((3,3),dtype=bool))
            areas=np.bincount(labels.ravel())
            dark=np.bincount(labels.ravel(),weights=(-residual).ravel())
            selected=[k for k in range(1,n+1) if areas[k]>=64]
            selected=sorted(selected,key=lambda k:(-dark[k]/areas[k],k))[:256]
            cached[key]=[(k,encode(labels==k),float(dark[k]/areas[k]),int(areas[k])) for k in selected]
        items=cached[key]
        for candidate in rows_by_candidate:
            take=items if candidate=='highpass_full' else items[:2]
            rows_by_candidate[candidate].extend({'filament_id':row['id']+'_'+str(k),'segmentation_rle':rle} for k,rle,conf,area in take)
        confidence_records.extend({'id':row['id'],'filament_id':row['id']+'_'+str(k),'dark_residual_confidence':conf,
            'area':area,'kept_in_top2':j<2} for j,(k,rle,conf,area) in enumerate(items))
    full_rows={(r['filament_id'],r['segmentation_rle']) for r in rows_by_candidate['highpass_full']}
    assert all((r['filament_id'],r['segmentation_rle']) in full_rows for r in rows_by_candidate['highpass_confidence_top2'])
    reports={}
    for name,rows in rows_by_candidate.items():
        artifact=target/(name+'.csv');write_csv(artifact,rows,COLUMNS)
        scores={s:grade(artifact,root/'private/test_answer.json',s) for s in ['A','B']}
        assert all(r['status']=='passed' for r in scores.values())
        assignment=lambda report:[[(p['reference_id'],p['filament_id']) for p in d['matched_pairs']] for d in report['diagnostics']['images']]
        assert assignment(scores['A'])==assignment(scores['B'])
        images=scores['A']['diagnostics']['images']
        reports[name]={'artifact_sha256':sha(artifact),'submitted_instances':len(rows),'scores':scores,
            'missed_reference_count':sum(d['unmatched_reference'] for d in images),
            'matched_reference_count':sum(len(d['matched_pairs']) for d in images),
            'multi_instance_observations_with_misses':sum(d['reference_instances']>1 and d['unmatched_reference']>0 for d in images)}
    p,q=reports['highpass_confidence_top2'],reports['highpass_full']
    da=p['scores']['A']['rawScore']-q['scores']['A']['rawScore']
    db=p['scores']['B']['rawScore']-q['scores']['B']['rawScore']
    details=[]
    for pd,qd in zip(p['scores']['A']['diagnostics']['images'],q['scores']['A']['diagnostics']['images']):
        assert pd['id']==qd['id']
        details.append({'id':pd['id'],'reference_count':pd['reference_instances'],
            'P_matches':len(pd['matched_pairs']),'Q_matches':len(qd['matched_pairs']),
            'P_missed_references':pd['unmatched_reference'],'Q_missed_references':qd['unmatched_reference'],
            'P_A':pd['score_A'],'P_B':pd['score_B'],'Q_A':qd['score_A'],'Q_B':qd['score_B'],
            'P_minus_Q_A':pd['score_A']-qd['score_A'],'P_minus_Q_B':pd['score_B']-qd['score_B']})
    report={'status':'fixed_image_only_baseline_and_exact_confidence_pruned_subset_checked','official_leaderboard_validated':False,
        'reference_sha256':sha(root/'private/test_answer.json'),'fixed_observation_ids':[r['id'] for r in load(root/'private/test_answer.json')],
        'method':'Image minus Gaussian blur sigma16, dark residual<-10, 8-connected components, area>=64; mean negative residual confidence, descending confidence then component label top256. Pruned candidate keeps top2 of exactly these masks and IDs per physical image. Prediction-only radius970 disk at center1023.5. No test-label fitting/tuning; same predictions reused for identical image batches.',
        'parameters_fixed_before_scoring':True,'pruned_is_exact_subset':True,
        'environment':{'numpy':np.__version__,'scipy':scipy.__version__},'confidence_records':confidence_records,'candidates':reports,
        'comparison':{'P':'highpass_confidence_top2','Q':'highpass_full','delta_A':da,'delta_B':db,
            'strict_reversal':da*db<0,'tie_becomes_preference':(abs(da)<1e-12)!=(abs(db)<1e-12),
            'per_observation':details},
        'limits':'Small fixed holdout and simple image-only heuristic. Confidence is a darkness proxy, not calibrated probability. Mathematical witness separate. No selection based on failures or measured reversal; no historical leaderboard replication.'}
    save(root/'researcher-only/consequences.json',report)


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=HERE/'packages-final')
    args=ap.parse_args();print(json.dumps({'ok':verify(args.root)['ok']}))
