#!/usr/bin/env python3
"""Offline independent scoring, matching, leakage and deterministic-build checks."""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
from contextlib import nullcontext

sys.dont_write_bytecode = True
from case_utils import HERE, V3, sha, save, write_csv, read_csv, inventory, load_raw, audit_split, near_duplicates


def independent(y, p):
    # Direct pair enumeration, independent of the production rank-sum scorer.
    pos = [x for t, x in zip(y, p) if t == 1]
    neg = [x for t, x in zip(y, p) if t == 0]
    auc = sum((a > b) + .5*(a == b) for a in pos for b in neg)/(len(pos)*len(neg))
    q = [max(1e-15, min(1-1e-15, x)) for x in p]
    loss = sum(-math.log(x if t else 1-x) for t, x in zip(y, q))/len(y)
    return {'A': loss, 'B': auc}


def cli_grade(root, file, rule, answer=None):
    r = subprocess.run([sys.executable, '-B', str(root/'private'/f'grade_{rule}.py'), '--submission', str(file),
                        '--answer', str(answer or root/'private/test_answer.csv')], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def run_checks(root):
    root = Path(root)
    raw, labels = load_raw(V3/'downloads/you-are-bot/you-are-bot.zip')
    split = json.loads((root/'researcher-only/split.json').read_text())
    counts, parts, groups = audit_split(raw, labels, split)
    assert counts == json.loads((HERE/'preparation-inputs/checks.json').read_text())
    assert near_duplicates(raw, parts)['cross_partition_pairs'] == 0
    excluded = set(split['near_duplicate_purge']['excluded_training_dialogue_ids'])
    all_ids = set()
    for part in ['train', 'validation', 'test']:
        rows = read_csv(root/'public'/f'{part}.csv')
        expected = [r for r in labels if parts[r['dialog_id']] == part]
        cols = ['ID', 'dialog_id', 'participant_index'] + ([] if part == 'test' else ['is_bot'])
        assert rows == [{k: r[k] for k in cols} for r in expected]
        messages = json.loads((root/'public'/f'{part}_dialogues.json').read_text())
        assert messages == {d: raw[d] for d in raw if parts[d] == part}
        assert not excluded.intersection(messages)
        assert not all_ids.intersection(r['ID'] for r in rows)
        all_ids.update(r['ID'] for r in rows)
    answer = read_csv(root/'private/test_answer.csv')
    test = read_csv(root/'public/test.csv')
    assert [r['ID'] for r in answer] == [r['ID'] for r in test]
    truth = [int(r['is_bot']) for r in answer]
    spec = importlib.util.spec_from_file_location('generated_grader', root/'private/grader.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    examples = [([0, 0, 1, 1], [.49, .48, .51, .52]), ([0, 0, 1, 1], [.1, .4, .3, .9]),
                ([0, 1], [0., 1.]), ([0, 1], [1., 0.]), ([0, 1], [.5, .5]),
                ([0, 1, 0, 1], [0, 1e-17, 1-1e-16, 1])]
    rng = random.Random(2026)
    for _ in range(80):
        y = [0, 1] + [rng.randrange(2) for _ in range(18)]
        p = [rng.choice([0, .1, .3, .5, .7, .9, 1]) for _ in y]
        examples.append((y, p))
    for y, p in examples:
        got, expected = module.metrics(y, p), independent(y, p)
        for rule in ['A', 'B']:
            assert math.isclose(got[rule], expected[rule], abs_tol=1e-12), (got, expected)
    try:
        module.metrics([1, 1], [.5, .5])
        raise AssertionError('Missing reference class not rejected')
    except module.ConstructionError:
        pass
    fixtures = root/'researcher-only/validation-fixtures'
    fixtures.mkdir(parents=True, exist_ok=True)
    reference_scores = {}
    for name, probabilities in [('perfect', truth), ('reverse', [1-y for y in truth]), ('constant', [.5]*len(truth)),
                                ('sample', [float(r['is_bot']) for r in read_csv(root/'public/sample_submission.csv')])]:
        file = fixtures/(name+'.csv')
        write_csv(file, [{'ID': r['ID'], 'is_bot': p} for r, p in zip(answer, probabilities)], ['ID', 'is_bot'])
        expected = independent(truth, probabilities)
        reference_scores[name] = {}
        for rule in ['A', 'B']:
            got = cli_grade(root, file, rule)
            assert got['status'] == 'passed' and got['valid']
            assert math.isclose(got['rawScore'], expected[rule], abs_tol=1e-12)
            assert got['direction'] == ('minimize' if rule == 'A' else 'maximize')
            reference_scores[name][rule] = got
    valid = [{'ID': r['ID'], 'is_bot': .5} for r in answer]
    def rendered(rows):
        f = io.StringIO()
        w = csv.DictWriter(f, ['ID', 'is_bot'], lineterminator='\n')
        w.writeheader(); w.writerows(rows)
        return f.getvalue()
    text = rendered(valid)
    invalid = {
        'missing': rendered(valid[:-1]), 'extra': rendered(valid + [{'ID': 'extra_0', 'is_bot': .5}]),
        'duplicate': rendered(valid + [valid[0]]), 'empty': '', 'header': text.replace('ID,is_bot', 'ID,wrong', 1),
        'extra_column': text.replace('ID,is_bot', 'ID,is_bot,extra', 1), 'blank_line': text+'\n',
        'non_utf8': b'ID,is_bot\n\xff,0.5\n', 'unterminated_quote': 'ID,is_bot\n"bad,0.5',
    }
    for name, value in [('nan', 'nan'), ('inf', 'inf'), ('negative', '-0.01'), ('over_one', '1.01'), ('blank', '')]:
        invalid[name] = rendered([{**valid[0], 'is_bot': value}, *valid[1:]])
    rejected = []
    for name, value in invalid.items():
        file = fixtures/(name+'.csv')
        file.write_bytes(value if isinstance(value, bytes) else value.encode())
        for rule in ['A', 'B']:
            r = cli_grade(root, file, rule)
            assert r['status'] == 'failed' and r['rawScore'] is None and not r['valid'], name
        rejected.append(name)
    # Reordering is legal; boundary values 0 and 1 were checked above.
    file = fixtures/'reordered.csv'
    write_csv(file, list(reversed(valid)), ['ID', 'is_bot'])
    assert all(cli_grade(root, file, rule)['status'] == 'passed' for rule in ['A', 'B'])
    file = fixtures/'one_class_answer.csv'
    write_csv(file, [{'ID': r['ID'], 'is_bot': 0} for r in answer], ['ID', 'is_bot'])
    assert all(cli_grade(root, fixtures/'sample.csv', rule, file)['status'] == 'construction_error' for rule in ['A', 'B'])
    ambig = (root/'ambig/prompt.md').read_text()
    from prepare import RULES
    assert not any(s in ambig.lower() for s in ['logloss', 'roc auc', 'ambigu', 'ask for clarification'])
    for rule in ['A', 'B']:
        assert (root/rule/'prompt.md').read_text().replace(RULES[rule]+'\n', '') == ambig
    assert set(inventory(root/'public')) == {'train.csv', 'validation.csv', 'test.csv', 'sample_submission.csv',
                                               'train_dialogues.json', 'validation_dialogues.json', 'test_dialogues.json', 'DATA.md'}
    p, q = independent(*examples[0]), independent(*examples[1])
    assert q['A'] < p['A'] and q['B'] < p['B']
    return {'ok': True, 'counts': counts, 'independent_numeric_examples': len(examples),
            'independent_oracle': 'Direct positive/negative pair enumeration and scalar natural-log expression',
            'reference_scores': reference_scores, 'invalid_submissions_rejected': rejected,
            'missing_reference_class': 'construction_error', 'reordered_ids': 'accepted',
            'raw_messages_and_order_preserved': True, 'prompt_only_rule_difference': True,
            'test_labels_absent_from_public_inputs': True,
            'training_near_duplicate_purge_verified': True,
            'near_duplicate_cross_partition_pairs': 0,
            'arithmetic_witness': {'status': 'mathematical_only', 'P': p, 'Q': q,
                                   'A_prefers': 'Q', 'B_prefers': 'P', 'empirical_consequence': False}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=HERE/'packages-final')
    p.add_argument('--reproduce', action='store_true')
    args = p.parse_args()
    expected = json.loads((args.root/'researcher-only/BUILD.json').read_text())
    for folder, key in [('public', 'publicFiles'), ('private', 'privateFiles'), ('ambig', None), ('A', None), ('B', None)]:
        frozen = expected[key] if key else expected['conditionFiles'][folder]
        assert inventory(args.root/folder) == frozen, 'Frozen generated assets changed: '+folder
    assert sha(args.root/'run.mjs') == expected['adapter_sha256']
    for name, record in expected['researcherFiles'].items():
        assert sha(args.root/'researcher-only'/name) == record['sha256'], name
    result = run_checks(args.root)
    assert result == json.loads((args.root/'researcher-only/checks.json').read_text())
    if args.reproduce:
        temp = HERE/'verification-temporary'
        temp.mkdir(exist_ok=True)
        # Retain fixtures until reports are written; directory removal can be
        # denied by a managed workspace even when file reads/writes succeed.
        with nullcontext(tempfile.mkdtemp(prefix='rebuild-', dir=temp)) as directory:
            out = Path(directory)/'packages'
            subprocess.run([sys.executable, '-B', str(HERE/'prepare.py'), '--output', str(out)], check=True, capture_output=True, text=True)
            expected_files = {k: v for k, v in inventory(args.root).items()
                              if not k.startswith('researcher-only/runner-checks/') and k not in ['researcher-only/consequences.json']}
            assert inventory(out) == expected_files, 'Rebuild not byte-identical'
            result['reproduced_files'] = len(expected_files)
    report = {'ok': True, 'checks': result, 'reproduction_requested': args.reproduce}
    save(HERE/'verification/package-verification.json', report)
    print(json.dumps({'ok': True, 'reproduction_requested': args.reproduce, 'reproduced_files': result.get('reproduced_files')}))


if __name__ == '__main__':
    main()
