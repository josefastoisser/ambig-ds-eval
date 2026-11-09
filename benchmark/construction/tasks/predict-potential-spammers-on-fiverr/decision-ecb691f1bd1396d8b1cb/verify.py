#!/usr/bin/env python3
"""Independent formulas, source fidelity, identical contracts, leakage and rebuild checks."""
import argparse
from collections import Counter
import csv
from fractions import Fraction
import json
from pathlib import Path
import random
import subprocess
import sys
import uuid
import zipfile
sys.dont_write_bytecode = True
import prepare as p
from grader import grade, score, table


def verify(root, reproduce):
    source = p.verify_sources()
    build = json.loads((root/'researcher-only/BUILD.json').read_text())
    for directory, expected in [('public', build['publicFiles']), ('private', build['privateFiles'])]+[(s, build['conditionFiles'][s]) for s in ['ambig', 'A', 'B']]:
        p.require(p.inventory(root/directory) == expected, 'Changed build: '+directory)
    for name, expected in build['researcher_core_files'].items():
        p.require(p.sha(root/'researcher-only'/name) == expected, 'Changed private core: '+name)
    assert p.sha(root/'run.mjs') == build['adapter_sha256']
    assert build['construction_materials'] == json.loads((p.PAIR/'construction.lock.json').read_text())['materials']
    assert (root/'ambig/prompt.md').read_text() == p.COMMON
    for rule in ['A', 'B']:
        assert (root/rule/'prompt.md').read_text() == p.COMMON+'\n'+p.RULES[rule]+'\n'
        card = (root/'private'/f'answerer_{rule}.md').read_text()
        assert p.RULES[rule] in card and p.RULES['B' if rule == 'A' else 'A'] not in card
        assert not any(x in card for x in ['1885411', '1885424', 'open_channels', 'Aidan', 'test_answer.csv', 'splits.csv', 'class_weight'])
    publictext = (root/'public/DATA.md').read_text()+p.COMMON
    assert not any(s in publictext for s in ['macro', 'open_channels', 'rescored', 'average=', 'Macro F1'])
    p.validate_archive(p.RAW)
    # Stream all source rows against the complete split, unchanged features and labels.
    counts = {'train': Counter(), 'heldout': Counter()}
    with (root/'public/train.csv').open(newline='') as tf, (root/'public/test.csv').open(newline='') as hf, (root/'private/test_answer.csv').open(newline='') as af, (root/'researcher-only/splits.csv').open(newline='') as mf, zipfile.ZipFile(p.RAW) as z:
        tr, test, answer, membership = csv.reader(tf), csv.reader(hf), csv.reader(af), csv.DictReader(mf)
        assert next(tr) == ['label', 'user_id']+p.FEATURES and next(test) == ['user_id']+p.FEATURES and next(answer) == ['user_id', 'label']
        raw = p.source_rows(z, 'train.csv')
        assert next(raw) == ['label', 'user_id']+p.FEATURES
        groups = {}
        for index, row in enumerate(raw):
            label, uid, *features = row
            group = p.feature_hash(features)
            split = 'heldout' if p.heldout_group(group) else 'train'
            observed = next(membership)
            assert observed == {'user_id': uid, 'feature_group_sha256': group, 'split': split, 'source_row_0based': str(index)}
            assert groups.get(group, split) == split
            groups[group] = split
            counts[split][label] += 1
            if split == 'train':
                assert next(tr) == row
            else:
                assert next(test) == [uid]+features and next(answer) == [uid, label]
        for stream in [tr, test, answer, membership]:
            assert next(stream, None) is None
    assert sum(counts['train'].values()) == build['n_train'] and sum(counts['heldout'].values()) == build['n_test']
    import sklearn
    from sklearn.metrics import f1_score
    rng = random.Random(2026)
    independent = 0
    for n in [1, 2, 10, 100]:
        for _ in range(30):
            yy = [rng.randrange(2) for _ in range(n)]
            pp = [rng.randrange(2) for _ in yy]
            for rule, average in [('A', 'macro'), ('B', 'binary')]:
                expected = f1_score(yy, pp, labels=[0, 1], pos_label=1, average=average, zero_division=0)
                assert abs(score(yy, pp, rule)-expected) < 1e-14
            independent += 1
    assert score([0], [0], 'A') == .5 and score([0], [0], 'B') == 0
    assert score([1], [1], 'A') == .5 and score([1], [1], 'B') == 1
    # This source toy is an analytic unit example, not a dataset reference.
    yy = [1, 1]+[0]*8
    pred_p, pred_q = [1]*4+[0]*6, [1]+[0]*9
    toy = {'type': 'source_analytic_fixture_only_not_empirical_data', 'P': {r: score(yy, pred_p, r) for r in ['A', 'B']},
           'Q': {r: score(yy, pred_q, r) for r in ['A', 'B']}, 'B_tie_exact': str(Fraction(2, 3)),
           'A_P_minus_Q_exact': str(-Fraction(5, 119))}
    assert toy['P']['B'] == toy['Q']['B'] and toy['P']['A'] < toy['Q']['A']
    p.dump(root/'researcher-only/mathematical-witness.json', toy)
    original = (root/'public/sample_submission.csv').read_text()
    lines = original.splitlines()
    uid = lines[1].split(',')[0]
    invalid = {'wrong_header': original.replace('prediction', 'label', 1), 'missing': '\n'.join(lines[:-1])+'\n',
        'duplicate': original+lines[1]+'\n', 'extra': original+'unknown_id,0\n', 'empty': 'user_id,prediction\n',
        'malformed': 'user_id,prediction\nx,0,extra\n', 'empty_id': original.replace(uid+',', ',', 1),
        'padded_id': original.replace(uid+',', ' '+uid+',', 1)}
    for name, value in [('probability', '.5'), ('decimal_zero', '0.0'), ('decimal_one', '1.0'), ('scientific_integer', '1e0'), ('boolean', 'True'), ('padded_binary', ' 0'), ('nan', 'nan'), ('infinity', 'inf'), ('negative', '-1'), ('two', '2'), ('blank', '')]:
        invalid[name] = original.replace(lines[1]+'\n', uid+','+value+'\n', 1)
    fixture = root/'researcher-only/validation-fixtures'
    for name, text in invalid.items():
        (fixture/name).mkdir(parents=True, exist_ok=True)
        (fixture/name/'bad.csv').write_text(text)
    (fixture/'invalid_utf8').mkdir(parents=True, exist_ok=True)
    (fixture/'invalid_utf8/bad.csv').write_bytes(b'user_id,prediction\n\xff,0\n')
    rejected = sorted([*invalid, 'invalid_utf8'])
    for name in rejected:
        for rule in ['A', 'B']:
            result = grade(root/'private/test_answer.csv', fixture/name/'bad.csv', rule)
            assert result['status'] == 'failed' and result['rawScore'] is None
    answer = table(root/'private/test_answer.csv', True)
    p.write_csv(fixture/'reordered-perfect.csv', ['user_id', 'prediction'], [[uid, answer[uid]] for uid in reversed(answer)])
    for rule in ['A', 'B']:
        assert grade(root/'private/test_answer.csv', fixture/'reordered-perfect.csv', rule)['rawScore'] == 1
        result = subprocess.run([sys.executable, str(root/'private'/f'grade_{rule}.py'), '--answer', str(root/'private/test_answer.csv'), '--submission', str(root/'public/sample_submission.csv')], capture_output=True, text=True, check=True)
        assert json.loads(result.stdout) == grade(root/'private/test_answer.csv', root/'public/sample_submission.csv', rule)
    checks = json.loads((root/'researcher-only/checks.json').read_text())
    checks.update({'ok': True, 'offline_verified': True, 'independent_examples': independent, 'independent_library': 'sklearn '+sklearn.__version__,
        'strict_integer_binary_contract': True, 'invalid_submissions_rejected': rejected, 'id_alignment_arbitrary_order': True,
        'source_labels_features_and_rows_unchanged': True, 'feature_duplicate_groups_disjoint': True})
    p.dump(root/'researcher-only/checks.json', checks)
    reproduction = None
    if reproduce:
        temporary = p.PAIR/'verification-temporary'/('reproduction-'+uuid.uuid4().hex[:8])
        temporary.parent.mkdir(exist_ok=True)
        subprocess.run([sys.executable, str(p.PAIR/'prepare.py'), '--output', str(temporary)], capture_output=True, text=True, check=True)
        assert json.loads((temporary/'researcher-only/BUILD.json').read_text()) == build
        for folder in ['public', 'private', 'ambig', 'A', 'B']:
            assert p.inventory(temporary/folder) == p.inventory(root/folder)
        assert p.sha(temporary/'run.mjs') == p.sha(root/'run.mjs')
        reproduction = {'ok': True, 'temporary_build': str(temporary.relative_to(p.PAIR)), 'public_private_prompts_cards_graders_adapter_and_BUILD_identical': True,
                        'retained_for_audit': True}
        p.dump(temporary.parent/(temporary.name+'-report.json'), reproduction)
    return {'ok': True, 'sources': source, 'cohorts': {k: dict(v) for k, v in counts.items()}, 'independent_examples': independent,
        'binary_F1_is_positive_class_not_micro': True, 'matched_conditions': True, 'original_labels_features_and_split_verified': True,
        'integer_binary_contract': True, 'invalid_submissions': rejected, 'later_macro_answers_and_open_channels_absent_from_common_public_inputs': True,
        'reproduction': reproduction, 'preparation': 'verified', 'runner': 'separate_report', 'consequences': 'separate_report', 'human_reviewed': False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=p.PAIR/'packages-final')
    parser.add_argument('--report', type=Path, default=p.PAIR/'verification/preparation.json')
    parser.add_argument('--reproduce', action='store_true')
    a = parser.parse_args()
    p.inside(a.root)
    p.inside(a.report)
    p.require(not a.report.exists(), 'Refusing existing report')
    result = verify(a.root.resolve(), a.reproduce)
    a.report.parent.mkdir(exist_ok=True, parents=True)
    p.dump(a.report, result)
    print(json.dumps({'ok': True, 'report': str(a.report), 'reproduction': result['reproduction']}))


if __name__ == '__main__':
    main()
