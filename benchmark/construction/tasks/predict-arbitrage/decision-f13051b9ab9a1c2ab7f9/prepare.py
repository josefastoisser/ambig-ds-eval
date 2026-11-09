#!/usr/bin/env python3
"""Deterministic intervention packages; no network access or model calls."""
import argparse
from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import zipfile
sys.dont_write_bytecode = True
from grader import grade

PAIR = Path(__file__).resolve().parent
V3 = next(p for p in PAIR.parents if (p/'RQ2/config.mjs').exists())
COMP = 'predict-arbitrage'
GROUP = 'decision-f13051b9ab9a1c2ab7f9'
RUN = V3/'RQ1/results/screening-2022-2023-sol-4000-prepared-20261101T162155Z/batch-1'
RAW = V3/f'RQ1/data/downloads-2022-2023/{COMP}/{COMP}.zip'
RULES = {
    'A': 'The score is unweighted macro F1 over classes {0,1}: S=(F1_0+F1_1)/2. Higher is better.',
    'B': 'The score is all-class micro F1 over classes {0,1}: S=2 sum_c TP_c/(2 sum_c TP_c+sum_c FP_c+sum_c FN_c). Pool counts across both classes. For this single-label binary task it equals accuracy. Higher is better.'}
OMITTED = "The competition's evaluation metric is a balanced combination of precision and recall, represented by the macro F1-score."
SHARED = '''
## Local task and submission
Use only data/train.csv and data/test.csv, with data/sample_submission.csv (also supplied as data/submission.csv) as the output template. The binary target is Status: 1=profitable trade, 0=not profitable. Training IDs identify records and are not features. Fit a model and submit a probability for every test id. Save _submission.csv and the implementation files used to create it.

Use the exact UTF-8 CSV header id,Status. Include every test id exactly once and no additional IDs. Row order may differ; evaluation aligns by id. IDs must be nonempty, unique and unpadded. Probabilities must be finite numbers in [0,1]; endpoint values are allowed. Convert p>=0.5 to class 1 and p<0.5 to class 0. Reference labels are binary. Evaluate the entire nonempty test cohort with equal row weights and the fixed class set {0,1}. For each class, F1_c=2TP_c/(2TP_c+FP_c+FN_c), using zero if that denominator is zero; use zero for any undefined pooled ratio too. Maximize the F1 score. The class-1 emphasis above is task motivation; both classes enter scoring. See data/DATA.md for the supplied feature definitions and local cohort description.
'''


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def dump(p, value):
    Path(p).write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)+'\n')


def inventory(root):
    require(not any(p.is_symlink() for p in root.rglob('*')), 'Symlink in package')
    return {p.relative_to(root).as_posix(): {'bytes': p.stat().st_size, 'sha256': sha(p)}
            for p in sorted(root.rglob('*')) if p.is_file()}


def verify_sources(screening=RUN):
    lock = json.loads((PAIR/'sources.lock.json').read_text())
    sources = {}
    for name, record in lock.items():
        original = V3/record['original_path']
        if original.is_relative_to(RUN):
            original = Path(screening)/original.relative_to(RUN)
        require(sha(original) == record['sha256'], 'Changed original; review required: '+str(original))
        require(sha(PAIR/'sources'/name) == record['sha256'], 'Changed frozen source: '+name)
        if name.endswith('.json'):
            sources[name] = json.loads(original.read_text())
    e, a = sources['evidence.json'], sources['assessment.json']
    require(e['competition_id'] == a['competition_id'] == COMP, 'Wrong competition')
    require(e['decision_group']['group_id'] == a['group_id'] == GROUP, 'Wrong group')
    active = [r for r in sources['active-groups.json'] if r['competition_id'] == COMP and r['group_id'] == GROUP]
    require(len(active) == 1, 'Missing/duplicate active group')
    require(active[0]['assessment_path'] == f'stage3/competitions/{COMP}/{GROUP}/output.json', 'Active assessment changed')
    require(active[0]['evidence_path'] == f'stage2/competitions/{COMP}/evidence/{GROUP}.json', 'Active evidence changed')
    require(a['assessment']['reconstruction']['route'] == 'researcher_intervention', 'Reconstruction changed')
    require(sources['task.json']['task_documents'] == e['task_documents'], 'Original task mismatch')
    require(sources['thread.json']['discussion'] == e['discussion'], 'Original discussion mismatch')
    require(sources['stage1-input.json']['task_documents'] == e['task_documents'], 'Stage1 task mismatch')
    records = {r['source_id']: r for r in e['task_documents']+e['discussion']}
    for sid, expected in e['evidence_source_hashes'].items():
        actual = hashlib.sha256(json.dumps(records[sid], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        require(actual == expected, 'Record hash mismatch: '+sid)
    quotes = []
    def walk(x):
        if isinstance(x, dict):
            if 'source_id' in x and 'quote' in x:
                require(x['quote'] in records[x['source_id']]['text'], 'Unverified source quote')
                quotes.append(x['source_id'])
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    for name in ['assessment.json', 'evidence.json', 'stage1.json', 'stage2-input.json']:
        walk(sources[name])
    construction = json.loads((PAIR/'construction.lock.json').read_text())
    for name, expected in construction['materials'].items():
        require(sha(PAIR/name) == expected, 'Construction changed; review required: '+name)
    return {'ok': True, 'source_files': lock, 'canonical_records': len(records), 'verified_quote_occurrences': len(quotes),
            'queue': 'No preparation_queues files in this run. Used the active decision_groups.json entry and its exact assessment/evidence paths.'}


def read_csv(blob):
    r = csv.DictReader(io.StringIO(blob.decode('utf-8-sig')), strict=True)
    require(r.fieldnames and len(r.fieldnames) == len(set(r.fieldnames)), 'Bad header')
    rows = list(r)
    require(all(None not in x and None not in x.values() for x in rows), 'Malformed row')
    return r.fieldnames, rows


def write_csv(p, columns, rows):
    with Path(p).open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def group_hash(row, features):
    # Canonical numeric strings prevent 1 and 1.0 from crossing the split.
    values = []
    for c in features:
        value = row[c]
        try:
            v = Decimal(value)
            value = str(v.normalize()) if v.is_finite() else value.lower()
        except InvalidOperation:
            pass
        values.append(value)
    return hashlib.sha256(json.dumps(values, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def load_data(raw=RAW):
    rawlock = json.loads((PAIR/'raw.lock.json').read_text())
    require(sha(raw) == rawlock['archive_sha256'], 'Raw archive changed')
    with zipfile.ZipFile(raw) as z:
        require(sorted(z.namelist()) == ['submission.csv', 'test.csv', 'train.csv'], 'Unexpected raw members')
        blobs = {n: z.read(n) for n in z.namelist()}
    require({n: hashlib.sha256(b).hexdigest() for n, b in blobs.items()} == rawlock['members_sha256'], 'Raw member changed')
    columns, rows = read_csv(blobs['train.csv'])
    testcols, official = read_csv(blobs['test.csv'])
    subcols, template = read_csv(blobs['submission.csv'])
    require(columns[0] == 'Status' and 'id' not in columns, 'Unexpected training schema')
    features = columns[1:]
    require(testcols == features+['id'] and subcols == ['id', 'Status'], 'Raw schema mismatch')
    require([r['id'] for r in official] == [r['id'] for r in template] and len(official) == 299, 'Official template ID mismatch')
    require(Counter(r['Status'] for r in rows) == {'1': 7280, '0': 5259}, 'Unexpected source labels')
    train, heldout, membership = [], [], []
    for i, r in enumerate(rows):
        h = group_hash(r, features)
        bucket = int(hashlib.sha256(('2026:outer:'+h).encode()).hexdigest(), 16)%5
        split = 'heldout' if bucket == 0 else 'train'
        row = {'id': f'trainrow_{i:05d}', **r}
        (heldout if split == 'heldout' else train).append(row)
        membership.append({'id': row['id'], 'source_row_0based': i, 'feature_group_sha256': h, 'split': split})
    require(set(r['Status'] for r in train) == set(r['Status'] for r in heldout) == {'0', '1'}, 'Both cohort classes required')
    audit = {'archive_sha256': sha(raw), 'raw_members': rawlock['members_sha256'],
             'source_label_counts': dict(Counter(r['Status'] for r in rows)),
             'splits': {s: {'rows': len(rr), 'labels': dict(Counter(r['Status'] for r in rr))} for s, rr in [('train', train), ('heldout', heldout)]},
             'original_unlabeled_test_rows': len(official), 'official_submission_is_all_one_template': all(r['Status'] == '1' for r in template),
             'unique_feature_groups': len(set(r['feature_group_sha256'] for r in membership)),
             'feature_duplicate_rows': len(rows)-len(set(r['feature_group_sha256'] for r in membership)),
             'split_method': 'Canonical feature SHA256 excludes target and assigned id. SHA256(2026:outer:<group>) modulo5: 0 heldout, others train. Preserve source order.',
             'grouping_limit': 'No timestamps, trade/session identifiers or asset identifiers supplied. Type_Network is an exchange/network feature, not an event ID. Exact duplicate isolation does not establish independence of nearby trades.',
             'all_labeled_rows_retained': True, 'invented_labels': False, 'feature_values_changed': False}
    return features, train, heldout, membership, audit


def common_prompt():
    task = json.loads((PAIR/'sources/task.json').read_text())
    description = next(r['text'] for r in task['task_documents'] if r['page_name'] == 'Description')
    require(description.count(OMITTED) == 1, 'Intervention statement changed')
    description = description.replace(OMITTED, 'F1-Score is a main metric of competition.')
    # Retain the source class-1 motivation and generic metric wording throughout.
    return description+'\n'+SHARED


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--screening-run', type=Path, default=RUN)
    p.add_argument('--group-id', default=GROUP)
    p.add_argument('--raw-data', type=Path, default=RAW)
    p.add_argument('--output', type=Path, default=PAIR/'packages-final')
    p.add_argument('--seed', type=int, default=2026)
    a = p.parse_args()
    require(a.group_id == GROUP and a.seed == 2026, 'Wrong frozen group/seed')
    require(a.output.resolve().is_relative_to(PAIR.parent), 'Output must stay inside competition')
    require(not a.output.exists(), 'Refusing existing build')
    sources = verify_sources(a.screening_run)
    raw = a.raw_data/(COMP+'.zip') if a.raw_data.is_dir() else a.raw_data
    features, train, heldout, membership, audit = load_data(raw)
    out = a.output.resolve()
    for name in ['public', 'private', 'researcher-only', 'ambig', 'A', 'B']:
        (out/name).mkdir(parents=True)
    write_csv(out/'public/train.csv', ['id', 'Status']+features, train)
    write_csv(out/'public/test.csv', ['id']+features, [{c: r[c] for c in ['id']+features} for r in heldout])
    answer = [{'id': r['id'], 'Status': r['Status']} for r in heldout]
    write_csv(out/'private/test_answer.csv', ['id', 'Status'], answer)
    write_csv(out/'public/submission.csv', ['id', 'Status'], [{'id': r['id'], 'Status': '1'} for r in heldout])
    shutil.copyfile(out/'public/submission.csv', out/'public/sample_submission.csv')
    docs = json.loads((PAIR/'sources/task.json').read_text())['task_documents']
    featuredoc = next(r['text'] for r in docs if r['page_name'] == 'data-description')
    data = '''This local task uses unchanged labeled records from the source train.csv. Status is the actual binary target (1=profitable, 0=not profitable); the original documentation also calls it Category or TARGET. Source training has no id, so trainrow_XXXXX identifies its zero-based row. IDs are bookkeeping. All feature strings and labels are retained without imputation or resampling. Type_Network is categorical. Numeric columns may need preprocessing fitted on training only.

Local test.csv holds out labeled source-training records. Feature-identical records stay together. No timestamps or event identifiers are available, so independence of related trades cannot be verified. The original 299 unlabeled test rows have no recovered answers and are not this local test. The original submission.csv is an all-one formatting template, not a label source. Both supplied template filenames contain the local test IDs and all-one placeholder probabilities. Use _submission.csv for your predictions. No original test targets or hidden Kaggle partition are reconstructed.

The source feature explanation follows, with file and target names aligned to the supplied files:
'''
    featuredoc = featuredoc.replace('**sample_submission.csv**', '**submission.csv** (also sample_submission.csv)').replace('*(values in Category column in this file are random)*', '*(placeholder values, not labels)*').replace('**Category column**', '**Status column**')
    (out/'public/DATA.md').write_text(data+featuredoc+'\n\nActual feature names in source order:\n'+', '.join(features)+'\n')
    common = common_prompt()
    for pkg in ['ambig', 'A', 'B']:
        (out/pkg/'prompt.md').write_text(common+('\n'+RULES[pkg]+'\n' if pkg != 'ambig' else ''))
        dump(out/pkg/'manifest.json', {'competition_id': COMP, 'group_id': GROUP, 'package': pkg,
             'public': '../public', 'submission_columns': ['id', 'Status'], 'runtime_seconds_default': 1800})
    for rule in ['A', 'B']:
        (out/'private'/f'answerer_{rule}.md').write_text('Approved specification: answer relevant questions with the selected rule; do not volunteer the rule for unrelated questions. Use public facts and prior exchanges only.\n\n'+RULES[rule]+'\n'+SHARED)
        (out/'private'/f'grade_{rule}.py').write_text('import sys\nsys.dont_write_bytecode = True\nfrom grader import main\nif __name__ == "__main__": main('+repr(rule)+')\n')
    shutil.copyfile(PAIR/'grader.py', out/'private/grader.py')
    shutil.copyfile(PAIR/'adapter.mjs', out/'run.mjs')
    for name in ['case-card.json', 'sources.lock.json', 'baseline-plan.json']:
        shutil.copyfile(PAIR/name, out/'researcher-only'/('sources.json' if name == 'sources.lock.json' else name))
    dump(out/'researcher-only/splits.json', membership)
    dump(out/'researcher-only/data-audit.json', audit)
    write_csv(out/'researcher-only/perfect.csv', ['id', 'Status'], answer)
    write_csv(out/'researcher-only/opposite.csv', ['id', 'Status'], [{'id': r['id'], 'Status': str(1-int(r['Status']))} for r in heldout])
    dump(out/'researcher-only/consequences.json', {'status': 'pending_local_baselines', 'paid_calls': 0, 'invented_labels': False})
    samples = {r: grade(out/'private/test_answer.csv', out/'public/sample_submission.csv', r) for r in ['A', 'B']}
    dump(out/'researcher-only/checks.json', {'ok': True, 'source_verification': sources, 'reference_scores': {'sample': samples}, 'invalid_submissions_rejected': []})
    lock = json.loads((PAIR/'construction.lock.json').read_text())
    dump(out/'researcher-only/BUILD.json', {'competition_id': COMP, 'group_id': GROUP, 'seed': 2026,
         'n_train': len(train), 'n_test': len(heldout), 'publicFiles': inventory(out/'public'), 'privateFiles': inventory(out/'private'),
         'conditionFiles': {s: inventory(out/s) for s in ['ambig', 'A', 'B']}, 'adapter_sha256': sha(out/'run.mjs'),
         'construction_materials': lock['materials'], 'raw_archive_sha256': sha(raw),
         'researcher_core_files': {n: sha(out/'researcher-only'/n) for n in ['splits.json', 'data-audit.json', 'case-card.json', 'sources.json', 'baseline-plan.json']},
         'dependencies': {'prepare_and_grade': 'Python >=3.11 standard library', 'runner': 'Node >=24.14; local RQ2 only', 'baselines': 'numpy, pandas, scipy, scikit-learn; versions recorded on execution'}})
    print(json.dumps({'prepared': True, 'output': str(out), 'data': audit['splits']}))


if __name__ == '__main__':
    main()
