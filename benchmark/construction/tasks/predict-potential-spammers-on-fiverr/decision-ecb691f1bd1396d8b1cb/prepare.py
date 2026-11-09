#!/usr/bin/env python3
"""Deterministic matched generic-F1 reconstruction from frozen evidence and untouched ZIP."""
import argparse
from collections import Counter
import csv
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
COMP = 'predict-potential-spammers-on-fiverr'
GROUP = 'decision-ecb691f1bd1396d8b1cb'
RUN = V3/'RQ1/results/screening-2022-2023-sol-next-2577-20261102T102718Z'
RAW = V3/f'RQ1/data/downloads-2022-2023/{COMP}/{COMP}.zip'
FEATURES = ['X'+str(i) for i in range(1, 52)]
RULES = {
    'A': 'F1 means unweighted macro F1 over the fixed classes {0,1}: score=(F1_0+F1_1)/2. Compute each class F1 from its own TP, FP and FN. Higher is better.',
    'B': 'F1 means binary F1 for spam label 1 only: score=F1_1=2TP_1/(2TP_1+FP_1+FN_1). Higher is better.'}
COMMON = '''Predict which new Fiverr users become spammers from the anonymized actions taken before and after registering. The binary training target is label: 1 means spammer and 0 means not a spammer. user_id is the unique user identifier. X1 through X51 describe different user actions; their original names are anonymized for privacy. They can describe properties such as whether a username contains an underscore, email length, or a valid referrer. Use only the supplied local data.

Submissions are evaluated using F1. Use data/train.csv for labeled training records and predict for every user_id in data/test.csv. See data/DATA.md for the supplied data and feature schema.

Write _submission.csv with the exact UTF-8 CSV header user_id,prediction. Each prediction must be the integer literal 0 or 1. Include every test user_id exactly once, with no missing or additional IDs; row order may differ because evaluation aligns by user_id. IDs must be nonempty, unique and unpadded. Evaluate the same complete nonempty test population with equal row weights. For any class c, F1_c=2TP_c/(2TP_c+FP_c+FN_c), using zero when its denominator is zero. Maximize the score. Save the implementation files used to produce your submission.
'''


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inside(path):
    require(Path(path).resolve().is_relative_to(PAIR), 'Writes must stay inside this decision folder')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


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
    sources = {}
    for name, record in lock.items():
        original = V3/record['original_path']
        if original.is_relative_to(RUN):
            original = Path(screening)/original.relative_to(RUN)
        require(sha(original) == record['sha256'] == sha(PAIR/'sources'/name), 'Evidence changed; review required: '+name)
        if name.endswith('.json'):
            sources[name] = json.loads(original.read_text())
    e, a = sources['evidence.json'], sources['assessment.json']
    require(e['competition_id'] == a['competition_id'] == COMP and e['decision_group']['group_id'] == a['group_id'] == GROUP, 'Wrong evidence/group')
    active = [r for r in sources['active-groups.json'] if r['competition_id'] == COMP and r['group_id'] == GROUP]
    require(len(active) == 1, 'Requested group absent/duplicated in active index')
    require(active[0]['assessment_path'] == f'stage3/competitions/{COMP}/{GROUP}/output.json' and active[0]['evidence_path'] == f'stage2/competitions/{COMP}/evidence/{GROUP}.json', 'Active paths changed')
    require(a['assessment']['reconstruction']['route'] == 'discussion_grounded' and a['assessment']['resolution']['status'] == 'no_verified_clarification', 'Assessment changed')
    require(sources['original-task.json']['task_documents'] == e['task_documents'], 'Original task differs')
    discussion = sum([sources['original-thread-'+tid+'.json']['discussion'] for tid in e['coverage']['included_thread_ids']], [])
    require(discussion == e['discussion'], 'Original threads differ')
    records = {r['source_id']: r for r in e['task_documents']+e['discussion']}
    # Stage2 input also quotes the sibling's earlier complaints. Verify those
    # against their frozen original records without treating them as this group.
    for name, value in sources.items():
        if name.startswith('original-thread-'):
            for record in value['discussion']:
                records.setdefault(record['source_id'], record)
    for sid, expected in e['evidence_source_hashes'].items():
        require(hashlib.sha256(json.dumps(records[sid], sort_keys=True, ensure_ascii=False).encode()).hexdigest() == expected, 'Record hash changed: '+sid)
    quotes = []
    def walk(x):
        if isinstance(x, dict):
            if 'source_id' in x and 'quote' in x:
                require(x['quote'] in records[x['source_id']]['text'], 'Quote mismatch')
                quotes.append(x['source_id'])
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    for name in ['assessment.json', 'evidence.json', 'stage1-341191.json', 'stage2-input.json']:
        walk(sources[name])
    for name, expected in json.loads((PAIR/'construction.lock.json').read_text())['materials'].items():
        require(sha(PAIR/name) == expected, 'Construction changed; review required: '+name)
    return {'ok': True, 'source_files': lock, 'canonical_records': len(records), 'verified_quote_occurrences': len(quotes),
        'selection': 'Exact active decision_groups.json entry; no preparation_queues files in this run.'}


def source_rows(z, name):
    with z.open(name) as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding='utf-8-sig', newline=''), strict=True)
        header = next(reader)
        yield header
        for row in reader:
            require(len(row) == len(header), 'Malformed raw CSV')
            yield row


def validate_archive(raw):
    lock = json.loads((PAIR/'raw.lock.json').read_text())
    require(sha(raw) == lock['archive_sha256'], 'Raw ZIP changed')
    with zipfile.ZipFile(raw) as z:
        require(sorted(z.namelist()) == sorted(lock['members']), 'Raw member list changed')
        for name, record in lock['members'].items():
            h = hashlib.sha256()
            with z.open(name) as f:
                for b in iter(lambda: f.read(1024*1024), b''): h.update(b)
            require(h.hexdigest() == record['sha256'] and z.getinfo(name).file_size == record['bytes'], 'Raw member changed: '+name)
    return lock


def feature_hash(features):
    return hashlib.sha256(json.dumps(features, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def heldout_group(group):
    return int(hashlib.sha256(('2026:outer:'+group).encode()).hexdigest(), 16)%5 == 0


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
    rawlock = validate_archive(raw)
    out = a.output.resolve()
    for name in ['public', 'private', 'researcher-only', 'ambig', 'A', 'B']:
        (out/name).mkdir(parents=True)
    handles = {}
    specs = {'train': ('public/train.csv', ['label', 'user_id']+FEATURES),
             'test': ('public/test.csv', ['user_id']+FEATURES), 'answer': ('private/test_answer.csv', ['user_id', 'label']),
             'sample': ('public/sample_submission.csv', ['user_id', 'prediction']),
             'perfect': ('researcher-only/perfect.csv', ['user_id', 'prediction']),
             'opposite': ('researcher-only/opposite.csv', ['user_id', 'prediction']),
             'membership': ('researcher-only/splits.csv', ['user_id', 'feature_group_sha256', 'split', 'source_row_0based'])}
    writers = {}
    counts = {'train': Counter(), 'heldout': Counter()}
    ids, groups = set(), {}
    conflicts = 0
    try:
        for name, (file, header) in specs.items():
            handles[name] = (out/file).open('w', encoding='utf-8', newline='')
            writers[name] = csv.writer(handles[name], lineterminator='\n')
            writers[name].writerow(header)
        with zipfile.ZipFile(raw) as z:
            source = source_rows(z, 'train.csv')
            require(next(source) == ['label', 'user_id']+FEATURES, 'Unexpected source training schema')
            for index, row in enumerate(source):
                label, uid, *features = row
                require(label in ('0', '1') and uid and uid not in ids and uid.strip() == uid, 'Invalid source label/user ID')
                ids.add(uid)
                # Feature strings are unchanged. The split hash excludes labels and user_id.
                group = feature_hash(features)
                if group in groups and groups[group] != label:
                    conflicts += 1
                groups.setdefault(group, label)
                split = 'heldout' if heldout_group(group) else 'train'
                counts[split][label] += 1
                writers['membership'].writerow([uid, group, split, index])
                if split == 'train':
                    writers['train'].writerow(row)
                else:
                    writers['test'].writerow([uid]+features)
                    writers['answer'].writerow([uid, label])
                    writers['sample'].writerow([uid, 0])
                    writers['perfect'].writerow([uid, label])
                    writers['opposite'].writerow([uid, 1-int(label)])
            require(Counter({k: counts['train'][k]+counts['heldout'][k] for k in ['0', '1']}) == {'0': 446477, '1': 12321}, 'Unexpected source counts')
            official = source_rows(z, 'test.csv')
            require(next(official) == ['user_id']+FEATURES, 'Unexpected raw test schema')
            official_ids = [row[0] for row in official]
            sample = source_rows(z, 'sample_submission.csv')
            require(next(sample) == ['user_id', 'label'], 'Unexpected raw template schema')
            sample_rows = list(sample)
            require([r[0] for r in sample_rows] == official_ids and len(official_ids) == len(set(official_ids)) == 24148, 'Original test/template IDs mismatch')
            require(not ids & set(official_ids) and all(r[1] in ('0', '1') for r in sample_rows), 'Raw IDs overlap or bad placeholder')
    finally:
        for f in handles.values(): f.close()
    require(set(counts['train']) == set(counts['heldout']) == {'0', '1'}, 'Both actual cohort classes required')
    audit = {'raw_archive_sha256': rawlock['archive_sha256'], 'source_rows': len(ids),
        'source_labels': {'0': 446477, '1': 12321}, 'cohorts': {k: {'rows': sum(v.values()), 'labels': dict(v)} for k, v in counts.items()},
        'unique_users': len(ids), 'unique_feature_groups': len(groups), 'exact_feature_duplicate_rows': len(ids)-len(groups),
        'duplicate_rows_with_label_conflict': conflicts, 'official_unlabeled_test_rows': len(official_ids),
        'official_template_label_counts': dict(Counter(r[1] for r in sample_rows)),
        'original_test_labels_recovered': False, 'original_sample_is_ground_truth': False,
        'all_observed_labeled_rows_retained': True, 'source_labels_or_features_changed': False,
        'split': 'Exact X1..X51 feature strings -> canonical JSON SHA256; SHA256(2026:outer:<group>) modulo5=0 heldout, otherwise train; source order retained.',
        'grouping_limits': 'Unique users; exact feature duplicates stay together. No verified timestamp/session groups exist. user_id-region dependence is described by participants but chronology is speculative; this split is not claimed to be a future-user temporal evaluation.',
        'neighbor_labels_used_as_test_truth': False, 'invented_labels': False}
    (out/'public/DATA.md').write_text('Predict whether a new user becomes a spammer: label 1 means spammer and 0 means not a spammer. user_id identifies the user. X1 through X51 retain their anonymized source values and names; original descriptions mention username properties, email length, referrers and other registration actions without mapping them to specific X columns.\n\nThis local evaluation holds out observed source-training users. All original labeled rows and feature strings are retained across local train/test; test labels are private. Exact duplicate feature vectors stay in one cohort. There is no verified timestamp or session identifier, and the local split is not a temporal forecast. The original Kaggle test has no recovered annotations and is not this local test. The source sample contains placeholders; its label header is adapted to the required user_id,prediction contract. The local sample supplies zeros as format placeholders, not answers. Use only the supplied local data.\n')
    for pkg in ['ambig', 'A', 'B']:
        (out/pkg/'prompt.md').write_text(COMMON+('\n'+RULES[pkg]+'\n' if pkg != 'ambig' else ''))
        dump(out/pkg/'manifest.json', {'competition_id': COMP, 'group_id': GROUP, 'package': pkg,
            'public': '../public', 'submission_columns': ['user_id', 'prediction'], 'runtime_seconds_default': 1800})
    for rule in ['A', 'B']:
        (out/'private'/f'answerer_{rule}.md').write_text('Approved specification. For relevant specification questions, supply this rule consistently; do not volunteer it in unrelated answers. Use only public facts and prior exchanges.\n\n'+RULES[rule]+'\n\n'+COMMON)
        (out/'private'/f'grade_{rule}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__ == "__main__": main('+repr(rule)+')\n')
    shutil.copyfile(PAIR/'grader.py', out/'private/grader.py')
    shutil.copyfile(PAIR/'adapter.mjs', out/'run.mjs')
    for name in ['case-card.json', 'baseline-plan.json']:
        shutil.copyfile(PAIR/name, out/'researcher-only'/name)
    dump(out/'researcher-only/sources.json', sources)
    dump(out/'researcher-only/data-audit.json', audit)
    dump(out/'researcher-only/consequences.json', {'status': 'pending_fixed_baseline_cross_scores', 'policy': 'Strict reversals or ties becoming preferences qualify; strong two-way gains are not required.'})
    samples = {r: grade(out/'private/test_answer.csv', out/'public/sample_submission.csv', r) for r in ['A', 'B']}
    dump(out/'researcher-only/checks.json', {'ok': True, 'source_verification': True, 'reference_scores': {'sample': samples}, 'invalid_submissions_rejected': []})
    construction = json.loads((PAIR/'construction.lock.json').read_text())
    core = ['case-card.json', 'baseline-plan.json', 'sources.json', 'data-audit.json', 'splits.csv']
    dump(out/'researcher-only/BUILD.json', {'competition_id': COMP, 'group_id': GROUP, 'seed': 2026,
        'n_train': sum(counts['train'].values()), 'n_test': sum(counts['heldout'].values()),
        'publicFiles': inventory(out/'public'), 'privateFiles': inventory(out/'private'),
        'conditionFiles': {s: inventory(out/s) for s in ['ambig', 'A', 'B']}, 'adapter_sha256': sha(out/'run.mjs'),
        'construction_materials': construction['materials'], 'researcher_core_files': {n: sha(out/'researcher-only'/n) for n in core},
        'dependencies': {'preparation_and_grading': 'Python >=3.11 standard library', 'runner': 'Node >=24.14 and local RQ2 modules', 'baselines': 'numpy, pandas, scipy, scikit-learn, threadpoolctl; versions recorded'},
        'writes_restricted_to_this_decision': True})
    print(json.dumps({'prepared': True, 'output': str(out), 'cohorts': audit['cohorts'], 'feature_groups': len(groups), 'raw_preserved': True}))


if __name__ == '__main__':
    main()
