"""Prepare matched, source-locked age-only numeric-credit packages offline."""
import argparse
import csv
import hashlib
import io
import importlib.metadata
import json
import shutil
import sys
import zipfile
from pathlib import Path

PAIR = Path(__file__).resolve().parent
V3 = next(p for p in PAIR.parents if (p / 'RQ2/TASK_PACKAGE_CONTRACT.md').exists())
COMP = 'harmonizing-the-data-of-your-data'
GROUP = 'decision-d2dc346e1676fb92ae1d'
RUN = V3 / 'RQ1/results/community-2026-batch-05'
RAW = V3 / 'downloads' / COMP
from data import load_dataset
from age_parser import canonical_values
from strengthen_context import context as training_context

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(x): return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
def digest(x): return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
def dump(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
def inventory(root):
    return {str(p.relative_to(root)): dict(sha256=sha(p), bytes=p.stat().st_size) for p in sorted(root.rglob('*')) if p.is_file()}
def write_csv(p, columns, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(columns); w.writerows(rows)



def validate_sources(lock, run, raw):
    for name, version in lock['dependencies'].items():
        assert importlib.metadata.version(name) == version, 'Dependency changed; reproduce the recorded environment: ' + name
    for name, h in lock['materials'].items(): assert sha(PAIR / name) == h, 'Construction changed; review required: ' + name
    for entry in lock['sources']:
        rel = entry['path']
        current = run / rel[4:] if rel.startswith('run/') else raw / rel[4:] if rel.startswith('raw/') else V3 / rel
        assert sha(PAIR / 'sources' / rel) == entry['sha256'], 'Frozen source changed: ' + rel
        if entry.get('validation_scope') == 'requested_review_entry':
            row = json.loads(current.read_text())['reviews'][COMP + '/' + GROUP]
            assert digest(row) == entry['requested_entry_sha256'], 'Requested review changed; review required'
        else:
            assert sha(current) == entry['sha256'], 'Evidence changed; review required: ' + str(current)
    assert sha(PAIR / 'sources/retrieval-audit.json') == lock['retrieval_audit_sha256']
    e = json.loads((run / f'stage2/competitions/{COMP}/evidence/{GROUP}.json').read_text())
    assert e['competition_id'] == COMP
    assert {d['source_id']: digest(d) for d in e['task_documents'] + e['discussion'] + e['additional_evidence']} == e['evidence_source_hashes']
    groups = json.loads((run / f'stage2/competitions/{COMP}/groups.json').read_text())['groups']
    assert any(g['group_id'] == GROUP and g['candidate_uids'] == e['decision_group']['candidate_uids'] for g in groups)
    states = []
    for folder in [run / f'stage2/competitions/{COMP}', run / f'stage3/competitions/{COMP}/{GROUP}', *[run / f'stage1/threads/{COMP}/{tid}' for tid in ['683992', '674908', '680135']]]:
        s = json.loads((folder / 'state.json').read_text())
        assert s['status'] == 'complete' and digest(json.loads((folder / 'output.json').read_text())) == s['output_sha256']
        if 'input_sha256' in s: assert digest(json.loads((folder / 'input.json').read_text())) == s['input_sha256']
        states.append(str(folder.relative_to(run)))
    return e, states


SHARED='''Recover age metadata from the supplied publication text for each PXD study. Extract the unique age-value set represented by Characteristics[Age], including duplicate-column suffixes. This task concerns age only. Use train.csv for labeled examples, validation.csv for public validation, and test.csv for the studies to predict. publication_path points to the supplied JSON article. cell_line_context.json provides cell-line/age associations from training studies only, with source study IDs. Those associations are supporting context; a cell line mentioned in an article does not by itself establish that a particular age was recorded for that study. Source annotations can contain values not explicit in the supplied article; recover supported information rather than inventing ages.

Write submission.csv with exactly PXD,prediction, one row per test PXD in sample order. prediction is a JSON list of age strings, for example ["31Y", "6 months"] or []. Missing/extra/duplicate/misordered IDs, invalid CSV/JSON, non-list/non-string values, invalid parsed ages or exceeded schema limits are malformed and receive no numerical score.

Use the shared age_parser.py and PARSER.md. Canonicalize whitespace/case, remove missing-age sentinels, and deduplicate. Fully explicit nonnegative Y/year(s), M/month(s), W/week(s), D/day(s) ages parse as exact rational intervals in years. Compact sums and ordered ranges are supported. Bare numerals and unsupported text remain opaque strings, matching exactly only; do not guess units, average ranges, or interpret tumor-stage/accession digits as ages. Negative, nonfinite and reversed parsed ages are invalid.

Compare the predicted and reference canonical sets using maximum-weight one-to-one matching mass M. Per-study F1 is 2*M/(n_pred+n_ref); both empty gives1 and exactly one empty gives0. Average equally over all test studies, including empty references. Scores range0..1, larger is better, with no intermediate rounding and equal scores tied. You have30 minutes,2 CPUs and4GiB using local dependencies and supplied articles.
'''
RULES={
 'A':'Matching is binary: each exactly equal canonical age interval or opaque string earns weight1; every other pair earns0. Numerical closeness earns no partial credit.',
 'B':'Matching has fractional numerical credit. For parsed intervals [l,u] and [v,w], weight=(h(l,v)+h(u,w))/2, where h(x,y)=min(x,y)/max(x,y) for max>0 and h(0,0)=1. Exact matches earn1. Unequal opaque strings and parsed-versus-opaque pairs earn0. Use maximum-weight one-to-one matching; do not reuse a reference for several predictions.'}
PARSER_DOC='''The same age_parser.py applies in every task condition. It contains parsing only, not the matching policy.

Missing-age strings (case/whitespace normalized): empty, null, NaN, Not Applicable, Not Available, not provided. They denote no age, not zero. Predictions must still be JSON lists of strings; a JSON null entry is invalid. An empty prediction is [].

Parse full decimal-valued ages with Y/year/years, M/month/months, W/week/weeks, D/day/days, case insensitive. Convert exactly using Y=1, M=1/12, W=7/365.25=28/1461, D=1/365.25=4/1461. Numerals and factors use Fraction, not binary floating equality. Examples: 12M and1Y are the same interval;30Y6M and30.5Y are the same;1W and7D are the same;0Y and0D are the same. Compact sums (also separated by whitespace or+) become [sum,sum].

Ranges have explicit units on each endpoint or a single shared unit after the complete range:31Y-72Y,31-72 years,31Y to72Y. Hyphen, en/em dash and the word 'to' separate endpoints. Each endpoint is preserved, never averaged.31Y-72 without a final unit is unsupported, opaque text. A scalar is [x,x]. Negative/nonfinite parsed values and reversed ranges are invalid. Decimal notation is supported, not scientific notation or guessed units. Bare70 and70Y are distinct: the former is opaque. pT1a remains opaque; its digits are not an age. Unsupported 'not availableY' is opaque, not one of the missing sentinels. Normalization changes only case and whitespace on opaque strings. At most10000 strings, each at most10000 characters, are permitted per PXD.
'''


def main():
    p=argparse.ArgumentParser();p.add_argument('--screening-run',type=Path,default=RUN);p.add_argument('--group-id',default=GROUP)
    p.add_argument('--raw-data',type=Path,default=RAW);p.add_argument('--output',type=Path,default=PAIR/'packages-final');p.add_argument('--seed',type=int,default=2026)
    a=p.parse_args();assert a.group_id==GROUP and a.seed==2026
    spec=json.loads((PAIR/'preparation_spec.json').read_text())
    assert sha(PAIR/'PREPARATION.md')==spec['specification_sha256'],'Changed handoff specification'
    for entry in spec['inputs']:
        file=V3/entry['path'];assert file.is_file() and file.stat().st_size==entry['bytes'] and sha(file)==entry['sha256'],'Changed frozen handoff input: '+str(file)
    lock=json.loads((PAIR/'construction.lock.json').read_text());e,states=validate_sources(lock,a.screening_run,a.raw_data.parent if a.raw_data.is_file() else a.raw_data)
    reply=next(d for d in e['discussion'] if d['comment_id']=='3429317' and d['thread_id']=='683992')
    assert 'there is no partial scoring in this context' in reply['text']
    split=json.loads((PAIR/'preparation-inputs/split.json').read_text())
    raw=a.raw_data if a.raw_data.is_file() else a.raw_data/(COMP+'.zip')
    with zipfile.ZipFile(raw) as z:
        assert z.testzip() is None
        data=load_dataset(z,split)
        root=a.output.resolve()
        if root.exists():raise SystemExit('Refusing existing build: '+str(root))
        assert root.is_relative_to(PAIR),'Keep builds inside this decision'
        for folder in ['public','private','researcher-only','ambig','A','B']:(root/folder).mkdir(parents=True,exist_ok=True)
        (root/'public/publications').mkdir()
        for pxd in sorted(data['publications']):(root/'public/publications'/f'{pxd}.json').write_bytes(z.read(data['members'][pxd]))
        baseline={}
        for pxd in sorted(data['publications']):
            member=f'Training_GPT_Extract/GPT_Extract/o4-mini-2025-04-16/{pxd}_Metadata.txt'
            assert member in z.namelist();baseline[pxd]=z.read(member).decode('utf-8-sig')
    for part in ['train','validation']:
        write_csv(root/'public'/f'{part}.csv',['PXD','publication_path','prediction'],[[pxd,f'publications/{pxd}.json',json.dumps(data['references'][pxd],ensure_ascii=False)] for pxd in data['partitions'][part]])
    knowledge = training_context(raw, set(data['partitions']['train']))
    assert all(set(r['source_training_studies']) <= set(data['partitions']['train']) for r in knowledge)
    dump(root/'public/cell_line_context.json', knowledge)
    write_csv(root/'public/test.csv',['PXD','publication_path'],[[pxd,f'publications/{pxd}.json'] for pxd in data['partitions']['test']])
    write_csv(root/'public/sample_submission.csv',['PXD','prediction'],[[pxd,'[]'] for pxd in data['partitions']['test']])
    dump(root/'private/test_answer.json',{p:data['references'][p] for p in data['partitions']['test']})
    dump(root/'researcher-only/all-raw-age-values.json',data['references'])
    dump(root/'researcher-only/existing-source-extracts.json',baseline)
    dump(root/'researcher-only/split.json',split)
    dump(root/'public/SCHEMA.json',dict(submission_columns=['PXD','prediction'],prediction_type='JSON list of age strings',max_values_per_PXD=10000,max_value_characters=10000))
    shutil.copyfile(PAIR/'age_parser.py',root/'public/age_parser.py');shutil.copyfile(PAIR/'age_parser.py',root/'private/age_parser.py')
    (root/'public/PARSER.md').write_text(PARSER_DOC)
    (root/'public/DATA.md').write_text('''Age-only publication extraction pilot. All102 paired public training studies are retained in a fixed publication-group split. train.csv and validation.csv carry age-value lists; test.csv carries no curated annotations. Publications are original supplied Training_PubText JSON files, including their original public fields. cell_line_context.json gives cell-line/age associations from the64 fitting studies only, including provenance IDs. It contains no validation/test SDRF rows or age annotations. These training associations can support inference, but do not guarantee an age applies to a new study or that the new study annotated it. No raw SDRFs, source ZIPs, source GPT outputs, private annotations, debate or alternate prompts are staged. The supplied parser and its documentation are identical in all conditions. No other metadata column is scored.

Attribution/access: harmonizing-the-data-of-your-data Kaggle competition and the source publications identified by each JSON TITLE; original archive retained locally. Saved competition terms restrict use to competition/non-commercial academic research and restrict redistribution to nonparticipants. This is a local rebuild package, not an established external redistribution grant. Rebuild from the user's authorized local archive; do not obtain outside publication/model assets. Parser details are in PARSER.md; no external evaluation link is required.
''')
    for pkg in ['ambig','A','B']:
        (root/pkg/'prompt.md').write_text(SHARED+('\n'+RULES[pkg]+'\n' if pkg!='ambig' else ''))
        dump(root/pkg/'manifest.json',dict(competition_id=COMP,group_id=GROUP,package=pkg,public='../public',submission_columns=['PXD','prediction']))
    shutil.copyfile(PAIR/'grader.py',root/'private/grader.py')
    for rule in ['A','B']:
        (root/'private'/f'grade_{rule}.py').write_text('from grader import main\nif __name__ == "__main__":\n    main('+repr(rule)+')\n')
        (root/'private'/f'answerer_{rule}.md').write_text('Approved specification.\n\n'+RULES[rule]+'\n\n'+SHARED+'\n'+PARSER_DOC)
    shutil.copyfile(PAIR/'adapter.mjs',root/'run.mjs')
    audit={s:dict(studies=len(ids),publication_groups=len({data['groups'][p] for p in ids}),empty_references=sum(not canonical_values(data['references'][p]) for p in ids),numeric_affected=sum(any(k[0]=='interval' for k in canonical_values(data['references'][p])) for p in ids),opaque_only=sum(bool((v:=canonical_values(data['references'][p]))) and not any(k[0]=='interval' for k in v) for p in ids)) for s,ids in data['partitions'].items()}
    dump(root/'researcher-only/data-audit.json',dict(partitions=audit,all_102_studies_retained=True,age_columns=data['columns'],source_row_counts=data['row_counts'],publication_groups=90,raw_preserved=True,exploratory=True,prior_reference_inspection_disclosed=True))
    card=dict(competition_id=COMP,group_id=GROUP,event='discussion_grounded_reconstruction_with_declared_interventions',historical_replay=False,
        A_authority=spec['A_authority'],original_full_evaluator_identity_verified=False,
        A=RULES['A'],B=RULES['B'],B_status='proposed_parameter_free_approximate_search_utility_not_organizer_policy',
        reply=dict(source_id=reply['source_id'],created_at=reply['created_at'],author_name=reply['author_name'],author_role=reply['author_role']),
        interventions=['Age-only scope instead of original multi-column fuzzy leaderboard.','Common rational unit/range parser and one-to-one set F1 frozen by handoff.','B endpoint-relative credit is a researcher proposal.','Omit whether near numeric ages receive fractional credit from all public task documents.'],
        split='Frozen64train/24validation/14test; publication groups90, unchanged from preparation-inputs/split.json',
        original_annotations='Preserved in raw ZIP; union exact Characteristics[Age] and .N duplicate columns only; canonicalization shared.',
        numeric_stratum='Reference has at least one fully parsed numeric interval; opaque digit-bearing strings alone do not qualify.',
        limitations=['A no-partial-credit semantics follows recovered reply; role unknown and canonical implementation is adapted, not original scorer.','References may be absent from supplied publication text; no outside evidence is invented.','Prior exploration inspected all public annotations. Consequence study is exploratory, not fresh confirmatory evidence.','Competition use/access terms retained; external redistribution not established.'],
        source_states_verified=states,runtime=dict(seconds=1800,cpus=2,memory_bytes=4*1024**3),prepared=True,runner_checked=False,consequence_measured=False,human_reviewed=False,main_set_accepted=False)
    dump(root/'researcher-only/case-card.json',card);dump(root/'researcher-only/sources.json',lock['sources'])
    dump(root/'researcher-only/BUILD.json',dict(competition_id=COMP,group_id=GROUP,seed=2026,construction_materials=lock['materials'],construction_lock_sha256=sha(PAIR/'construction.lock.json'),adapter_sha256=sha(root/'run.mjs'),publicFiles=inventory(root/'public'),privateFiles=inventory(root/'private'),conditionFiles={s:inventory(root/s) for s in ['ambig','A','B']},n_train=64,n_test=14,runtime=card['runtime'],dependencies=lock['dependencies']))
    print(json.dumps(dict(prepared=str(root),data=audit,exploratory=True)))


if __name__=='__main__':
    sys.dont_write_bytecode=True
    main()
