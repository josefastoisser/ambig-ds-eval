"""Independent artifact matching, source/split/rebuild and sibling-preservation audit."""
import csv
import io
import json
import math
import re
import sys
import zipfile
from pathlib import Path
import numpy as np
from scipy.optimize import linear_sum_assignment
sys.dont_write_bytecode=True
PAIR=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(PAIR))
from prepare import COMP,GROUP,RUN,RAW,dump,sha,inventory,validate_sources
from age_parser import canonical_values
from grader import evaluate,read_predictions

root=PAIR/'packages-final';lock=json.loads((PAIR/'construction.lock.json').read_text())
e,states=validate_sources(lock,RUN,RAW)
index=json.loads((RUN/'decision_groups.json').read_text())
assert any(r['competition_id']==COMP and r['group_id']==GROUP and r['status']=='complete' for r in index)
queue=json.loads((RUN/'preparation_queues/specify.json').read_text())
assert any(r['competition_id']==COMP and r['group_id']==GROUP for r in queue)
sources={d['source_id']:d for d in e['task_documents']+e['discussion']+e['additional_evidence']}
for tid in ['683992','674908','680135']:
    inp=json.loads((PAIR/'sources/run'/f'stage1/threads/{COMP}/{tid}/input.json').read_text())
    for d in inp['discussion']+inp['task_documents']:
        if d['source_id'] in sources:assert d==sources[d['source_id']]
build=json.loads((root/'researcher-only/BUILD.json').read_text())
assert sha(PAIR/'construction.lock.json')==build['construction_lock_sha256']
for folder,key in [('public','publicFiles'),('private','privateFiles')]:assert inventory(root/folder)==build[key]
for c in ['ambig','A','B']:assert inventory(root/c)==build['conditionFiles'][c]
assert sha(root/'run.mjs')==build['adapter_sha256']
repro=PAIR/'verification/reproduction';repro_files=[f for f in repro.rglob('*') if f.is_file()]
assert repro_files
for f in repro_files:assert sha(f)==sha(root/f.relative_to(repro)),str(f)
refs=json.loads((root/'researcher-only/all-raw-age-values.json').read_text())
split=json.loads((PAIR/'preparation-inputs/split.json').read_text())
partition={r['PXD']:r['partition'] for r in split['rows']}
group={r['PXD']:r['group'] for r in split['rows']}
with zipfile.ZipFile(RAW/(COMP+'.zip')) as z:
    seen_titles={};seen_bodies={};count=0
    for name in z.namelist():
        m=re.fullmatch(r'Training_SDRFs/HarmonizedFiles/Harmonized_(PXD\d+).csv',name)
        if m:
            rows=list(csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig'))))
            columns=[c for c in rows[0] if re.fullmatch(r'Characteristics\[Age\](?:\.\d+)?',c)]
            assert refs[m[1]]==sorted({r[c] for r in rows for c in columns});count+=1
        m=re.fullmatch(r'Training_PubText/PubText/(PXD\d+)_PubText.json',name)
        if m:
            pxd=m[1];pub=json.loads(z.read(name));assert z.read(name)==(root/'public/publications'/f'{pxd}.json').read_bytes()
            title=' '.join(pub.get('TITLE','').casefold().split())
            body=' '.join(json.dumps({k:v for k,v in pub.items() if k!='Raw Data Files'},sort_keys=True,ensure_ascii=False).casefold().split())
            for identity,seen in [(title,seen_titles),(body,seen_bodies)]:
                if not identity:continue
                if identity in seen:assert partition[pxd]==partition[seen[identity]] and group[pxd]==group[seen[identity]]
                seen[identity]=pxd
    assert count==102

def independent(pred,ref,rule):
    p=list(canonical_values(pred));r=list(canonical_values(ref))
    if not p or not r:return float(not p and not r)
    if rule=='A':mass=len(set(p)&set(r))
    else:
        matrix=np.zeros((len(p),len(r)))
        for i,a in enumerate(p):
            for j,b in enumerate(r):
                if a==b:matrix[i,j]=1.
                elif a[0]==b[0]=='interval':
                    matrix[i,j]=sum(float(min(x,y)/max(x,y)) if x or y else 1. for x,y in zip(a[1:],b[1:]))/2
        i,j=linear_sum_assignment(matrix,maximize=True);mass=float(matrix[i,j].sum())
    return 2*mass/(len(p)+len(r))

study=json.loads((PAIR/'consequence-study/consequences.json').read_text())
freeze=json.loads((PAIR/'consequence-study/prediction-freeze.json').read_text())
pointer=json.loads((root/'researcher-only/consequences.json').read_text())
assert sha(PAIR/pointer['report_relative_to_pair'])==pointer['sha256']
assert sha(PAIR/'consequence-study/candidate-bank.json')==freeze['candidate_bank_sha256']
assert freeze['candidate_order']==list(study['validation_scores']) or set(freeze['candidate_order'])==set(study['validation_scores'])
order={n:i for i,n in enumerate(freeze['candidate_order'])}
for rule in ['A','B']:
    winner=min(study['validation_scores'],key=lambda n:(-study['validation_scores'][n][rule]['rawScore'],order[n]))
    assert winner==study['validation_selected'][rule]
    other=study['validation_selected']['B' if rule=='A' else 'A']
    assert study['heldout_own_rule_gains'][rule]==study['test_scores'][winner][rule]['rawScore']-study['test_scores'][other][rule]['rawScore']
ledger=[]
for part,records in freeze['artifacts'].items():
    answer=root/'private/test_answer.json' if part=='test' else PAIR/'consequence-study/validation-answer.json'
    reference=json.loads(answer.read_text())
    assert reference=={p:refs[p] for p in sorted(partition) if partition[p]==part}
    reported=study[part+'_scores']
    for name,meta in records.items():
        file=PAIR/'consequence-study'/meta['path'];assert sha(file)==meta['sha256']
        pred=read_predictions(file);assert list(pred)==list(reference)
        rules={r:evaluate(answer,file,r) for r in ['A','B']};assert rules==reported[name]
        for rule in ['A','B']:
            values={p:independent(pred[p],ref,rule) for p,ref in reference.items()}
            assert abs(math.fsum(values.values())/len(values)-rules[rule]['rawScore'])<1e-12
            assert all(abs(values[p]-rules[rule]['diagnostics']['per_study'][p]['score'])<1e-12 for p in values)
        ledger.append(dict(candidate=name,split=part,package='research_fixed_candidate_bank',scenario='both_rules',intendedScenario=None,artifact_sha256=sha(file),rules=rules))
assert len(ledger)==462 and len(freeze['candidate_order'])==231
before=json.loads((PAIR/'sibling-preservation.before.json').read_text())
after={s:{str(f.relative_to(PAIR.parent/s)):sha(f) for f in sorted((PAIR.parent/s).rglob('*')) if f.is_file()} for s in before}
assert before==after,'Sibling case changed'
dump(PAIR/'sibling-preservation.after.json',after)
native=json.loads((PAIR/'verification/native-selected.json').read_text())
runner=json.loads((root/'researcher-only/runner-checks/latest.json').read_text())
checks=json.loads((root/'researcher-only/checks.json').read_text())
resource=json.loads((PAIR/'consequence-study-resource.json').read_text())
dry=json.loads((PAIR/'verification/dry-runs.json').read_text())
assert all(v['ok'] for v in [native,runner,checks,dry])
assert resource['status']=='complete' and resource['wall_seconds']<1800 and resource['peak_rss_bytes']<4*1024**3
dump(PAIR/'verification/artifact-ledger.json',ledger)
dump(PAIR/'verification/integrity.json',dict(ok=True,raw_preserved=True,frozen_handoff_and_inputs_unchanged=True,
    byte_identical_rebuild_files=len(repro_files),all_artifacts_regraded=len(ledger),independent_Scipy_matching_all_actual_outputs=True,
    raw_age_union_rebuilt_all_102=True,duplicate_publication_titles_and_bodies_do_not_cross_splits=True,
    validation_selection_and_actual_gains_recomputed=True,siblings_unchanged={s:len(v) for s,v in after.items()},
    accepted_completed_states=states,stage1_sources_equal_evidence=True,active_index_and_specify_queue_found=True,
    no_model_calls=True,downloads=0,verification_helpers={str(f.relative_to(PAIR)):sha(f) for f in (PAIR/'verification').glob('*') if f.suffix in ['.py','.mjs']}))
dump(root/'researcher-only/STATUS.json',dict(prepared=True,runner_checked=True,consequence_measured=True,
    consequence_validated_for_main_set=False,human_reviewed=False,main_set_accepted=False,historical_replay=False,
    exploratory=True,prior_annotation_inspection=True,heldout_own_rule_gains=study['heldout_own_rule_gains'],
    remaining_gates=['No two-way held-out improvement: B selected on validation loses to the empty baseline under B.',
      'No strict held-out ranking reversals in this bank; shared candidates can satisfy both rules.',
      'Only14 test studies/13 publication groups,8 numeric and6 empty; no exact held-out age recovery in this bank.',
      'Frozen public annotations inspected during prior exploration; not confirmatory untouched-test evidence.',
      'Reply-author authority and original multi-column scorer not independently verified; age-only A adapted and B proposed.',
      'Independent human review and any external redistribution authorization remain pending.',
      'Docker daemon unavailable; live container/agent execution not validated.'],downloads=0,paid_runs=0,agent_launched=False))
print(json.dumps(dict(ok=True,regraded=len(ledger),byte_identical_rebuild_files=len(repro_files),siblings_unchanged=True,main_set_accepted=False)))
