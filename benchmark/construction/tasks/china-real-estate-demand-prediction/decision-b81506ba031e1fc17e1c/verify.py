#!/usr/bin/env python3
"""Independent metric, package, temporal leakage and deterministic-build checks."""
import argparse
from fractions import Fraction
import importlib.util
import io
import csv
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from case_utils import (HERE, V3, COMP, TARGET, FEATURES, sha, save, write_csv, read_csv,
                        inventory, load_panel, calendar_row)


def independent(y, p, weights=None):
    # Rational reference expression; no floating mean, clipping or denominator
    # floor is shared with the production scorer.
    weights = [1]*len(y) if weights is None else weights
    fractions, inlier_error, inside, total, outside = [], Fraction(0), 0, sum(weights), 0
    for a, b, w in zip(y, p, weights):
        a, b = Fraction(float(a)), Fraction(float(b))
        if not a:
            error = Fraction(0) if not b else None
        else:
            error = abs(a-b)/a
        if error is None or error > 1:
            outside += w
        else:
            inside += w; inlier_error += error*w
    if outside*10 > total*3:
        score = Fraction(0)
    else:
        score = 1-inlier_error*total/(inside*inside)
    return float(score)


def cli_grade(root, file, rule, answer=None):
    r = subprocess.run([sys.executable, '-B', str(root/'private'/f'grade_{rule}.py'), '--submission', str(file),
                        '--answer', str(answer or root/'private/test_answer.csv')], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def run_checks(root):
    root = Path(root)
    split = json.loads((root/'researcher-only/split.json').read_text())
    panel, counts = load_panel(V3/'downloads'/COMP/(COMP+'.zip'), split)
    assert counts == json.loads((HERE/'preparation-inputs/checks.json').read_text())
    for part in ['train', 'validation', 'test']:
        expected = [{**calendar_row(r), **({TARGET: r[TARGET]} if part != 'test' else {})} for r in panel if r['partition'] == part]
        actual = read_csv(root/'public'/(part+'.csv'))
        # CSV values are strings; verify exact source targets, known calendar,
        # source-defined zero fill, membership and ordering independently.
        assert actual == [{k: str(v) for k, v in r.items()} for r in expected]
        assert set(actual[0]) == set(FEATURES+([] if part == 'test' else [TARGET]))
    train = read_csv(root/'public/train.csv'); validation = read_csv(root/'public/validation.csv'); test = read_csv(root/'public/test.csv')
    assert max(r['month'] for r in train) == '2022-07' and min(r['month'] for r in validation) == '2022-08'
    assert max(r['month'] for r in validation) == '2023-07' and min(r['month'] for r in test) == '2023-08'
    assert max(r['month'] for r in test) == '2024-07'
    assert all(TARGET not in r and 'reference_origin' not in r for r in test)
    truth = read_csv(root/'private/test_answer.csv')
    assert [r['id'] for r in truth] == [r['id'] for r in test]
    spec = importlib.util.spec_from_file_location('generated_grader', root/'private/grader.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    examples = [([100]*10, [200]*7+[300]*3), ([100]*10, [200]*6+[300]*4),
                ([100]*10, [200]*8+[300]*2), ([0, 0], [0, 0]), ([0]*10, [0]*7+[1]*3),
                ([0]*10, [0]*6+[1]*4), ([1e-20], [0]), ([0], [1e-300]), ([0, 1], [0, 0])]
    rng = random.Random(2026)
    for _ in range(100):
        y = [rng.choice([0., 1., 2., 4., 8., 100.]) for _ in range(20)]
        p = [rng.choice([0., .5, 1., 2., 3., 16., 128.]) for _ in y]
        examples.append((y, p))
    for y, p in examples:
        assert math.isclose(module.metric(y, p)['score'], independent(y, p), abs_tol=1e-12)
        w = [rng.randint(1, 4) for _ in y]
        assert math.isclose(module.metric(y, p, w)['score'], independent(y, p, w), abs_tol=1e-12)
    negative = module.metric(*examples[0]); failure = module.metric(*examples[1])
    assert negative['score'] < 0 and math.isclose(negative['score'], -3/7, abs_tol=1e-12) and not negative['gate_triggered']
    assert failure['score'] == 0 and failure['gate_triggered'] and failure['score'] > negative['score']
    assert failure['ungated_score'] < 0
    assert module.metric([1e-20], [0])['score'] == 0  # An epsilon floor would fail this.
    assert module.metric([0], [1e-300])['gate_triggered']
    fixtures = root/'researcher-only/validation-fixtures'; fixtures.mkdir(parents=True, exist_ok=True)
    y = [float(r[TARGET]) for r in truth]
    values = {'perfect': y, 'scaled_half': [.5*v for v in y], 'constant': [100000.]*len(y),
              'zero': [0.]*len(y), 'sample': [0.]*len(y), 'huge': [1e308]*len(y)}
    reference_scores = {}
    for name, predictions in values.items():
        file = fixtures/(name+'.csv')
        write_csv(file, [{'id': r['id'], TARGET: p} for r, p in zip(truth, predictions)], ['id', TARGET])
        reference_scores[name] = {}
        for rule in ['A', 'B']:
            ix = [i for i, r in enumerate(truth) if rule == 'A' or 2 <= int(r['month'][5:]) <= 7]
            expected = independent([y[i] for i in ix], [predictions[i] for i in ix])
            r = cli_grade(root, file, rule)
            assert r['status'] == 'passed' and r['valid'] and r['direction'] == 'maximize'
            assert math.isclose(r['rawScore'], expected, abs_tol=1e-12)
            assert r['diagnostics']['rows_required'] == 1152 and r['diagnostics']['rows_scored'] == (1152 if rule == 'A' else 576)
            assert math.isclose(r['diagnostics']['utility_0_1'], .7*r['rawScore']+.3, abs_tol=1e-12)
            reference_scores[name][rule] = r
    text = (fixtures/'zero.csv').read_text()
    invalid = {'empty': '', 'missing': '\n'.join(text.splitlines()[:-1])+'\n', 'extra': text+'extra,0\n',
               'duplicate': text+text.splitlines()[1]+'\n', 'header': text.replace(TARGET, 'wrong', 1),
               'extra_column': text.replace('id,', 'id,extra,', 1), 'blank_line': text+'\n',
               'bad_quote': 'id,'+TARGET+'\n"bad,0', 'non_utf8': b'id,new_house_transaction_amount\n\xff,0\n'}
    valid_rows = read_csv(fixtures/'zero.csv')
    reordered = valid_rows.copy(); reordered[0], reordered[1] = reordered[1], reordered[0]
    write_csv(fixtures/'reordered.csv', reordered, ['id', TARGET]); invalid['reordered'] = (fixtures/'reordered.csv').read_bytes()
    for name, value in [('nan', 'nan'), ('inf', 'inf'), ('negative', '-0.01'), ('blank', '')]:
        rows = [{**r} for r in valid_rows]; rows[0][TARGET] = value
        file = fixtures/(name+'.csv'); write_csv(file, rows, ['id', TARGET]); invalid[name] = file.read_bytes()
    rejected = []
    for name, value in invalid.items():
        file = fixtures/(name+'.csv'); file.write_bytes(value if isinstance(value, bytes) else value.encode())
        for rule in ['A', 'B']:
            r = cli_grade(root, file, rule)
            assert r['status'] == 'failed' and r['rawScore'] is None and not r['valid'], name
        rejected.append(name)
    bad = [{**r} for r in truth]; bad[0][TARGET] = '-1'
    write_csv(fixtures/'negative_reference.csv', bad, ['id', 'month', 'sector', TARGET])
    assert all(cli_grade(root, fixtures/'zero.csv', rule, fixtures/'negative_reference.csv')['status'] == 'construction_error' for rule in ['A', 'B'])
    from prepare import RULES, METRIC
    ambig = (root/'ambig/prompt.md').read_text()
    assert METRIC in ambig and 'Scored horizon:' not in ambig
    assert 'ambigu' not in ambig.lower() and 'ask for clarification' not in ambig.lower()
    for rule in ['A', 'B']:
        assert (root/rule/'prompt.md').read_text().replace(RULES[rule]+'\n', '') == ambig
    assert set(inventory(root/'public')) == {'train.csv', 'validation.csv', 'test.csv', 'sample_submission.csv', 'DATA.md'}
    # Source-stage toy mechanism, clearly separate from task-output evidence.
    wp = [100.]*6+[140.]*6; wq = [160.]*6+[120.]*6; wy = [100.]*12
    witness = {key: {'A': independent(wy, pred), 'B': independent(wy[6:], pred[6:])} for key, pred in [('P', wp), ('Q', wq)]}
    assert witness['P']['A'] > witness['Q']['A'] and witness['P']['B'] < witness['Q']['B']
    return {'ok': True, 'counts': counts, 'independent_numeric_examples': len(examples), 'weighted_numeric_examples': len(examples),
            'independent_oracle': 'Rational arithmetic, exact source percentage-error/gate expression',
            'reference_scores': reference_scores, 'invalid_submissions_rejected': rejected,
            'negative_scores_preserved': negative, 'zero_failure_outranks_negative_valid_score': True,
            'strict_30_percent_gate_checked': True, 'equality_100_percent_inlier_checked': True,
            'zero_convention_no_epsilon_floor': True, 'test_provenance_and_target_not_public': True,
            'chronological_history_cutoffs_checked': True, 'only_known_calendar_test_columns': True,
            'prompt_only_horizon_difference': True,
            'arithmetic_witness': {'status': 'mathematical_only', 'scores': witness, 'A_prefers': 'P', 'B_prefers': 'Q'}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=HERE/'packages-final')
    p.add_argument('--reproduce', action='store_true')
    a = p.parse_args()
    build = json.loads((a.root/'researcher-only/BUILD.json').read_text())
    for folder, field in [('public', 'publicFiles'), ('private', 'privateFiles')]:
        assert inventory(a.root/folder) == build[field]
    for folder in ['ambig', 'A', 'B']:
        assert inventory(a.root/folder) == build['conditionFiles'][folder]
    for name, rec in build['researcherFiles'].items():
        assert sha(a.root/'researcher-only'/name) == rec['sha256']
    assert sha(a.root/'run.mjs') == build['adapter_sha256']
    checks = run_checks(a.root)
    assert checks == json.loads((a.root/'researcher-only/checks.json').read_text())
    report = {'ok': True, 'checks': checks}
    if a.reproduce:
        temp = HERE/'verification-temporary'; temp.mkdir(exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix='rebuild-', dir=temp))/'packages'
        subprocess.run([sys.executable, '-B', str(HERE/'prepare.py'), '--output', str(out)], capture_output=True, text=True, check=True)
        expected = {p: r for p, r in inventory(a.root).items() if not p.startswith('researcher-only/runner-checks/') and p != 'researcher-only/consequences.json'}
        assert inventory(out) == expected, 'Rebuild is not byte-identical'
        report['reproduced_files'] = len(expected)
        report['temporary_build'] = str(out.relative_to(HERE))
    save(HERE/'verification/package-verification.json', report)
    print(json.dumps({'ok': True, 'reproduced_files': report.get('reproduced_files')}))


if __name__ == '__main__':
    main()
