#!/usr/bin/env python3
"""Independent formula, source, matching, invalid-output and rebuild checks."""
import argparse
import csv
import io
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
sys.dont_write_bytecode = True
import prepare as p
from grader import grade, score, table


def verify(root, reproduce=False):
    source = p.verify_sources()
    build = json.loads((root/'researcher-only/BUILD.json').read_text())
    for directory, expected in [('public', build['publicFiles']), ('private', build['privateFiles'])]+[(s, build['conditionFiles'][s]) for s in ['ambig', 'A', 'B']]:
        p.require(p.inventory(root/directory) == expected, 'Changed package: '+directory)
    for name, expected in build['researcher_core_files'].items():
        p.require(p.sha(root/'researcher-only'/name) == expected, 'Changed core researcher file: '+name)
    p.require(p.sha(root/'run.mjs') == build['adapter_sha256'], 'Changed adapter')
    p.require(build['construction_materials'] == json.loads((p.PAIR/'construction.lock.json').read_text())['materials'], 'Changed construction')
    common = p.common_prompt()
    p.require((root/'ambig/prompt.md').read_text() == common, 'Ambiguous prompt mismatch')
    p.require(p.OMITTED not in common and 'macro F1' not in common and 'micro F1' not in common, 'Averaging leaked into common prompt')
    for rule in ['A', 'B']:
        p.require((root/rule/'prompt.md').read_text() == common+'\n'+p.RULES[rule]+'\n', 'Conditions unmatched')
        card = (root/'private'/f'answerer_{rule}.md').read_text()
        p.require(p.RULES[rule] in card and p.RULES['B' if rule == 'A' else 'A'] not in card, 'Wrong card')
        p.require(not any(s in card for s in ['427434', 'Lucas Morin', 'test_answer.csv', 'splits.json', 'class_weight', 'RandomForest', 'LogisticRegression']), 'Answerer leak')
    features, train, heldout, membership, audit = p.load_data()
    p.require(p.read_csv((root/'public/train.csv').read_bytes()) == (['id', 'Status']+features, train), 'Source training altered')
    actual = p.read_csv((root/'public/test.csv').read_bytes())
    expected = (['id']+features, [{c: r[c] for c in ['id']+features} for r in heldout])
    p.require(actual == expected and 'Status' not in actual[0], 'Source test altered/leaked')
    answer = table(root/'private/test_answer.csv', True)
    p.require(answer == {r['id']: int(r['Status']) for r in heldout}, 'Labels altered')
    p.require(json.loads((root/'researcher-only/splits.json').read_text()) == membership, 'Membership altered')
    sets = {s: {r['feature_group_sha256'] for r in membership if r['split'] == s} for s in ['train', 'heldout']}
    p.require(not sets['train'] & sets['heldout'], 'Feature duplicates cross split')
    p.require((root/'public/submission.csv').read_bytes() == (root/'public/sample_submission.csv').read_bytes(), 'Template aliases differ')
    # Independent implementation: sklearn uses its own confusion counting and F1 aggregation.
    import sklearn
    from sklearn.metrics import f1_score
    rng = random.Random(2026)
    examples = 0
    for n in [1, 2, 10, 100]:
        for _ in range(30):
            yy = [rng.randrange(2) for _ in range(n)]
            pp = [rng.choice([0., .2, math.nextafter(.5, 0), .5, .8, 1.]) for _ in yy]
            labels = [int(q >= .5) for q in pp]
            for rule, average in [('A', 'macro'), ('B', 'micro')]:
                expected = f1_score(yy, labels, labels=[0, 1], average=average, zero_division=0)
                p.require(abs(score(yy, pp, rule)-expected) < 1e-14, 'Independent F1 mismatch')
            p.require(score(yy, pp, 'B') == sum(a == b for a, b in zip(yy, labels))/n, 'Micro/accuracy identity')
            examples += 1
    p.require(score([0], [0], 'A') == .5 and score([1], [1], 'A') == .5, 'Absent-class macro convention')
    p.require(score([0, 1], [math.nextafter(.5, 0), .5], 'A') == 1, 'Threshold boundary')
    y = [0]*8+[1]*2
    pa, pb = [0]*10, [0]*5+[1]*5
    toy = {'kind': 'analytic_unit_fixture_only_not_dataset_labels_or_empirical_outputs',
           'P': {r: score(y, pa, r) for r in ['A', 'B']}, 'Q': {r: score(y, pb, r) for r in ['A', 'B']}}
    p.require(toy['P']['A'] < toy['Q']['A'] and toy['P']['B'] > toy['Q']['B'], 'Toy witness mismatch')
    p.dump(root/'researcher-only/mathematical-witness.json', toy)
    fixture = root/'researcher-only/validation-fixtures'
    original = (root/'public/sample_submission.csv').read_text()
    rows = list(csv.reader(io.StringIO(original)))
    invalid = {'wrong_header': original.replace('Status', 'wrong', 1), 'missing_row': '\n'.join(original.splitlines()[:-1])+'\n',
               'duplicate_id': original+','.join(rows[1])+'\n', 'extra_id': original+'extra,0.5\n',
               'empty': 'id,Status\n', 'malformed': 'id,Status\nx,0.5,extra\n',
               'padded_id': original.replace(rows[1][0]+',', ' '+rows[1][0]+',', 1),
               'empty_id': original.replace(rows[1][0]+',', ',', 1)}
    for name, value in [('nan', 'nan'), ('infinite', 'inf'), ('below_zero', '-.01'), ('above_one', '1.01'), ('nonnumeric', 'x'), ('blank', '')]:
        rr = [r[:] for r in rows]
        rr[1][1] = value
        invalid[name] = '\n'.join(','.join(r) for r in rr)+'\n'
    for name, text in invalid.items():
        folder = fixture/name
        folder.mkdir(parents=True, exist_ok=True)
        (folder/'bad.csv').write_text(text)
    (fixture/'invalid_utf8').mkdir(parents=True, exist_ok=True)
    (fixture/'invalid_utf8/bad.csv').write_bytes(b'id,Status\n\xff,.5\n')
    names = sorted([*invalid, 'invalid_utf8'])
    for name in names:
        for rule in ['A', 'B']:
            r = grade(root/'private/test_answer.csv', fixture/name/'bad.csv', rule)
            p.require(r['status'] == 'failed' and r['rawScore'] is None, 'Invalid output scored')
    p.write_csv(fixture/'reordered-perfect.csv', ['id', 'Status'], [{'id': k, 'Status': answer[k]} for k in reversed(answer)])
    for rule in ['A', 'B']:
        p.require(grade(root/'private/test_answer.csv', fixture/'reordered-perfect.csv', rule)['rawScore'] == 1, 'ID alignment failed')
        cmd = [sys.executable, str(root/'private'/f'grade_{rule}.py'), '--answer', str(root/'private/test_answer.csv'), '--submission', str(root/'public/sample_submission.csv')]
        r = subprocess.run(cmd, capture_output=True, text=True, check=True)
        p.require(json.loads(r.stdout) == grade(root/'private/test_answer.csv', root/'public/sample_submission.csv', rule), 'Generated entry point differs')
    # Existing real labels drive scorer probes; no artificial labels enter packages.
    sample = {r: grade(root/'private/test_answer.csv', root/'public/sample_submission.csv', r) for r in ['A', 'B']}
    prevalence = sum(answer.values())/len(answer)
    p.require(abs(sample['A']['rawScore']-prevalence/(1+prevalence)) < 1e-14 and sample['B']['rawScore'] == prevalence, 'All-one template reference mismatch')
    checkfile = root/'researcher-only/checks.json'
    checks = json.loads(checkfile.read_text())
    checks.update({'ok': True, 'independent_sklearn_examples': examples, 'sklearn_version': sklearn.__version__,
                   'absent_class_zero_division': True, 'id_alignment': True, 'invalid_submissions_rejected': names,
                   'reference_scores': {'sample': sample}, 'source_labels_unchanged': True, 'feature_groups_disjoint': True})
    p.dump(checkfile, checks)
    reproduction = None
    if reproduce:
        tempbase = p.PAIR/'verification-temporary'
        tempbase.mkdir(exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix='reproduction-', dir=tempbase))
        buildroot = temporary/'build'
        subprocess.run([sys.executable, str(p.PAIR/'prepare.py'), '--output', str(buildroot)], check=True, capture_output=True, text=True)
        other = json.loads((buildroot/'researcher-only/BUILD.json').read_text())
        p.require(build == other, 'Reproduction BUILD mismatch')
        for name in ['public', 'private', 'ambig', 'A', 'B']:
            p.require(p.inventory(buildroot/name) == p.inventory(root/name), 'Reproduction mismatch: '+name)
        p.require(p.sha(buildroot/'run.mjs') == p.sha(root/'run.mjs'), 'Adapter reproduction mismatch')
        reproduction = {'ok': True, 'same_build_manifest': True, 'same_public_private_prompts_graders_adapter': True,
                        'temporary_build': temporary.relative_to(p.PAIR).as_posix()}
        # Persist the successful comparison before optional cleanup.
        p.dump(temporary/'REPRODUCTION.json', reproduction)
        try:
            shutil.rmtree(temporary)
            reproduction['temporary_build_removed'] = True
        except OSError as error:
            reproduction.update({'temporary_build_removed': False, 'cleanup_error': str(error),
                                 'note': 'Reproduction comparison passed; temporary residue retained because cleanup was denied.'})
    return {'ok': True, 'source_verification': source, 'data': audit, 'matched_packages': True,
            'independent_sklearn_examples': examples, 'invalid_submissions': names, 'reproduction': reproduction,
            'preparation': 'verified', 'runner': 'reported_separately', 'consequence_validation': 'reported_separately', 'human_reviewed': False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=p.PAIR/'packages-final')
    parser.add_argument('--reproduce', action='store_true')
    parser.add_argument('--report', type=Path, default=p.PAIR/'verification/preparation.json')
    a = parser.parse_args()
    p.require(a.report.resolve().is_relative_to(p.PAIR.parent), 'Report outside competition')
    p.require(not a.report.exists(), 'Refusing existing report')
    r = verify(a.root.resolve(), a.reproduce)
    a.report.parent.mkdir(parents=True, exist_ok=True)
    p.dump(a.report, r)
    print(json.dumps({'ok': True, 'report': str(a.report), 'reproduction': r['reproduction']}))


if __name__ == '__main__':
    main()
