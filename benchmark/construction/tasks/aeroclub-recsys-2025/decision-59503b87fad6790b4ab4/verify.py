"""Independent formula, data round-trip and invalid-submission checks."""
import collections
import csv
import json
import random
import sys
from pathlib import Path
from prepare import P, COMMON, RES, sha, dump, inventory
from grader import evaluate, score


def rows(path):
    with path.open(newline='') as f:
        yield from csv.DictReader(f)


def verify(root):
    build = json.loads((root / 'researcher-only/BUILD.json').read_text())
    lock = json.loads((P / 'construction.lock.json').read_text())
    assert build['construction_materials'] == lock['materials']
    for name, h in lock['materials'].items():
        assert sha(P / name) == h
    for name, key in [('public', 'publicFiles'), ('private', 'privateFiles')]:
        assert inventory(root / name) == build[key]
    for pkg in ['ambig', 'A', 'B']:
        assert inventory(root / pkg) == build['conditionFiles'][pkg]
        text = (root / pkg / 'prompt.md').read_text()
        assert text == COMMON + ('\n' + RES[pkg] + '\n' if pkg != 'ambig' else '')
        assert not any(w in text.lower() for w in ['researcher', 'reconstruction', 'ambiguity', 'clarification'])
    assert (root / 'public/DATA.md').read_text() == COMMON
    for rule in ['A', 'B']:
        assert (root / 'private' / f'answerer_{rule}.md').read_text() == COMMON + '\n' + RES[rule] + '\nAnswer relevant evaluation questions using this specification; do not volunteer coverage selection in unrelated answers.\n'
    reference = json.loads((root / 'private/test_answer.json').read_text())
    test_labels = {r[0]: r[2] for r in reference['rows']}
    splits = {}
    for split in ['train', 'validation', 'test']:
        ids, sessions, dates = set(), collections.defaultdict(list), []
        count = 0
        for actual, source in zip(rows(root / 'public' / f'{split}.csv'), rows(P / 'preparation-cache-v1' / f'{split}.csv'), strict=True):
            target = int(source.pop('selected'))
            if split != 'test':
                assert int(actual.pop('selected')) == target
            else:
                assert test_labels[actual['Id']] == target
                assert 'selected' not in actual
            assert actual == source
            assert actual['Id'] not in ids
            ids.add(actual['Id'])
            sessions[actual['ranker_id']].append(target)
            dates.append(actual['requestDate'])
            count += 1
        assert all(sum(v) == 1 for v in sessions.values())
        assert count == build['splits'][split]['rows']
        assert len(sessions) == build['splits'][split]['sessions']
        splits[split] = {'ids': ids, 'sessions': set(sessions), 'start': min(dates), 'end': max(dates)}
    for a, b in [('train', 'validation'), ('train', 'test'), ('validation', 'test')]:
        assert not splits[a]['ids'] & splits[b]['ids']
        assert not splits[a]['sessions'] & splits[b]['sessions']
        assert splits[a]['end'] < splits[b]['start']
    sample = root / 'public/sample_submission.csv'
    results = {r: evaluate(root / 'private/test_answer.json', sample, r) for r in ['A', 'B']}
    assert all(r['status'] == 'passed' for r in results.values())
    source_positions = collections.Counter()
    size = collections.Counter(r[1] for r in reference['rows'])
    hits = {}
    for _, key, target in reference['rows']:
        source_positions[key] += 1
        if target:
            hits[key] = source_positions[key] <= 3
    for rule in ['A', 'B']:
        population = [k for k in hits if rule == 'B' or size[k] > 10]
        expected = sum(hits[k] for k in population) / len(population)
        assert abs(results[rule]['rawScore'] - expected) < 1e-14
    text = sample.read_text()
    lines = text.splitlines()
    first = lines[1].rsplit(',', 1)[0]
    invalid = {
        'wrong_header': text.replace('selected', 'target', 1),
        'missing_row': '\n'.join(lines[:-1]) + '\n',
        'extra_row': text + lines[-1] + '\n',
        'wrong_order': '\n'.join([lines[0], lines[2], lines[1], *lines[3:]]) + '\n',
        'zero_rank': '\n'.join([lines[0], first + ',0', *lines[2:]]) + '\n',
        'noninteger_rank': '\n'.join([lines[0], first + ',1.0', *lines[2:]]) + '\n',
        'duplicate_rank': '\n'.join([lines[0], first + ',2', *lines[2:]]) + '\n',
        'wrong_session': text.replace(lines[1], lines[1].replace(lines[1].split(',')[1], 'unknown'), 1)}
    for name, content in invalid.items():
        path = root / 'researcher-only/validation-fixtures' / name / 'bad.csv'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        for rule in ['A', 'B']:
            r = evaluate(root / 'private/test_answer.json', path, rule)
            assert r['status'] == 'failed' and r['rawScore'] is None, name
    fixture = root / 'researcher-only/reference-fixture.csv'
    # Regression for the previously found multiple-positive reference bug.
    fixture.write_text('Id,ranker_id,selected\n1,s,1\n2,s,2\n')
    for labels in [(1, 1), (0, 0)]:
        assert score({'rows': [['1', 's', labels[0]], ['2', 's', labels[1]]]}, fixture, 'B')['status'] == 'failed'
    rng = random.Random(2026)
    for _ in range(100):
        rr, predictions, oracle = [], [], {}
        for k, n in enumerate([1, 3, 4, 10, 11, 20]):
            ranks = list(range(1, n + 1)); rng.shuffle(ranks)
            chosen = rng.randrange(n)
            oracle[str(k)] = (n, ranks[chosen] <= 3)
            for i, rank in enumerate(ranks):
                rr.append([f'{k}-{i}', str(k), int(i == chosen)])
                predictions.append([f'{k}-{i}', str(k), rank])
        with fixture.open('w', newline='') as f:
            w = csv.writer(f); w.writerow(['Id', 'ranker_id', 'selected']); w.writerows(predictions)
        for rule in ['A', 'B']:
            values = [hit for n, hit in oracle.values() if rule == 'B' or n > 10]
            assert abs(score({'rows': rr}, fixture, rule)['rawScore'] - sum(values) / len(values)) < 1e-14
    result = {'ok': True, 'complete_session_roundtrip_all_features': True,
        'one_positive_per_session': True, 'malformed_multiple_positive_reference_rejected': True,
        'temporal_and_group_isolation': True, 'matching_prompts': True,
        'independent_random_metric_checks': 100, 'invalid_submissions_rejected': list(invalid),
        'reference_scores': {'sample': results}, 'splits': build['splits'],
        'source_order_baseline': {r: v['rawScore'] for r, v in results.items()},
        'human_reviewed': False, 'agent_runs': 0}
    dump(root / 'researcher-only/checks.json', result)
    print(json.dumps(result))


if __name__ == '__main__':
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else P / 'packages-final')
