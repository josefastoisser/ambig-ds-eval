#!/usr/bin/env python3
"""Additional source, reproducibility and selected-artifact audits; no new model selection."""
import argparse,json,shutil,tempfile,re
from pathlib import Path
import numpy as np
import prepare
from common import ROOT,sha,dump,read_submission
from grader import grade
from verify import independent_ssim


def audit():
    root=ROOT/'packages-final';reports={}
    # Deliberate mutation of a disposable evidence copy, never of original sources.
    temp_root=ROOT/'temporary';temp_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='source-mutation-',dir=temp_root,ignore_cleanup_errors=True) as tmp:
        tmp=Path(tmp);shutil.copytree(ROOT/'sources',tmp/'sources');shutil.copyfile(ROOT/'source-lock.json',tmp/'source-lock.json')
        f=tmp/'sources/stage3.json';f.write_text(f.read_text()+' ')
        saved=prepare.ROOT;prepare.ROOT=tmp
        try:
            try:prepare.validate_sources(prepare.DEFAULT_RUN)
            except ValueError as e:assert 'Frozen source changed' in str(e);reports['changed_evidence_rejected']=str(e)
            else:raise AssertionError('Changed evidence accepted')
        finally:prepare.ROOT=saved
    # Both cited original quotes are present in the preserved raw API payload, not just review prose.
    raw=(ROOT/'sources/thread-539685-raw.json').read_text()
    payload=json.loads(raw)['data'];text=json.dumps(payload,ensure_ascii=False)
    assessment=json.loads((ROOT/'sources/stage3.json').read_text())['assessment']
    for item in assessment['evidence']:assert item['quote'] in text
    reports['assessment_quotes_verified_in_original_raw_payload']=True
    # Compare a fresh deterministic build with the canonical file manifest.
    a=json.loads((root/'researcher-only/BUILD.json').read_text());b=json.loads((ROOT/'temporary/rebuild-corrected/researcher-only/BUILD.json').read_text())
    assert a==b;reports['fresh_build_identical']=True;reports['frozen_files_compared']=len(a['files'])
    study=ROOT/'consequence-study';h=json.loads((study/'heldout-scores.json').read_text())
    with np.load(root/'private/test_answer.npz') as z:ids=z['ids'].tolist();truth=z['xi']
    artifacts={}
    for scenario in ['A','B','shared','background_control']:
        file=study/f'selected-{scenario}.csv';p=read_submission(file,ids)
        direct=float(independent_ssim(truth,p).mean(axis=1).mean())
        actual={rule:grade(file,root/'private/test_answer.npz',rule) for rule in ['A','B']}
        expected=h['scores'][h['selected'][scenario]]
        assert all(actual[r]['status']=='passed' for r in ['A','B'])
        assert abs(actual['A']['rawScore']-expected['A'])<1e-9
        assert abs(actual['B']['rawScore']-expected['B'])<1e-9
        assert abs(direct-actual['B']['rawScore'])<1e-11
        artifacts[scenario]={'sha256':sha(file),'rules':actual,'independent_centered_patch_ssim':direct}
    reports['selected_csv_artifact_dual_grades']=artifacts
    shared=h['scores'][h['selected']['shared']];chosenA=h['scores'][h['selected']['A']]
    reports['shared_candidate_dominates_A_selection_on_heldout']=shared['A']<chosenA['A'] and shared['B']>chosenA['B']
    reports['review']={'two_way_selected_pair_gains':h['two_way_point_threshold_pass'],'all_three_simulation_gains_positive_each_rule':all(all(x>0 for x in h['gains_higher_is_better'][r]['per_simulation']) for r in ['A','B']),
        'exact_signflip_p_each_rule':{r:h['gains_higher_is_better'][r]['exact_signflip_one_sided_p'] for r in ['A','B']},
        'criterion_3_admitted':False,'human_reviewed':False,'conclusion':'Two-way gains observed for validation-selected A/B pair. The validation-selected shared compromise dominates A choice on held-out averages; A selection generalizes imperfectly. Three held-out simulations cannot establish robust independent admission. No new candidates selected or scores used for tuning.'}
    dump(root/'researcher-only/preparation-audit.json',reports)
    dump(root/'researcher-only/consequence-review.json',reports['review']|{'shared_candidate_dominates_A_selection_on_heldout':reports['shared_candidate_dominates_A_selection_on_heldout']})
    return {'ok':True,'selected_csv_artifacts_checked':4,'shared_dominates_A_heldout':reports['shared_candidate_dominates_A_selection_on_heldout'],'evidence_mutation_rejected':True,'fresh_build_identical':True}

if __name__=='__main__':print(json.dumps(audit(),indent=2))
