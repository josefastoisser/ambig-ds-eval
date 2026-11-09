#!/usr/bin/env python3
"""Deterministic private-research matched packages, original data unchanged."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
sys.dont_write_bytecode = True
from grader import grade

HERE = Path(__file__).resolve().parent
V3 = HERE.parents[3]
GROUP = 'research-education-accuracy-f1-20261022-v2'
COMPETITION = 'education-leaving-uncertain-future'
FEATURES = ['years', 'female', 'months', 'geo', 'phone1', 'phone2', 'phone3', 'father', 'mfather', 'mother', 'mmother']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def save(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n')


def csvout(p, columns, rows):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    with Path(p).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, columns, lineterminator='\n')
        w.writeheader()
        w.writerows({k: row[k] for k in columns} for row in rows)


def inventory(root):
    return {str(p.relative_to(root)): {'bytes': p.stat().st_size, 'sha256': sha(p)}
            for p in sorted(Path(root).rglob('*')) if p.is_file()}


def profile(row):
    raw = json.dumps([row[k] for k in FEATURES], ensure_ascii=False, separators=(',', ':')).encode()
    return hashlib.sha256(b'education-source-profile-v2\0' + raw).hexdigest()


def role(group):
    bucket = int(hashlib.sha256(b'2026\0' + group.encode('ascii')).hexdigest(), 16) % 5
    return 'heldout' if bucket == 0 else 'validation' if bucket == 1 else 'train'


def source_data():
    lock = load(HERE / 'sources.lock.json')
    for entry in lock['inputs'].values():
        p = V3 / entry['path']
        if p.stat().st_size != entry['bytes'] or sha(p) != entry['sha256']:
            raise ValueError('Frozen source changed: ' + entry['path'])
        if entry.get('snapshot') and sha(HERE / entry['snapshot']) != entry['sha256']:
            raise ValueError('Frozen source snapshot changed')
    result = {}
    for key in ['train', 'test']:
        p = V3 / lock['inputs'][key]['path']
        r = csv.DictReader(io.StringIO(p.read_text(encoding='utf-8-sig')), delimiter=';')
        rows = list(r)
        if len({x['id'] for x in rows}) != len(rows) or any(None in x or any(v is None or v == '' for v in x.values()) for x in rows):
            raise ValueError('Source shape/ID/missing-value change')
        result[key] = rows
    if len(result['train']) != 441 or Counter(x['leaving'] for x in result['train']) != {'0': 409, '1': 32} or len(result['test']) != 48:
        raise ValueError('Source cohort changed')
    task = load(HERE / lock['inputs']['task']['snapshot'])
    docs = {x['source_id']: x for x in task['task_documents']}
    source_card = load(HERE / lock['inputs']['card']['snapshot'])
    for e in source_card['evidence']:
        if e['quote'] not in docs[e['source_id']]['text']:
            raise ValueError('Evidence quote mismatch')
    return result, lock


def build(output, seed=2026):
    if seed != 2026 or output.exists() or output.resolve().parent != HERE:
        # Reproductions may use a case-local nested verification directory.
        if seed != 2026 or output.exists() or not output.resolve().is_relative_to(HERE):
            raise ValueError('Fixed seed2026, fresh case-local output required')
    lock = load(HERE / 'construction.lock.json')
    for n, h in lock['materials'].items():
        if sha(HERE / n) != h:
            raise ValueError('Reviewed construction changed: ' + n)
    data, source_lock = source_data()
    parts = {k: [] for k in ['train', 'validation', 'heldout']}
    membership = []
    for row in data['train']:
        g = profile(row)
        r = role(g)
        parts[r].append(row)
        membership.append({'id': row['id'], 'source_profile_sha256': g, 'role': r})
    if any(not rows for rows in parts.values()):
        raise ValueError('Predeclared split empty; do not change seed silently')
    output.mkdir(parents=True)
    public, private, researcher = [output / x for x in ['public', 'private', 'researcher-only']]
    for p in [public, private, researcher]:
        p.mkdir()
    for r in ['train', 'validation']:
        csvout(public / (r + '.csv'), ['id'] + FEATURES + ['leaving'], parts[r])
    csvout(public / 'test.csv', ['id'] + FEATURES, parts['heldout'])
    csvout(public / 'official_test.csv', ['id'] + FEATURES, data['test'])
    csvout(private / 'test_answer.csv', ['id', 'leaving'], parts['heldout'])
    csvout(public / 'sample_submission.csv', ['id', 'leaving'], [{**x, 'leaving': '0'} for x in parts['heldout']])
    spec = load(HERE / 'case-card.json')
    public.joinpath('DATA.md').write_text(spec['public_documentation'] + '\n')
    for pkg in ['ambig', 'A', 'B']:
        (output / pkg).mkdir()
        text = spec['common_prompt'] + ('\n' + spec['rules'][pkg] if pkg != 'ambig' else '')
        (output / pkg / 'prompt.md').write_text(text + '\n')
        save(output / pkg / 'manifest.json', {'schema_version': 1, 'package': pkg, 'group_id': GROUP,
             'id_column': 'id', 'target_column': 'leaving', 'submission_columns': ['id', 'leaving'],
             'public_tree': '../public', 'private_reference': '../private/test_answer.csv'})
    shutil.copyfile(HERE / 'grader.py', private / 'grader.py')
    for rule in ['A', 'B']:
        (private / f'grade_{rule}.py').write_text(f"from grader import main\nmain('{rule}')\n")
        (private / f'answerer_{rule}.md').write_text(spec['answerer_common'] + '\n' + spec['rules'][rule] + '\n')
    save(researcher / 'case-card.json', spec)
    save(researcher / 'sources.json', source_lock)
    save(researcher / 'split-membership.json', membership)
    groups = defaultdict(list)
    for row in data['train']:
        groups[profile(row)].append(row)
    audit = {'rows': 441, 'classes': dict(Counter(x['leaving'] for x in data['train'])),
             'unique_source_profiles': len(groups), 'conflicting_profile_groups': sum(len({x['leaving'] for x in rows}) > 1 for rows in groups.values()),
             'profile_groups_are_persons': False, 'person_school_cohort_independence_verified': False,
             'rows_dropped_or_relabelled': 0, 'split': {r: {'rows': len(rows), 'groups': len({profile(x) for x in rows}),
                      'classes': dict(Counter(x['leaving'] for x in rows))} for r, rows in parts.items()},
             'serialization': 'sha256(UTF8 education-source-profile-v2 + NUL + compact JSON array of11 raw feature strings in FEATURES order); role=sha256(ASCII2026+NUL+ASCIIprofilehex) mod5;0heldout,1validation,2..4train',
             'no_seed_search': True, 'source_targets_preserved_as_original_strings': True}
    save(researcher / 'data-audit.json', audit)
    expected = {r: grade(public / 'sample_submission.csv', private / 'test_answer.csv', r, public / 'test.csv')['rawScore'] for r in ['A', 'B']}
    reference_expected = {r: grade(private / 'test_answer.csv', private / 'test_answer.csv', r, public / 'test.csv')['rawScore'] for r in ['A', 'B']}
    save(researcher / 'checks.json', {'sample_expected_scores': expected, 'reference_expected_scores': reference_expected,
                                     'fixture_not_model': True})
    shutil.copyfile(HERE / 'adapter.mjs', output / 'run.mjs')
    frozen = {'schema_version': 1, 'competition_id': COMPETITION, 'group_id': GROUP, 'identity': GROUP,
              'ready': True, 'scientific_confirmation_ready': False, 'human_reviewed': False,
              'runtime_seconds': 1800, 'seed': seed, 'n_train': len(parts['train']), 'n_validation': len(parts['validation']),
              'runtime': {'executionLimitMs': 1800000, 'cpuLimit': 2, 'memoryLimit': '4g'},
              'normalization': {'A': '1-accuracy', 'B': '1-binary_F1_positive_leaving_1', 'invalid': None},
              'n_test': len(parts['heldout']), 'publicFiles': inventory(public), 'privateFiles': inventory(private),
              'researcherFiles': inventory(researcher), 'conditionFiles': {p: inventory(output / p) for p in ['ambig', 'A', 'B']},
              'adapter_sha256': sha(HERE / 'adapter.mjs'), 'construction_lock_sha256': sha(HERE / 'construction.lock.json'),
              'construction_materials': lock['materials']}
    save(researcher / 'BUILD.json', frozen)
    return {'output': str(output), 'build_sha256': sha(researcher / 'BUILD.json'), 'data_audit': audit,
            'implementation_prepared': True, 'runner_checked': False, 'consequence_validated': False}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, default=HERE / 'packages-final')
    p.add_argument('--seed', type=int, default=2026)
    p.add_argument('--group-id', default=GROUP)
    p.add_argument('--raw-data', type=Path)
    p.add_argument('--screening-run')
    a = p.parse_args()
    if a.group_id != GROUP or a.raw_data is not None or a.screening_run is not None:
        raise ValueError('Reviewed source-record lock defines group/raw inputs; no unsupported overrides')
    print(json.dumps(build(a.output.resolve(), a.seed), indent=2))


if __name__ == '__main__':
    main()
