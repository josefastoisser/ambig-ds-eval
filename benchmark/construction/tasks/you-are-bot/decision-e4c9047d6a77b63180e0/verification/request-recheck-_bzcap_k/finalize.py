#!/usr/bin/env python3
"""Consolidate only the new request-local evidence; never overwrite old reports."""
from pathlib import Path
import json
import hashlib

OUT=Path(__file__).resolve().parent
CASE=OUT.parent.parent
def read(p): return json.loads(p.read_text())
audit=read(OUT/'audit.json')
assert audit['ok']
bank=read(OUT/'consequences/consequences.json')
status={
 'competition_id':'you-are-bot','group_id':CASE.name,'construction_revision':'qc-20261018-v2',
 'prepared':True,'deterministic_preparation_verified':True,'runner_checked_offline':True,
 'consequence_evaluated':True,'two_way_consequence_validated':False,
 'accepted_for_main_adaptation_set':False,'human_reviewed':False,'release_permission_verified':False,
 'status':'prepared_offline_runner_checked_two_way_gate_not_met',
 'canonical_packages':str(CASE/'packages-final'),'preparation_script':str(CASE/'prepare.py'),
 'existing_reviewed_implementation_reused_unchanged':True,
 'canonical_build_and_prior_archives_preserved':True,
 'frozen_current_split_preserved':True,'frozen_training_exclusions_applied':2,
 'validation_test_membership_preserved':True,'raw_sources_preserved':True,
 'source_authority':{
   'A':'Recovered official Evaluation page establishes LogLoss and minimization; exact clipping/numerics are researcher completions.',
   'B':'ROC AUC is named in the original participant question; this is a discussion-grounded alternative.',
   'historical_status':'Metric omission is an explicit researcher intervention; historical page wording and reply-author authority are not independently verified.'
 },
 'split_dialogues':{'train':489,'validation':145,'test':150},
 'split_participant_rows':{'train':978,'validation':290,'test':300},
 'both_human_dialogues':{'raw':247,'active_by_partition':audit['both_human_dialogues_by_active_partition']},
 'no_exactly_one_bot_assumption':True,'cross_partition_near_duplicate_pairs':0,
 'checks':{'deterministic_files':47,'independent_metric_examples':86,
           'malformed_submission_types_rejected':14,'guard_refusals':15,
           'native_package_scenario_cells':4,'dry_run_cells_from_arbitrary_cwd':4,
           'selected_and_baseline_native_grading_cells':12,
           'all_candidate_predictions_independently_dual_scored':102,
           'group_disjoint_training_calibration':True,
           'minimal_scenario_answerer_context_verified':True,
           'private_label_and_grader_isolation_verified':True},
 'candidate_count':bank['candidate_count'],'public_validation_selections':bank['selections'],
 'selected_test_scores':bank['selected_test_scores'],'held_out_gains':bank['held_out_gains'],
 'grouped_uncertainty':bank['grouped_uncertainty'],'resource_observation':bank['resource_observation'],
 'consequence_conclusion':'Calibrated common hybrid reduces loss and preserves AUC. B own-rule gain is zero; do not claim two-way adaptation.',
 'missing_local_assets':[],
 'limitations':[
  'No live container/model execution; local two-thread timing and RSS do not establish hard container CPU/memory enforcement.',
  'Independent human acceptance and redistribution permission review remain pending.',
  'Public labels were previously inspected; exploratory reconstruction, not untouched confirmatory evidence.',
  'Lexical duplicate audit does not establish or exclude shared human/bot identities or semantic paraphrases.',
  'Original pre-QC split was repaired before this request; current frozen QC-v2 groups and exclusions are unchanged.',
  'Historical clarification authority, original page revision and evaluator change remain unverified.'
 ],
 'downloads':0,'paid_agent_runs':0,'model_calls':0,
 'evidence':{}
}
for key in ['audit.json','package-verification.json','guard-checks.json','dry-run-checks.json',
            'selected-candidate-grading.json','fresh-build/researcher-only/runner-checks/latest.json',
            'consequences/candidate-plan.json','consequences/validation-selection.json','consequences/consequences.json']:
 p=OUT/key
 status['evidence'][key]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
(OUT/'readiness.json').write_text(json.dumps(status,indent=2)+'\n')
print(json.dumps({'ok':True,'status':status['status'],'report':str(OUT/'readiness.json')}))
