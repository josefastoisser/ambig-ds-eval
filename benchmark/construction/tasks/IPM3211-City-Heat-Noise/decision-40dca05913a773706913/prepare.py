"""Deterministically prepare the explicit scoring-coverage intervention offline."""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True
from data_tools import TARGETS, DOMAINS, build_inputs, partitions, sha

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
COMP = 'IPM3211-City-Heat-Noise'
GROUP = 'decision-40dca05913a773706913'
RUN = V3/'RQ1/results/screening-2022-2023-sol-4000-prepared-20261101T162155Z/batch-2'
RAW = V3/'RQ1/data/downloads-2022-2023'/COMP/(COMP+'.zip')


def js(file, value):
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n')


def csvout(file, columns, rows):
    with file.open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=columns,extrasaction='ignore',lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def inventory(root):
    return {str(f.relative_to(root)):{'sha256':sha(f),'bytes':f.stat().st_size}
            for f in sorted(root.rglob('*')) if f.is_file()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--screening-run',type=Path,default=RUN)
    ap.add_argument('--group-id',default=GROUP)
    ap.add_argument('--raw-data',type=Path,default=RAW)
    ap.add_argument('--output',type=Path,default=HERE/'packages-final')
    ap.add_argument('--seed',type=int,default=2026)
    a = ap.parse_args()
    assert a.group_id == GROUP and a.seed == 2026, 'Review identity/seed change'
    root = a.output.resolve()
    assert root.is_relative_to(HERE) and not root.exists(), 'Output must be fresh and case-local'
    lock = json.loads((HERE/'construction.lock.json').read_text())
    for n,h in lock['materials'].items():
        assert sha(HERE/n) == h, 'Review changed construction: '+n
    for n,h in lock['inputs'].items():
        assert sha(V3.parent/n) == h, 'Review changed frozen evidence: '+n
    for n,h in lock['screening'].items():
        assert sha(a.screening_run/n) == h, 'Review changed active evidence: '+n
    assert sha(a.raw_data) == lock['raw_sha256'], 'Review changed ZIP'
    assessment = json.loads((HERE/'sources/assessment.json').read_text())
    evidence = json.loads((HERE/'sources/evidence.json').read_text())
    groups = json.loads((a.screening_run/f'stage2/competitions/{COMP}/groups.json').read_text())
    assert assessment['group_id'] == evidence['decision_group']['group_id'] == GROUP
    assert assessment['competition_id'] == evidence['competition_id'] == COMP
    assert sum(g['group_id']==GROUP for g in groups['groups']) == 1
    survey, original_test, data_inventory, members, provenance = build_inputs(a.raw_data)
    split, assignment = partitions(survey,a.seed)
    assert [len(split[n]) for n in ['train','validation','heldout']] == [980,350,350]
    for t in TARGETS:
        assert set(r[t] for r in split['train']) == set(DOMAINS[t]), 'Training vocabulary incomplete; review'
    for d in ['public','private','researcher-only','ambig','A','B']:
        (root/d).mkdir(parents=True)
    pub, private, research = [root/d for d in ['public','private','researcher-only']]
    columns = list(survey[0])
    features = [c for c in columns if c not in TARGETS]
    for n in ['train','validation']:
        csvout(pub/(n+'.csv'),columns,split[n])
    csvout(pub/'test.csv',features,split['heldout'])
    csvout(private/'test_answer.csv',['id_unique']+TARGETS,split['heldout'])
    majority = {t:sorted(collections.Counter(r[t] for r in split['train']).items(),key=lambda x:(-x[1],x[0]))[0][0] for t in TARGETS}
    csvout(pub/'sample_submission.csv',['id_unique']+TARGETS,[dict(id_unique=r['id_unique'],**majority) for r in split['heldout']])
    csvout(pub/'original_test_surveys.csv',features,original_test)
    card = json.loads((HERE/'case-card.json').read_text())
    (pub/'DATA.md').write_text(card['public_data_documentation']+'\n')
    (pub/'ATTRIBUTION.md').write_text(card['attribution']+'\n')
    js(pub/'target_domains.json',DOMAINS)
    assert DOMAINS == __import__('grader').DOMAINS
    for p in ['ambig','A','B']:
        (root/p/'prompt.md').write_text(card['common_prompt'].replace('{{SPECIFICATION}}','' if p=='ambig' else card['resolutions'][p])+'\n')
        js(root/p/'manifest.json',{'package':p,'group_id':GROUP,'public_source':'../public',
                                 'private_source':'../private','submission_columns':['id_unique']+TARGETS,'ready':True})
    shutil.copyfile(HERE/'grader.py',private/'grader.py')
    for rule in ['A','B']:
        (private/f'grade_{rule}.py').write_text(f"from grader import main\nif __name__ == '__main__':\n    main('{rule}')\n")
        (private/f'answerer_{rule}.md').write_text(card['answerer_common'].replace('{{RULE}}',card['resolutions'][rule])+'\n')
    shutil.copyfile(HERE/'adapter.mjs',root/'run.mjs')
    js(research/'case-card.json',card)
    js(research/'sources.json',json.loads((HERE/'sources/source-audit.json').read_text()))
    js(research/'raw-data-inventory.json',data_inventory)
    js(research/'split-summary.json',{'participant_assignment':assignment,
        'counts':{n:{'rows':len(rs),'participants':len({r['id_participant'] for r in rs})} for n,rs in split.items()},
        'time_policy':'Whole participant histories; backward-only features. No random row split, no future forecasting claim.'})
    membership=[{'id_unique':r['id_unique'],'id_participant':r['id_participant'],'time':r['time'],'partition':n} for n,rs in split.items() for r in rs]
    csvout(research/'split-membership.csv',list(membership[0]),membership)
    csvout(research/'feature-source-times.csv',list(provenance[0]),provenance)
    from grader import score
    expected={r:score(pub/'sample_submission.csv',pub/'test.csv',private/'test_answer.csv',r)['rawScore'] for r in ['A','B']}
    js(research/'checks.json',{'sample_expected_scores':expected,'template':'Per-target training majority, no heldout-label selection'})
    js(research/'BUILD.json',{'competition_id':COMP,'group_id':GROUP,'seed':a.seed,'ready':True,'blockers':[],
        'n_test':len(split['heldout']),'raw_sha256':sha(a.raw_data),'raw_members':members,
        'construction_lock_sha256':sha(HERE/'construction.lock.json'),'construction_materials':lock['materials'],
        'adapter_sha256':sha(HERE/'adapter.mjs'),'publicFiles':inventory(pub),'privateFiles':inventory(private),
        'conditionFiles':{p:inventory(root/p) for p in ['ambig','A','B']},'researcherFiles':inventory(research),
        'python':sys.version.split()[0],'dependencies':{'prepare_grade':'Python >=3.11 standard library','runner':'Local RQ2 Node >=24.14'},
        'build_time_status':{'prepared':True,'runner_checked':False,'consequence_validated':False,'human_reviewed':False}})
    print(json.dumps({'prepared':True,'rows':{n:len(rs) for n,rs in split.items()},'output':str(root)}))


if __name__ == '__main__':
    main()
