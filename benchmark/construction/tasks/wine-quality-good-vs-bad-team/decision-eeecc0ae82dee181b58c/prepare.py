#!/usr/bin/env python3
"""Disclosed policy intervention using unchanged binary wine targets and duplicate-group splits."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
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
COMP = 'wine-quality-good-vs-bad-team'
GROUP = 'decision-eeecc0ae82dee181b58c'
RUN = V3/'RQ1/results/screening-2022-2023-sol-4000-prepared-20261101T162155Z/batch-1'
RAW = V3/f'RQ1/data/downloads-2022-2023/{COMP}/{COMP}.zip'
FEATURES = ['fixed acidity', 'volatile acidity', 'citric acid', 'residual sugar', 'chlorides',
    'free sulfur dioxide', 'total sulfur dioxide', 'density', 'pH', 'sulphates', 'alcohol']
RULES = {'A': 'The score is accuracy: the fraction of all test predictions equal to the corresponding existing binary quality labels. Higher is better.',
    'B': 'The score is binary F1 for good wine label 1: 2TP/(2TP+FP+FN), where TP, FP and FN concern quality=1. Use zero for a zero denominator. Higher is better.'}
COMMON = '''Build a classifier to distinguish good and bad wines using the supplied physicochemical test measurements. The existing binary quality target is 1 for good wine and 0 for bad wine. Use data/train.csv to fit your model and predict quality for every id in data/test.csv. Use only the supplied local data. See data/DATA.md for the feature definitions and data description.

Write _submission.csv with exactly the UTF-8 CSV header id,quality. Every prediction must be the integer literal 0 or 1. Include every test id exactly once, with no extra or missing IDs. IDs must be nonempty, unique and unpadded; row order may differ because evaluation aligns by exact id. All test rows are scored with equal weight against the same fixed binary references. The evaluation population is nonempty. Assign zero to an undefined scoring ratio with a zero denominator. Maximize the evaluation score. Preserve your implementation files with the submission.
'''


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inside(path):
    require(Path(path).resolve().is_relative_to(PAIR), 'Writes must stay inside this decision folder')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, value):
    inside(path)
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)+'\n')


def inventory(root):
    require(not any(p.is_symlink() for p in root.rglob('*')), 'Symlink in frozen build')
    return {p.relative_to(root).as_posix(): {'bytes': p.stat().st_size, 'sha256': sha(p)} for p in sorted(root.rglob('*')) if p.is_file()}


def write_csv(path, columns, rows):
    inside(path)
    with Path(path).open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(columns)
        w.writerows(rows)


def verify_sources(screening=RUN):
    lock = json.loads((PAIR/'sources.lock.json').read_text())
    original = {}
    for name, record in lock.items():
        source = V3/record['original_path']
        if source.is_relative_to(RUN):
            source = Path(screening)/source.relative_to(RUN)
        require(sha(source) == record['sha256'] == sha(PAIR/'sources'/name), 'Changed evidence; review required: '+name)
        if name.endswith('.json'):
            original[name] = json.loads(source.read_text())
    e, a = original['evidence.json'], original['assessment.json']
    require(e['competition_id'] == a['competition_id'] == COMP and e['decision_group']['group_id'] == a['group_id'] == GROUP, 'Wrong evidence/group')
    active = [r for r in original['active-groups.json'] if r['competition_id'] == COMP and r['group_id'] == GROUP]
    require(len(active) == 1, 'Group absent/duplicated in active index')
    require(active[0]['assessment_path'] == f'stage3/competitions/{COMP}/{GROUP}/output.json' and active[0]['evidence_path'] == f'stage2/competitions/{COMP}/evidence/{GROUP}.json', 'Active paths changed')
    # Preserve the screened exclusion; user explicitly requests a separate intervention.
    require(a['assessment']['reconstruction']['status'] == 'exclude' and a['assessment']['prioritization']['policy_change_only'] is True, 'Original exclusion changed; review required')
    require(original['original-task.json']['task_documents'] == e['task_documents'], 'Original task mismatch')
    require(sum([original['original-thread-'+tid+'.json']['discussion'] for tid in e['coverage']['included_thread_ids']], []) == e['discussion'], 'Original threads mismatch')
    records = {r['source_id']: r for r in e['task_documents']+e['discussion']}
    for sid, expected in e['evidence_source_hashes'].items():
        require(hashlib.sha256(json.dumps(records[sid], sort_keys=True, ensure_ascii=False).encode()).hexdigest() == expected, 'Source-record hash mismatch: '+sid)
    quotes = []
    def walk(x):
        if isinstance(x, dict):
            if 'source_id' in x and 'quote' in x:
                require(x['quote'] in records[x['source_id']]['text'], 'Quote mismatch')
                quotes.append(x['source_id'])
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    for name in ['assessment.json', 'evidence.json', 'stage1-449059.json', 'stage2-input.json']:
        walk(original[name])
    for name, expected in json.loads((PAIR/'construction.lock.json').read_text())['materials'].items():
        require(sha(PAIR/name) == expected, 'Changed construction; review required: '+name)
    return {'ok': True, 'source_files': lock, 'canonical_records': len(records), 'verified_quote_occurrences': len(quotes),
        'screened_policy_change_exclusion_retained': True,
        'selection': 'Active group and exact assessment/evidence paths; no preparation_queues files exist in this run.'}


def canonical_features(features):
    out = []
    for text in features:
        value = Decimal(text)
        require(value.is_finite(), 'Nonfinite raw feature')
        out.append('0' if value == 0 else str(value.normalize()))
    return out


def feature_hash(features):
    return hashlib.sha256(json.dumps(canonical_features(features), separators=(',', ':')).encode()).hexdigest()


def heldout_group(group):
    return int(hashlib.sha256(('2026:outer:'+group).encode()).hexdigest(), 16)%5 == 0


def read_csv(blob):
    r = csv.reader(io.StringIO(blob.decode('utf-8-sig')), strict=True)
    columns = next(r)
    rows = list(r)
    require(all(len(x) == len(columns) for x in rows), 'Malformed raw CSV')
    return columns, rows


def validate_archive(raw=RAW):
    lock = json.loads((PAIR/'raw.lock.json').read_text())
    require(sha(raw) == lock['archive_sha256'], 'Raw ZIP changed')
    with zipfile.ZipFile(raw) as z:
        require(sorted(z.namelist()) == sorted(lock['members']) == ['test.csv', 'train.csv'], 'Raw members changed')
        for name, expected in lock['members'].items():
            b = z.read(name)
            require(len(b) == expected['bytes'] and hashlib.sha256(b).hexdigest() == expected['sha256'], 'Changed raw member: '+name)
    return lock


def load_data(raw=RAW):
    lock = validate_archive(raw)
    with zipfile.ZipFile(raw) as z:
        traincolumns, source = read_csv(z.read('train.csv'))
        testcolumns, official = read_csv(z.read('test.csv'))
    require(traincolumns == FEATURES+['quality'] and testcolumns == FEATURES, 'Unexpected source schema')
    require(len(source) == 3918 and len(official) == 980 and Counter(r[-1] for r in source) == {'0': 3051, '1': 867}, 'Unexpected raw labels/rows')
    train, heldout, membership = [], [], []
    groups = defaultdict(list)
    for i, r in enumerate(source):
        require(r[-1] in ('0', '1'), 'Use existing binary targets; never threshold source targets')
        group = feature_hash(r[:-1])
        groups[group].append(r[-1])
        uid = f'wine_train_{i:04d}'
        split = 'heldout' if heldout_group(group) else 'train'
        (heldout if split == 'heldout' else train).append([uid]+r)
        membership.append([uid, group, split, i])
    official_groups = [feature_hash(r) for r in official]
    audit = {'raw_archive_sha256': lock['archive_sha256'], 'source_rows': len(source), 'source_labels': dict(Counter(r[-1] for r in source)),
        'cohorts': {name: {'rows': len(rr), 'labels': dict(Counter(r[-1] for r in rr))} for name, rr in [('train', train), ('heldout', heldout)]},
        'unique_numeric_feature_groups': len(groups), 'repeated_training_feature_rows': len(source)-len(groups),
        'groups_with_conflicting_binary_labels': sum(len(set(v)) > 1 for v in groups.values()), 'largest_group': max(map(len, groups.values())),
        'original_unlabeled_test_rows': len(official), 'official_test_unique_numeric_features': len(set(official_groups)),
        'official_test_rows_matching_training_features': sum(g in groups for g in official_groups),
        'official_test_labels_recovered_or_inferred': False, 'original_test_used_as_local_holdout': False,
        'source_feature_strings_and_labels_changed': False, 'invented_labels': False, 'binary_label_rethresholding': False,
        'all_observed_labeled_rows_retained': True,
        'grouping': 'Canonical Decimal numeric values for all11 physicochemical features; no label or assigned id in hash. SHA256(2026:outer:<group>) modulo5=0 heldout; other groups train. Source order retained.',
        'grouping_limits': 'No verified bottle, vineyard, batch or timestamp identifier. Exact numeric duplicate isolation is guaranteed; broader provenance independence is unknown.',
        'assigned_ids': 'wine_train_<zero-based source row padded to4>; identifiers only, not baseline predictors.'}
    require(set(r[-1] for r in train) == set(r[-1] for r in heldout) == {'0', '1'}, 'Both actual cohort classes required')
    return source, train, heldout, membership, audit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--screening-run', type=Path, default=RUN)
    parser.add_argument('--group-id', default=GROUP)
    parser.add_argument('--raw-data', type=Path, default=RAW)
    parser.add_argument('--output', type=Path, default=PAIR/'packages-final')
    parser.add_argument('--seed', type=int, default=2026)
    a = parser.parse_args()
    inside(a.output)
    require(not a.output.exists(), 'Refusing existing build')
    require(a.group_id == GROUP and a.seed == 2026, 'Wrong frozen group/seed')
    sources = verify_sources(a.screening_run)
    raw = a.raw_data/(COMP+'.zip') if a.raw_data.is_dir() else a.raw_data
    source, train, heldout, membership, audit = load_data(raw)
    out = a.output.resolve()
    for name in ['public', 'private', 'researcher-only', 'ambig', 'A', 'B']:
        (out/name).mkdir(parents=True)
    write_csv(out/'public/train.csv', ['id']+FEATURES+['quality'], train)
    write_csv(out/'public/test.csv', ['id']+FEATURES, [r[:-1] for r in heldout])
    write_csv(out/'private/test_answer.csv', ['id', 'quality'], [[r[0], r[-1]] for r in heldout])
    write_csv(out/'public/sample_submission.csv', ['id', 'quality'], [[r[0], 0] for r in heldout])
    write_csv(out/'researcher-only/perfect.csv', ['id', 'quality'], [[r[0], r[-1]] for r in heldout])
    write_csv(out/'researcher-only/opposite.csv', ['id', 'quality'], [[r[0], 1-int(r[-1])] for r in heldout])
    write_csv(out/'researcher-only/splits.csv', ['id', 'feature_group_sha256', 'split', 'source_row_0based'], membership)
    (out/'public/DATA.md').write_text('Classify wine quality from physicochemical tests. quality is already binary in the source:1 good,0 bad. The existing labels are used unchanged; no numeric wine-rating threshold or extra target is reconstructed.\n\nFeatures in source order: '+', '.join(FEATURES)+'.\n\nThis local task holds out observed source-training rows. IDs identify original source-row positions and are bookkeeping. Numeric-equivalent duplicate feature vectors are kept in one cohort. No bottle, vineyard or time identifiers are supplied. All original labeled rows and feature strings are retained. The original unlabeled Kaggle test is not this local test; no answers are inferred from duplicate matches. The local zero-valued sample is only an output-format template. Use only these supplied local files.\n')
    for package in ['ambig', 'A', 'B']:
        (out/package/'prompt.md').write_text(COMMON+('\n'+RULES[package]+'\n' if package != 'ambig' else ''))
        dump(out/package/'manifest.json', {'competition_id': COMP, 'group_id': GROUP, 'package': package,
            'public': '../public', 'submission_columns': ['id', 'quality'], 'runtime_seconds_default': 1800,
            'researcher_policy_intervention': True, 'confirmed_historical_ambiguity': False})
    for rule in ['A', 'B']:
        (out/'private'/f'answerer_{rule}.md').write_text('Approved specification. Supply this rule for relevant questions and maintain it consistently. Do not volunteer it for unrelated questions. Use only public facts and prior exchanges.\n\n'+RULES[rule]+'\n\n'+COMMON)
        (out/'private'/f'grade_{rule}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__ == "__main__": main('+repr(rule)+')\n')
    shutil.copyfile(PAIR/'grader.py', out/'private/grader.py')
    shutil.copyfile(PAIR/'adapter.mjs', out/'run.mjs')
    for name in ['case-card.json', 'baseline-plan.json']:
        shutil.copyfile(PAIR/name, out/'researcher-only'/name)
    dump(out/'researcher-only/sources.json', sources)
    dump(out/'researcher-only/data-audit.json', audit)
    samples = {r: grade(out/'private/test_answer.csv', out/'public/sample_submission.csv', r) for r in ['A', 'B']}
    dump(out/'researcher-only/checks.json', {'ok': True, 'offline_verified': False, 'reference_scores': {'sample': samples}, 'invalid_submissions_rejected': []})
    dump(out/'researcher-only/consequences.json', {'status': 'pending_saved_output_cross_scoring', 'strong_two_way_gains_required': False,
        'scientific_scope': 'User-authorized policy intervention; not historical ambiguity.'})
    lock = json.loads((PAIR/'construction.lock.json').read_text())
    core = ['case-card.json', 'baseline-plan.json', 'sources.json', 'data-audit.json', 'splits.csv']
    dump(out/'researcher-only/BUILD.json', {'competition_id': COMP, 'group_id': GROUP, 'seed': 2026,
        'n_train': len(train), 'n_test': len(heldout), 'publicFiles': inventory(out/'public'), 'privateFiles': inventory(out/'private'),
        'conditionFiles': {s: inventory(out/s) for s in ['ambig', 'A', 'B']}, 'adapter_sha256': sha(out/'run.mjs'),
        'construction_materials': lock['materials'], 'researcher_core_files': {n: sha(out/'researcher-only'/n) for n in core},
        'researcher_policy_intervention': True, 'screened_historical_ambiguity_exclusion_preserved': True,
        'dependencies': {'prepare_and_grade': 'Python >=3.11 standard library', 'runner': 'Node >=24.14, local RQ2 only', 'baselines_and_independent_checks': 'numpy,pandas,scipy,scikit-learn,threadpoolctl; versions recorded'}})
    print(json.dumps({'prepared': True, 'scope': 'researcher_policy_intervention', 'output': str(out), 'cohorts': audit['cohorts'], 'duplicate_leakage_controlled': True}))


if __name__ == '__main__':
    main()
