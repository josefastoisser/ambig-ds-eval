"""Audit raw rows, frozen populations, every actual artifact and native evidence."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='2'
import csv
import json
import math
import sys
import zipfile
from pathlib import Path
import numpy as np
import pandas as pd
sys.dont_write_bytecode=True
PAIR=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(PAIR))
from prepare import COMP,GROUP,RUN,RAW,dump,sha,inventory,validate_sources
from data import load_dataset,property_groups,bucket
from grader import evaluate,read_submission

root=PAIR/'packages-final';lock=json.loads((PAIR/'construction.lock.json').read_text())
e,states=validate_sources(lock,RUN,RAW)
index=json.loads((RUN/'decision_groups.json').read_text())
assert any(r['competition_id']==COMP and r['group_id']==GROUP and r['status']=='complete' for r in index)
sources={d['source_id']:d for d in e['task_documents']+e['discussion']+e['additional_evidence']}
for tid in ['574706','582760','588017','588229','591388','591434']:
    inp=json.loads((PAIR/'sources/run'/f'stage1/threads/{COMP}/{tid}/input.json').read_text())
    for d in inp['discussion']+inp['task_documents']:
        if d['source_id'] in sources:assert d==sources[d['source_id']]
build=json.loads((root/'researcher-only/BUILD.json').read_text())
assert sha(PAIR/'construction.lock.json')==build['construction_lock_sha256']
for folder,key in [('public','publicFiles'),('private','privateFiles')]:assert inventory(root/folder)==build[key]
for c in ['ambig','A','B']:assert inventory(root/c)==build['conditionFiles'][c]
assert sha(root/'run.mjs')==build['adapter_sha256']
repro=PAIR/'verification/reproduction';files=[f for f in repro.rglob('*') if f.is_file()];assert files
for f in files:assert sha(f)==sha(root/f.relative_to(repro)),str(f)
split=json.loads((PAIR/'preparation-inputs/split.json').read_text())
with zipfile.ZipFile(RAW/(COMP+'.zip')) as z:raw,audit=load_dataset(z,split)
train=pd.read_csv(root/'public/train.csv',dtype={'id':str});fit_record=json.loads((PAIR/'consequence-study/training-partition.json').read_text())
gs=property_groups(train);cal=np.array([bucket('calibration:'+g)==0 for g in gs])
assert fit_record['fit_ids']==train.id[~cal].tolist() and fit_record['calibration_ids']==train.id[cal].tolist()
assert set(gs[cal]).isdisjoint(set(gs[~cal])) and pd.to_datetime(train.sale_date).max()<pd.Timestamp('2023-01-01')
study=json.loads((PAIR/'consequence-study/consequences.json').read_text());freeze=json.loads((PAIR/'consequence-study/prediction-freeze.json').read_text())
selection=json.loads((PAIR/'consequence-study/validation-selection.json').read_text())
pointer=json.loads((root/'researcher-only/consequences.json').read_text())
assert sha(PAIR/pointer['report_relative_to_pair'])==pointer['sha256']
assert sha(PAIR/'consequence-study/candidate-bank.json')==freeze['candidate_bank_sha256']
assert sha(PAIR/'consequence-study/validation-selection.json')==freeze['validation_selection_sha256']
order={n:i for i,n in enumerate(freeze['candidate_order'])}
for rule in ['A','B']:assert min(study['validation_scores'],key=lambda n:(study['validation_scores'][n][rule],order[n]))==study['validation_selected'][rule]
ledger=[];unique={};selected_arrays={};row_diagnostics={}
for part,records in freeze['artifacts'].items():
    f=raw[part];ids=f.id.astype(str).tolist();y=f.sale_price.to_numpy(float);h=(pd.to_datetime(f.sale_date)<'2023-01-01').to_numpy()
    assert len(ids)==10000 and int(h.sum())==9858 and int((~h).sum())==142
    answer=root/'private/test_answer.csv' if part=='test' else PAIR/'verification/validation-answer.csv'
    if part=='validation':
        frame=f[['id','sale_price','sale_date']].copy();frame['historical']=h.astype(int);frame.to_csv(answer,index=False,lineterminator='\n')
    truth=pd.read_csv(answer,dtype={'id':str});assert truth.id.tolist()==ids and np.array_equal(truth.sale_price.to_numpy(float),y)
    assert truth.historical.to_numpy(bool).tolist()==h.tolist()
    reported=study[part+'_scores'];distinct={}
    for name,meta in records.items():
        file=PAIR/'consequence-study'/meta['path'];assert sha(file)==meta['sha256'];distinct.setdefault(meta['sha256'],name)
        pi,l,u=read_submission(file);assert pi==ids
        l=np.array(l);u=np.array(u);cover=(l<=y)&(y<=u)
        # Independent quantile-score identity; no call to grader.losses or metrics.
        e_lower=y-l;e_upper=y-u
        w=20*(np.where(e_lower>=0,.05*e_lower,-.95*e_lower)+np.where(e_upper>=0,.95*e_upper,-.05*e_upper))
        assert np.isfinite(w).all() and (l<=u).all()
        rules={r:evaluate(answer,file,r) for r in ['A','B']}
        for rule,mask in [('A',np.ones(len(ids),dtype=bool)),('B',h)]:
            result=rules[rule];assert result['valid'] and result['direction']=='minimize'
            expected=math.fsum(w[mask])/int(mask.sum());assert math.isclose(expected,result['rawScore'],rel_tol=1e-12,abs_tol=1e-8)
            assert math.isclose(expected,reported[name][rule],rel_tol=1e-12,abs_tol=1e-8)
            assert result['diagnostics']['scored_rows']==(10000 if rule=='A' else 9858)
            for stratum,m in [('all',np.ones(len(ids),dtype=bool)),('historical',h),('newer',~h)]:
                diag=result['diagnostics']['strata'][stratum];ind=math.fsum(w[m])/int(m.sum())
                assert diag['n']==int(m.sum()) and math.isclose(diag['mean_winkler_loss'],ind,rel_tol=1e-12,abs_tol=1e-8)
                assert diag['empirical_coverage']==float(cover[m].mean())
            assert math.isclose(result['rawScore'],-result['diagnostics']['oriented_score'],rel_tol=1e-14)
        assert math.isclose(rules['A']['rawScore'],.9858*rules['A']['diagnostics']['strata']['historical']['mean_winkler_loss']+.0142*rules['A']['diagnostics']['strata']['newer']['mean_winkler_loss'],rel_tol=1e-12)
        ledger.append(dict(candidate=name,split=part,package='research_fixed_candidate_bank',scenario='both_rules',intendedScenario=None,artifact_sha256=sha(file),rules=rules))
        if part=='test' and name in [*study['validation_selected'].values(),'validation_stratum_shared']:
            selected_arrays[name]=np.column_stack([l,u]);row_diagnostics[name]=w
    unique[part]=dict(unique_artifacts=len(distinct),representatives=list(distinct.values()))
    shared=np.array(read_submission(PAIR/'consequence-study'/records['validation_stratum_shared']['path'])[1:]).T
    ingredients=study['shared_hybrid']['ingredients']
    for stratum,mask in [('historical',h),('newer',~h)]:
        other=np.array(read_submission(PAIR/'consequence-study'/records[ingredients[stratum]]['path'])[1:]).T
        assert np.array_equal(shared[mask],other[mask])
    selected_arrays_part={r:np.array(read_submission(PAIR/'consequence-study'/records[n]['path'])[1:]).T for r,n in study['validation_selected'].items()}
    assert np.array_equal(selected_arrays_part['A'][h],selected_arrays_part['B'][h]),'Selected historical predictions unexpectedly differ'
assert len(ledger)==study['artifacts']==256 and study['candidate_count']==128
sa,sb=study['validation_selected']['A'],study['validation_selected']['B']
delta=row_diagnostics[sb]-row_diagnostics[sa];h=(pd.to_datetime(raw['test'].sale_date)<'2023-01-01').to_numpy()
assert math.isclose(float(delta.mean()),study['heldout_own_rule_loss_reductions']['A'],rel_tol=1e-10,abs_tol=1e-8)
assert float(-delta[h].mean())==study['heldout_own_rule_loss_reductions']['B']==0.
months=pd.to_datetime(raw['test'].sale_date).dt.strftime('%Y-%m').to_numpy();blocks=[]
for month in sorted(set(months)):
    use=months==month;blocks.append(dict(month=month,newer=bool((~h[use]).all()),rows=int(use.sum()),A_loss_reduction=float(delta[use].mean()),B_loss_reduction=float(-delta[use].mean()) if h[use].any() else None))
before=json.loads((PAIR/'sibling-preservation.before.json').read_text())
after={s:{str(f.relative_to(PAIR.parent/s)):sha(f) for f in sorted((PAIR.parent/s).rglob('*')) if f.is_file()} for s in before}
assert before==after,'Sibling case changed';dump(PAIR/'sibling-preservation.after.json',after)
native=json.loads((PAIR/'verification/native-selected.json').read_text());runner=json.loads((root/'researcher-only/runner-checks/latest.json').read_text())
checks=json.loads((root/'researcher-only/checks.json').read_text());dry=json.loads((PAIR/'verification/dry-runs.json').read_text());resource=json.loads((PAIR/'consequence-study-resource.json').read_text())
assert all(r['ok'] for r in [native,runner,checks,dry])
assert resource['status']=='complete' and resource['wall_seconds']<1800 and resource['peak_rss_bytes']<4*1024**3
assert all(pool['num_threads']<=2 for pool in study['numerical_threadpools'])
dump(PAIR/'verification/artifact-ledger.json',ledger);dump(PAIR/'verification/unique-artifacts.json',unique);dump(PAIR/'verification/month-block-diagnostics.json',blocks)
common=study['common_winners']['test'][0]
dump(PAIR/'verification/integrity.json',dict(ok=True,raw_preserved=True,frozen_handoff_unchanged=True,byte_identical_rebuild_files=len(files),
    all_artifacts_regraded=len(ledger),independent_pinball_identity_all_actual_predictions=True,full_10000_output_rows_under_both_rules=True,
    newer_share_unchanged=.0142,group_and_selection_hashes_reconstructed=True,all_113587_training_rows_retained=True,
    fit_calibration_property_disjoint=True,unused_later_rows_not_fitted=True,all_heldout_prices_verified_against_original=True,
    same_selected_historical_predictions=True,shared_hybrid_reconstructed_from_public_validation_ingredients=True,
    strict_two_way_selected_improvement=False,descriptive_heldout_common_winner=common,heldout_not_used_to_reselect=True,
    siblings_unchanged={s:len(v) for s,v in after.items()},stage1_sources_equal_evidence=True,source_states=states,active_index_found=True,
    verification_helpers={str(f.relative_to(PAIR)):sha(f) for f in (PAIR/'verification').glob('*') if f.suffix in ['.py','.mjs']}))
dump(root/'researcher-only/STATUS.json',dict(prepared=True,runner_checked=True,consequence_measured=True,consequence_validated_for_main_set=False,
    human_reviewed=False,main_set_accepted=False,historical_replay=False,exploratory=True,prior_annotation_inspection=True,
    heldout_own_rule_loss_reductions=study['heldout_own_rule_loss_reductions'],remaining_gates=[
      'A gain is small and property/date bootstrap intervals include zero; B gain is zero with identical historical predictions.',
      'Shared date-aware solutions can satisfy both rules; strict bank reversals are not two-way adaptation evidence.',
      'Only142 newer test rows across13 months, one frozen split and retrospective features not verified as-of snapshots.',
      'Previously inspected public annotations make this exploratory; independent human review pending.',
      'Actual Kaggle masks/history/role authority not verified; both masks are proposed reconstructed scenarios.',
      'Docker daemon unavailable; no live agent/container execution validated.','External redistribution authorization not established.'],
    paid_runs=0,downloads=0,agent_launched=False))
print(json.dumps(dict(ok=True,byte_identical_rebuild_files=len(files),artifacts_regraded=len(ledger),siblings_unchanged=True,newer_share=.0142,main_set_accepted=False)))
