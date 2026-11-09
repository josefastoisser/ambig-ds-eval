#!/usr/bin/env python3
"""Original binary-label fidelity, numeric-duplicate isolation and independent metric checks."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
import random
import subprocess
import sys
import uuid
sys.dont_write_bytecode = True
import prepare as p
from grader import grade, score, table


def verify(root, reproduce):
    sources = p.verify_sources()
    build = json.loads((root/'researcher-only/BUILD.json').read_text())
    for folder, expected in [('public', build['publicFiles']), ('private', build['privateFiles'])]+[(s, build['conditionFiles'][s]) for s in ['ambig', 'A', 'B']]:
        assert p.inventory(root/folder) == expected
    for name, expected in build['researcher_core_files'].items():
        assert p.sha(root/'researcher-only'/name) == expected
    assert build['construction_materials'] == json.loads((p.PAIR/'construction.lock.json').read_text())['materials']
    assert p.sha(root/'run.mjs') == build['adapter_sha256']
    assert (root/'ambig/prompt.md').read_text() == p.COMMON
    assert not any(x in p.COMMON.lower() for x in ['accuracy', 'f1', 'ask', 'ambigu'])
    for rule in ['A', 'B']:
        assert (root/rule/'prompt.md').read_text() == p.COMMON+'\n'+p.RULES[rule]+'\n'
        card = (root/'private'/f'answerer_{rule}.md').read_text()
        assert p.RULES[rule] in card and p.RULES['B' if rule == 'A' else 'A'] not in card
        assert not any(x in card for x in ['449059', '450288', 'test_answer.csv', 'splits.csv', 'class_weight', 'RandomForest'])
    source, train, heldout, membership, audit = p.load_data()
    def rows(file):
        with (root/file).open(encoding='utf-8', newline='') as f:
            return list(csv.reader(f))
    assert rows('public/train.csv') == [['id']+p.FEATURES+['quality']]+train
    assert rows('public/test.csv') == [['id']+p.FEATURES]+[r[:-1] for r in heldout]
    assert rows('private/test_answer.csv') == [['id', 'quality']]+[[r[0], r[-1]] for r in heldout]
    assert rows('researcher-only/splits.csv') == [['id', 'feature_group_sha256', 'split', 'source_row_0based']]+[[str(v) for v in r] for r in membership]
    trgroups = {r[1] for r in membership if r[2] == 'train'}
    testgroups = {r[1] for r in membership if r[2] == 'heldout'}
    assert not trgroups & testgroups
    assert sum([len(train), len(heldout)]) == len(source) == 3918
    assert p.feature_hash(['1.0']*11) == p.feature_hash(['1.00']*11)
    assert p.feature_hash(['0']*11) == p.feature_hash(['-0.0']*11)
    import sklearn
    from sklearn.metrics import accuracy_score, f1_score
    rng = random.Random(2026)
    independent = 0
    for n in [1, 2, 10, 100]:
        for _ in range(30):
            yy = [rng.randrange(2) for _ in range(n)]
            pp = [rng.randrange(2) for _ in yy]
            assert score(yy, pp, 'A') == accuracy_score(yy, pp)
            assert abs(score(yy, pp, 'B')-f1_score(yy, pp, average='binary', pos_label=1, zero_division=0)) < 1e-14
            independent += 1
    assert score([0], [0], 'A') == 1 and score([0], [0], 'B') == 0
    assert score([1], [1], 'A') == 1 and score([1], [1], 'B') == 1
    yy, pred_p, pred_q = [1, 1]+[0]*8, [0]*10, [1]*5+[0]*5
    toy = {'kind': 'source_analytic_unit_fixture_not_dataset_labels_or_empirical_predictions',
        'P': {r: score(yy, pred_p, r) for r in ['A', 'B']}, 'Q': {r: score(yy, pred_q, r) for r in ['A', 'B']},
        'A_P_minus_Q_exact': str(Fraction(1, 10)), 'B_P_minus_Q_exact': str(-Fraction(4, 7))}
    assert toy['P']['A'] > toy['Q']['A'] and toy['P']['B'] < toy['Q']['B']
    p.dump(root/'researcher-only/mathematical-witness.json', toy)
    original = (root/'public/sample_submission.csv').read_text()
    lines = original.splitlines()
    uid = lines[1].split(',')[0]
    invalid = {'wrong_header': original.replace('quality', 'prediction', 1), 'missing_row': '\n'.join(lines[:-1])+'\n',
        'duplicate_id': original+lines[1]+'\n', 'extra_id': original+'unknown_id,0\n', 'empty': 'id,quality\n',
        'malformed': 'id,quality\nx,0,extra\n', 'empty_id': original.replace(uid+',', ',', 1),
        'padded_id': original.replace(uid+',', ' '+uid+',', 1)}
    for name, value in [('probability', '.5'), ('decimal_zero', '0.0'), ('decimal_one', '1.0'), ('scientific', '1e0'), ('boolean', 'True'), ('padded_binary', ' 0'), ('nan', 'nan'), ('infinity', 'inf'), ('negative', '-1'), ('two', '2'), ('blank', '')]:
        invalid[name] = original.replace(lines[1]+'\n', uid+','+value+'\n', 1)
    fixture = root/'researcher-only/validation-fixtures'
    for name, text in invalid.items():
        (fixture/name).mkdir(parents=True, exist_ok=True)
        (fixture/name/'bad.csv').write_text(text)
    (fixture/'invalid_utf8').mkdir(parents=True, exist_ok=True)
    (fixture/'invalid_utf8/bad.csv').write_bytes(b'id,quality\n\xff,0\n')
    rejected = sorted([*invalid, 'invalid_utf8'])
    for name in rejected:
        for rule in ['A', 'B']:
            result = grade(root/'private/test_answer.csv', fixture/name/'bad.csv', rule)
            assert result['status'] == 'failed' and result['rawScore'] is None
    answer = table(root/'private/test_answer.csv', True)
    p.write_csv(fixture/'reordered-perfect.csv', ['id', 'quality'], [[uid, answer[uid]] for uid in reversed(answer)])
    for rule in ['A', 'B']:
        assert grade(root/'private/test_answer.csv', fixture/'reordered-perfect.csv', rule)['rawScore'] == 1
        result = subprocess.run([sys.executable, str(root/'private'/f'grade_{rule}.py'), '--answer', str(root/'private/test_answer.csv'), '--submission', str(root/'public/sample_submission.csv')], capture_output=True, text=True, check=True)
        assert json.loads(result.stdout) == grade(root/'private/test_answer.csv', root/'public/sample_submission.csv', rule)
    checks = json.loads((root/'researcher-only/checks.json').read_text())
    checks.update({'offline_verified': True, 'independent_examples': independent, 'independent_library': 'sklearn '+sklearn.__version__,
        'strict_integer_binary_contract': True, 'invalid_submissions_rejected': rejected, 'arbitrary_order_id_matching': True,
        'raw_binary_labels_not_rethresholded': True, 'numeric_feature_duplicates_disjoint': True})
    p.dump(root/'researcher-only/checks.json', checks)
    reproduction = None
    if reproduce:
        temporary = p.PAIR/'verification-temporary'/('reproduction-'+uuid.uuid4().hex[:8])
        temporary.parent.mkdir(exist_ok=True)
        subprocess.run([sys.executable, str(p.PAIR/'prepare.py'), '--output', str(temporary)], capture_output=True, text=True, check=True)
        assert json.loads((temporary/'researcher-only/BUILD.json').read_text()) == build
        for folder in ['public', 'private', 'ambig', 'A', 'B']:
            assert p.inventory(root/folder) == p.inventory(temporary/folder)
        assert p.sha(root/'run.mjs') == p.sha(temporary/'run.mjs')
        reproduction = {'ok': True, 'retained_temporary_build': str(temporary.relative_to(p.PAIR)),
            'public_private_prompts_cards_graders_adapter_and_BUILD_identical': True}
        p.dump(temporary.parent/(temporary.name+'-report.json'), reproduction)
    return {'ok': True, 'sources': sources, 'data_audit': audit, 'matched_conditions': True,
        'independent_examples': independent, 'invalid_submissions_rejected': rejected, 'source_binary_labels_and_feature_strings_unchanged': True,
        'numeric_equivalent_duplicates_controlled': True, 'no_original_test_labels_inferred': True,
        'reproduction': reproduction, 'historical_ambiguity_eligible': False, 'researcher_policy_intervention': True,
        'preparation': 'verified', 'runner': 'separate_report', 'consequences': 'separate_report', 'human_reviewed': False}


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
