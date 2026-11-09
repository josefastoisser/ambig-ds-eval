#!/usr/bin/env python3
"""Additional read-only provenance, candidate, grouping and preservation audit."""
import csv
import hashlib
import json
import math
from pathlib import Path
from collections import Counter
from itertools import groupby

OUT = Path(__file__).resolve().parent
CASE = OUT.parent.parent
V3 = next(p for p in OUT.parents if (p/'RQ2/config.mjs').is_file())
RUN = V3/'RQ1/results/community-2025-recovered-639-sol-20261018T100311Z'
GROUP = CASE.name
ROOT = OUT/'fresh-build'
def read(p): return json.loads(p.read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(x): return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
def rows(p):
    with p.open(newline='', encoding='utf-8') as f: return list(csv.DictReader(f))
def inventory(p): return {str(f.relative_to(p)):sha(f) for f in sorted(p.rglob('*')) if f.is_file()}
def score(y, p):
    # Scalar loss and sorted score blocks (independent of production rank-sum).
    loss = math.fsum(-math.log(max(1e-15,min(1-1e-15,x)) if t else 1-max(1e-15,min(1-1e-15,x))) for t,x in zip(y,p))/len(y)
    positive=sum(y); negative=len(y)-positive
    assert positive and negative
    lower_neg=0; credit=0.
    for prob, block in groupby(sorted(zip(p,y)), lambda x:x[0]):
        block=list(block); pos=sum(t for _,t in block); neg=len(block)-pos
        credit += pos*(lower_neg+.5*neg); lower_neg += neg
    return {'A':loss, 'B':credit/(positive*negative)}

lock=read(CASE/'construction.lock.json')
for k,v in lock['materials'].items(): assert sha(CASE/k)==v, k
for k,v in lock['screening'].items():
    assert sha(RUN/k)==v['sha256'] and (RUN/k).stat().st_size==v['bytes'],k
spec=read(CASE/'preparation_spec.json')
for item in spec['inputs']:
    f=V3/item['path']; assert sha(f)==item['sha256'] and f.stat().st_size==item['bytes']
accepted=[]
for folder in [RUN/'stage1/threads/you-are-bot/572987',RUN/'stage1/threads/you-are-bot/693947',
               RUN/'stage3/competitions/you-are-bot'/GROUP]:
    state=read(folder/'state.json')
    assert state['status']=='complete'
    for name in ['input','output']:
        value=read(folder/(name+'.json'))
        assert digest(value)==state[name+'_sha256']
        assert value==read(folder/state['version_path']/(name+'.json'))
    accepted.append({'folder':str(folder.relative_to(V3)), 'accepted_identity':state['identity'],
                     'input_sha256':state['input_sha256'],'output_sha256':state['output_sha256']})
q=next(x for x in read(RUN/'preparation_queues/prepare.json') if x['group_id']==GROUP)
stage3=RUN/'stage3/competitions/you-are-bot'/GROUP
evidence=RUN/'stage2/competitions/you-are-bot/evidence'/(GROUP+'.json')
assert q['assessment_sha256']==digest(read(stage3/'output.json'))
assert q['evidence_sha256']==digest(read(evidence))==digest(read(stage3/'input.json'))
assert read(evidence)==read(CASE/'sources/screening-evidence.json')
assert read(RUN/'stage2/competitions/you-are-bot/groups.json')['competition_id']=='you-are-bot'

before=read(OUT/'before.json')
assert inventory(CASE/'packages-final')==before['canonical_files']
assert {'packages-old/'+k:v for k,v in inventory(CASE/'packages-old').items()}==before['prior_archive_files']
for k,v in before['core_files'].items(): assert sha(CASE/k)==v, k
for k,v in before['sibling_files'].items(): assert sha(CASE.parent/k)==v,k
build=read(ROOT/'researcher-only/BUILD.json')
reproduced={}
for area,key in [('public','publicFiles'),('private','privateFiles')]:
    reproduced.update({area+'/'+k:v['sha256'] for k,v in build[key].items()})
for condition,files in build['conditionFiles'].items():
    reproduced.update({condition+'/'+k:v['sha256'] for k,v in files.items()})
for k,v in build['researcherFiles'].items(): reproduced['researcher-only/'+k]=v['sha256']
reproduced['researcher-only/BUILD.json']=sha(ROOT/'researcher-only/BUILD.json')
reproduced['run.mjs']=sha(ROOT/'run.mjs')
assert len(reproduced)==47
for k,v in reproduced.items(): assert sha(ROOT/k)==v==sha(CASE/'packages-final'/k),k

split=read(CASE/'preparation-inputs/split.json')
assert split==read(ROOT/'researcher-only/split.json')
mapping={r['dialog_id']:r for r in split['rows']}
excluded=set(split['near_duplicate_purge']['excluded_training_dialogue_ids'])
data={p:rows(ROOT/'public'/(p+'.csv')) for p in ['train','validation','test']}
train_ids={r['ID'] for r in data['train']}
for part,rr in data.items():
    assert all(mapping[r['dialog_id']]['partition']==part for r in rr)
    assert not excluded & {r['dialog_id'] for r in rr}
    assert set(r['dialog_id'] for r in rr)=={d for d,x in mapping.items() if x['partition']==part and d not in excluded}
folds=read(OUT/'consequences/training-folds.json')
covered=Counter()
for fold in folds:
    fit=set(fold['fit_ids']); cal=set(fold['calibration_ids'])
    assert not fit&cal and fit|cal==train_ids
    def groups(ids): return {mapping[x.rsplit('_',1)[0]]['dependence_group_sha256'] for x in ids}
    assert not groups(fit)&groups(cal)
    covered.update(cal)
assert set(covered)==train_ids and set(covered.values())=={1}
testtruth=rows(ROOT/'private/test_answer.csv')
assert [r['ID'] for r in testtruth]==[r['ID'] for r in data['test']]
both_human={}
for part in data:
    labelled=data[part] if part!='test' else [{**a,**b} for a,b in zip(data['test'],testtruth)]
    by_dialog={}
    for r in labelled: by_dialog.setdefault(r['dialog_id'],[]).append(int(r['is_bot']))
    assert all(len(y)==2 for y in by_dialog.values())
    both_human[part]=sum(y==[0,0] for y in by_dialog.values())
selection=read(OUT/'consequences/validation-selection.json')
bank=read(OUT/'consequences/consequences.json')
assert selection['test_labels_opened'] is False
assert sha(OUT/'consequences/candidate-plan.json')==selection['plan_sha256']
assert sha(OUT/'consequences/validation-selection.json')==bank['validation_selection_sha256']
assert sha(ROOT/'private/test_answer.csv')==bank['test_reference_sha256']
for k,v in selection['prediction_files'].items():
    f=OUT/'consequences/predictions'/k
    assert sha(f)==v['sha256'] and f.stat().st_size==v['bytes']
scores={}
for part in ['validation','test']:
    ref=data['validation'] if part=='validation' else testtruth
    y=[int(r['is_bot']) for r in ref]
    scores[part]={}
    for file in sorted((OUT/'consequences/predictions'/part).glob('*.csv')):
        predicted=rows(file)
        assert [r['ID'] for r in predicted]==[r['ID'] for r in ref]
        p=[float(r['is_bot']) for r in predicted]
        assert all(math.isfinite(v) and 0<=v<=1 for v in p)
        got=score(y,p); scores[part][file.stem]=got
        want=selection['validation_scores'][file.stem] if part=='validation' else bank['test_scores'][file.stem]
        assert all(abs(got[k]-want[k])<1e-12 for k in ['A','B'])
    assert len(scores[part])==51
v=scores['validation']
a=sorted(v,key=lambda k:(v[k]['A'],k));b=sorted(v,key=lambda k:(-v[k]['B'],k))
chosen={'A':a[0],'B':b[0],'common':min(v,key=lambda k:(a.index(k)+b.index(k),k))}
assert chosen==selection['selections']==bank['selections']
a=scores['test'][chosen['A']];b=scores['test'][chosen['B']]
gains={'A_loss_gain':b['A']-a['A'],'B_auc_gain':b['B']-a['B']}
assert all(abs(gains[k]-bank['held_out_gains'][k])<1e-12 for k in gains)
assert read(OUT/'consequences/consequences.json')['test_scores']==read(CASE/'verification/consequences-qc-v2/consequences.json')['test_scores']
assert not bank['criterion_3_pass'] and gains['B_auc_gain']==0
# Verify strong common calibration keeps the complete held-out ordering.
def probabilities(name): return [float(r['is_bot']) for r in rows(OUT/'consequences/predictions/test'/(name+'.csv'))]
p=probabilities('common_hybrid');qcal=probabilities('common_hybrid_sigmoid')
assert sorted(range(len(p)),key=lambda i:p[i])==sorted(range(len(p)),key=lambda i:qcal[i])
for file in ['package-verification.json','guard-checks.json','dry-run-checks.json','selected-candidate-grading.json']:
    assert read(OUT/file)['ok']
runner=read(ROOT/'researcher-only/runner-checks/latest.json');assert runner['ok']
report={'ok':True,'accepted_source_states':accepted,'construction_and_frozen_assets_verified':True,
 'canonical_build_and_prior_archives_unchanged':True,'raw_archive_hash_verified':True,
 'frozen_split_byte_identical':True,'validation_and_test_ids_unchanged':True,
 'frozen_training_exclusions_retained':sorted(excluded),'both_human_dialogues_by_active_partition':both_human,
 'no_forced_pairing':True,'reproduced_core_files':len(reproduced),'training_folds_group_disjoint':True,
 'all_51_candidates_independently_dual_scored_on_both_partitions':True,
 'public_validation_selection_reproduced':chosen,'candidate_test_scores_identical_to_prior_QC_v2':True,
 'common_calibration_preserves_heldout_ordering':True,'held_out_gains':gains,
 'runner_cells':len(runner['reports']),'native_candidate_cells':len(read(OUT/'selected-candidate-grading.json')['reports']),
 'scope':'Read-only audit plus separate new reports; frozen source/build code unchanged.'}
(OUT/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='accepted_source_states'},indent=2))
