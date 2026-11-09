"""Independent numeric checks, complete label retention and fresh byte rebuild."""
import argparse
import csv
from fractions import Fraction
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
sys.dont_write_bytecode = True
import prepare as prep
import grader


def verify(root, out):
    out.mkdir(parents=True, exist_ok=False)
    frozen = prep.load(root / 'researcher-only/BUILD.json')
    for name, expected in [('public', frozen['publicFiles']), ('private', frozen['privateFiles'])]:
        assert prep.inventory(root / name) == expected
    assert {k: v for k, v in prep.inventory(root / 'researcher-only').items() if k != 'BUILD.json'} == frozen['researcherFiles']
    for p in ['ambig', 'A', 'B']:
        assert prep.inventory(root / p) == frozen['conditionFiles'][p]
    data, source_lock = prep.source_data()
    audit = prep.load(root / 'researcher-only/data-audit.json')
    membership = prep.load(root / 'researcher-only/split-membership.json')
    assert len(membership) == 441 and len({x['id'] for x in membership}) == 441
    lookup = {x['id']: x for x in membership}
    for x in data['train']:
        assert lookup[x['id']]['source_profile_sha256'] == prep.profile(x)
        assert lookup[x['id']]['role'] == prep.role(prep.profile(x))
    groups = {r: {x['source_profile_sha256'] for x in membership if x['role'] == r} for r in ['train', 'validation', 'heldout']}
    assert not (groups['train'] & groups['validation'] or groups['train'] & groups['heldout'] or groups['validation'] & groups['heldout'])
    actual = {}
    for role in ['train', 'validation', 'heldout']:
        file = root / ('private/test_answer.csv' if role == 'heldout' else f'public/{role}.csv')
        with file.open() as f:
            for x in csv.DictReader(f):
                actual[x['id']] = x['leaving']
    assert actual == {x['id']: x['leaving'] for x in data['train']}
    fixture = out / 'arithmetic-fixtures'
    fixture.mkdir()
    ids, ref, pred = [fixture / n for n in ['ids.csv', 'reference.csv', 'prediction.csv']]
    checks = 0
    for truth in itertools.product([0, 1], repeat=4):
        for prediction in itertools.product([0, 1], repeat=4):
            prep.csvout(ids, ['id'], [{'id': str(i)} for i in range(4)])
            prep.csvout(ref, ['id', 'leaving'], [{'id': str(i), 'leaving': y} for i, y in enumerate(truth)])
            prep.csvout(pred, ['id', 'leaving'], [{'id': str(i), 'leaving': prediction[i]} for i in reversed(range(4))])
            correct = sum(y == p for y, p in zip(truth, prediction))
            tp = sum(y == p == 1 for y, p in zip(truth, prediction))
            positives = sum(truth)
            proposed = sum(prediction)
            expected = {'A': float(Fraction(correct, 4)), 'B': float(Fraction(2 * tp, positives + proposed)) if positives + proposed else 0.0}
            for r in ['A', 'B']:
                result = grader.grade(pred, ref, r, ids)
                assert result['valid'] and result['rawScore'] == expected[r]
                checks += 1
    normal = 'id,leaving\n0,0\n1,1\n2,0\n3,1\n'
    pred.write_text('\ufeff' + normal)
    assert grader.grade(pred, pred, 'A', ids)['rawScore'] == 1
    assert grader.grade(pred, pred, 'B', ids)['rawScore'] == 1
    bad = ['', 'id,leaving\n', normal.replace('id,leaving', 'id,other'), normal + '0,0\n', normal + '4,0\n',
           normal.replace('0,0\n', ''), normal.replace('0,0', '00,0'), normal.replace('0,0', ' 0,0'), normal.replace('0,0', '0,0,extra'), normal + '\n']
    bad += [normal.replace('0,0', '0,' + value) for value in ['0.0', '1.0', 'NaN', 'inf', '-1', '2', '', ' 0', '0\0']]
    for text in bad:
        pred.write_text(text)
        for rule in ['A', 'B']:
            for validate in [False, True]:
                got = grader.grade(pred, ref, rule, ids, validate)
                assert got['status'] == 'failed' and got['valid'] is False and got['rawScore'] is None
    pred.write_text(normal)
    for rule in ['A', 'B']:
        missing = grader.grade(pred, fixture / 'missing.csv', rule, ids)
        assert missing['status'] == 'blocked' and missing['rawScore'] is None
    rebuilt = out / 'reproduced-packages'
    prep.build(rebuilt)
    assert prep.inventory(rebuilt) == prep.inventory(root)
    commands = []
    for rule in ['A', 'B']:
        cmd = [sys.executable, '-B', str(root / f'private/grade_{rule}.py'), '--submission', str(root / 'public/sample_submission.csv'),
               '--ids', str(root / 'public/test.csv'), '--answer', str(root / 'private/test_answer.csv')]
        p = subprocess.run(cmd, capture_output=True, text=True)
        assert p.returncode == 0 and json.loads(p.stdout)['status'] == 'passed'
        commands.append({'argv': cmd, 'exit_code': p.returncode, 'result': json.loads(p.stdout)})
    for seed in [2027]:
        rejected = subprocess.run([sys.executable, '-B', str(prep.HERE / 'prepare.py'), '--seed', str(seed), '--output', str(out / 'wrong-seed')], capture_output=True, text=True)
        assert rejected.returncode != 0 and not (out / 'wrong-seed').exists()
    old = prep.load(prep.HERE / 'preservation-before.json')
    oldroot = prep.V3 / old['old_case']
    assert prep.inventory(oldroot) == old['files']
    result = {'ok': True, 'source_targets_all441_exact': True, 'profile_groups_disjoint': True,
              'conflicting_profiles_retained': audit['conflicting_profile_groups'], 'split': audit['split'],
              'independent_fraction_rule_checks': checks, 'invalid_artifacts_per_rule': len(bad),
              'generated_grader_CLIs': commands, 'fresh_byte_identical_reproduction': True,
              'byte_identical_files': len(prep.inventory(root)), 'old_construction_unchanged': True,
              'arithmetic_fixtures_are_consequence_witnesses': False, 'models_fit': 0}
    prep.save(out / 'verification.json', result)
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, default=prep.HERE / 'packages-final')
    p.add_argument('--output', type=Path)
    a = p.parse_args()
    out = a.output or Path(tempfile.mkdtemp(prefix='numeric-rebuild-', dir=prep.HERE / 'verification')) / 'reports'
    print(json.dumps(verify(a.root.resolve(), out.resolve()), indent=2))
