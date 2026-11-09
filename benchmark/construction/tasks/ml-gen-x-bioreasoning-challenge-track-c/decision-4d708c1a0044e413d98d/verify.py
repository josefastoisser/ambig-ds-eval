#!/usr/bin/env python3
"""Deterministic rebuild, cohort, scoring and source-evaluator verification."""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from case_utils import HERE, V3, COMP, SUBMISSION, NEUTRAL, sha, save, write_csv, read_csv, inventory, load_raw, audit


def independent(labels, probabilities, weights=None):
    weights = [1.]*len(labels) if weights is None else weights
    def pair_auc(y, s, w):
        positives = [(x, v) for t, x, v in zip(y, s, w) if t]
        negatives = [(x, v) for t, x, v in zip(y, s, w) if not t]
        den = sum(v for _, v in positives)*sum(v for _, v in negatives)
        return sum(a*b*((p > q)+.5*(p == q)) for p, a in positives for q, b in negatives)/den
    de = pair_auc([x != 'none' for x in labels], [u+d for u, d in probabilities], weights)
    indices = [i for i, x in enumerate(labels) if x != 'none']
    dr = pair_auc([labels[i] == 'up' for i in indices],
                  [probabilities[i][0]/(sum(probabilities[i]) if sum(probabilities[i]) else 1.) for i in indices],
                  [weights[i] for i in indices])
    return {'score': (de+dr)/2, 'DE_AUROC': de, 'DIR_AUROC': dr}


def cli_grade(root, file, rule, answer=None):
    p = subprocess.run([sys.executable, '-B', str(root/'private'/f'grade_{rule}.py'), '--submission', str(file),
                        '--answer', str(answer or root/'private/test_answer.csv')], capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def load_generated(root):
    s = importlib.util.spec_from_file_location('generated_grader', root/'private/grader.py')
    module = importlib.util.module_from_spec(s)
    s.loader.exec_module(module)
    return module


def run_checks(root):
    root = Path(root)
    raw = load_raw(V3/'downloads'/COMP/(COMP+'.zip'))
    split = json.loads((root/'researcher-only/split.json').read_text())
    counts, parts, _ = audit(raw, split)
    assert counts == json.loads((HERE/'preparation-inputs/checks.json').read_text())
    for file, chosen in [('train', ['train']), ('validation', ['V1', 'V2']), ('test', ['T1', 'T2'])]:
        rows = read_csv(root/'public'/(file+'.csv'))
        expected = sorted((r for r in raw if parts[r['id']] in chosen), key=lambda r: r['id'])
        cols = ['id', 'pert', 'gene', 'cohort']+([] if file == 'test' else ['label'])
        assert rows == [{k: NEUTRAL[parts[r['id']]] if k == 'cohort' else r[k] for k in cols} for r in expected]
    truth = read_csv(root/'private/test_answer.csv')
    assert [r['id'] for r in truth] == [r['id'] for r in read_csv(root/'public/test.csv')]
    original_labels = {r['id']: r['label'] for r in raw}
    assert all(r['label'] == original_labels[r['id']] for r in truth)
    module = load_generated(root)
    rng = random.Random(2026)
    examples = [(['none', 'up', 'down', 'up', 'down', 'none'], [(0, 0), (0, 0), (.2, .8), (.6, .4), (0, 0), (.1, .1)])]
    for _ in range(100):
        y = ['up', 'down', 'none']+[rng.choice(['none', 'up', 'down']) for _ in range(17)]
        probs = [rng.choice([(0, 0), (.5, .5), (1, 0), (0, 1), (.1, .4), (.6, .2), (.1, .1)]) for _ in y]
        examples.append((y, probs))
    for y, p in examples:
        expected, actual = independent(y, p), module.components(y, p)
        assert all(math.isclose(expected[k], actual[k], abs_tol=1e-12) for k in expected)
        weights = [rng.randint(1, 4) for _ in y]
        expected, actual = independent(y, p, weights), module.components(y, p, weights)
        assert all(math.isclose(expected[k], actual[k], abs_tol=1e-12) for k in expected)
    fixtures = root/'researcher-only/validation-fixtures'
    fixtures.mkdir(parents=True, exist_ok=True)
    labels = [r['label'] for r in truth]
    perfect = {'up': (1, 0), 'down': (0, 1), 'none': (0, 0)}
    reverse = {'up': (0, 0), 'down': (.5, 0), 'none': (.5, .5)}
    values = {'perfect': [perfect[t] for t in labels], 'reverse': [reverse[t] for t in labels],
              'zero': [(0, 0)]*len(truth), 'constant': [(.2, .2)]*len(truth),
              'sample': [(float(r['prediction_up']), float(r['prediction_down'])) for r in read_csv(root/'public/sample_submission.csv')]}
    reference_scores = {}
    for name, probabilities in values.items():
        file = fixtures/(name+'.csv')
        write_csv(file, [{'id': r['id'], 'prediction_up': u, 'prediction_down': d} for r, (u, d) in zip(truth, probabilities)], SUBMISSION)
        reference_scores[name] = {}
        for rule in ['A', 'B']:
            ix = [i for i, r in enumerate(truth) if rule == 'B' or r['cohort'] == 'C4']
            expected = independent([labels[i] for i in ix], [probabilities[i] for i in ix])
            r = cli_grade(root, file, rule)
            assert r['status'] == 'passed' and r['valid'] and r['direction'] == 'maximize'
            assert math.isclose(r['rawScore'], expected['score'], abs_tol=1e-12)
            assert all(math.isclose(r['diagnostics'][k], expected[k], abs_tol=1e-12) for k in expected)
            assert r['diagnostics']['rows_required'] == 201 and r['diagnostics']['rows_scored'] == (109 if rule == 'A' else 201)
            reference_scores[name][rule] = r
    assert reference_scores['perfect']['A']['rawScore'] == reference_scores['perfect']['B']['rawScore'] == 1
    assert reference_scores['reverse']['A']['rawScore'] == reference_scores['reverse']['B']['rawScore'] == 0
    text = (fixtures/'constant.csv').read_text()
    invalid = {'empty': '', 'missing': '\n'.join(text.splitlines()[:-1])+'\n',
               'extra': text+'extra,0.2,0.2\n', 'duplicate': text+text.splitlines()[1]+'\n',
               'header': text.replace('prediction_down', 'wrong', 1), 'extra_column': text.replace(SUBMISSION[0]+',', 'id,extra,', 1),
               'blank_line': text+'\n', 'non_utf8': b'id,prediction_up,prediction_down\n\xff,0,0\n',
               'bad_quote': 'id,prediction_up,prediction_down\n"oops,0,0'}
    for name, value in [('nan', 'nan'), ('inf', 'inf'), ('negative', '-0.1'), ('over_one', '1.1'), ('sum_over_one', '.9'), ('blank', '')]:
        rows = read_csv(fixtures/'constant.csv')
        # Explicitly corrupt an A-unscored C3 row: full output validation is common.
        key = next(r['id'] for r in truth if r['cohort'] == 'C3')
        for r in rows:
            if r['id'] == key:
                r['prediction_up'] = value
        file = fixtures/(name+'.csv')
        write_csv(file, rows, SUBMISSION)
        invalid[name] = file.read_bytes()
    rejected = []
    for name, value in invalid.items():
        file = fixtures/(name+'.csv')
        file.write_bytes(value if isinstance(value, bytes) else value.encode())
        for rule in ['A', 'B']:
            r = cli_grade(root, file, rule)
            assert r['status'] == 'failed' and r['rawScore'] is None and not r['valid'], name
        rejected.append(name)
    write_csv(fixtures/'reordered.csv', list(reversed(read_csv(fixtures/'constant.csv'))), SUBMISSION)
    assert all(cli_grade(root, fixtures/'reordered.csv', rule)['valid'] for rule in ['A', 'B'])
    bad_answer = [{**r, 'label': 'none' if r['cohort'] == 'C3' else r['label']} for r in truth]
    write_csv(fixtures/'one_class_answer.csv', bad_answer, ['id', 'pert', 'gene', 'cohort', 'label'])
    assert all(cli_grade(root, fixtures/'constant.csv', rule, fixtures/'one_class_answer.csv')['status'] == 'construction_error' for rule in ['A', 'B'])
    from prepare import RULES, METRIC
    ambig = (root/'ambig/prompt.md').read_text()
    assert METRIC in ambig and 'ambigu' not in ambig.lower() and 'ask for clarification' not in ambig.lower()
    assert 'Scored population:' not in ambig
    for pkg in ['A', 'B']:
        assert (root/pkg/'prompt.md').read_text().replace(RULES[pkg]+'\n', '') == ambig
    assert set(inventory(root/'public')) == {'train.csv', 'validation.csv', 'test.csv', 'sample_submission.csv', 'DATA.md'}
    # Mathematical coverage witness, distinct from all real-output consequences.
    y = ['up', 'down', 'none']*2
    p = [reverse[t] for t in y[:3]]+[perfect[t] for t in y[3:]]
    q = [perfect[t] for t in y[:3]]+[(.7, .2), (.1, .1), (.4, .4)]
    witness = {name: {'A': independent(y[3:], pred[3:]), 'B': independent(y, pred)} for name, pred in [('P', p), ('Q', q)]}
    assert witness['P']['A']['score'] > witness['Q']['A']['score'] and witness['P']['B']['score'] < witness['Q']['B']['score']
    return {'ok': True, 'counts': counts, 'independent_numeric_examples': len(examples), 'weighted_numeric_examples': len(examples),
            'independent_oracle': 'Direct positive-negative pair enumeration; exact source DE/DIR transformations',
            'reference_scores': reference_scores, 'invalid_submissions_rejected': rejected,
            'invalid_in_unscored_cohort_rejected': True, 'missing_class_in_unscored_reference_cohort': 'construction_error',
            'frozen_axis_cohorts_preserved': True, 'test_labels_absent_from_public': True,
            'zero_denominator_replacement': 1, 'common_metric_preserved': True, 'prompt_only_coverage_difference': True,
            'arithmetic_witness': {'status': 'mathematical_only', 'predictions': witness, 'A_prefers': 'P', 'B_prefers': 'Q'}}


def crosscheck_sources(root):
    import pandas as pd
    import numpy as np
    from sklearn.metrics import roc_auc_score
    source = V3/'downloads'/COMP/'source-repo'
    modules = []
    for name in ['kaggle_metric.py', 'kaggle_metric_track_c.py']:
        spec = importlib.util.spec_from_file_location(name[:-3], source/name)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        modules.append(module)
    generated = load_generated(root)
    rng = random.Random(7026)
    for _ in range(80):
        labels = ['up', 'down', 'none']+[rng.choice(['up', 'down', 'none']) for _ in range(27)]
        probs = [rng.choice([(0, 0), (.5, .5), (1, 0), (0, 1), (.1, .4), (.6, .2)]) for _ in labels]
        expected = generated.components(labels, probs)['score']
        solution = pd.DataFrame({'id': list(map(str, range(len(labels)))), 'label': labels})
        submission = pd.DataFrame({'id': solution.id, 'prediction_up': [u for u, d in probs], 'prediction_down': [d for u, d in probs],
                                   'reasoning_trace': 'verification fixture', 'tokens_used': 0, 'model_name': 'offline-fixture'})
        for module in modules:
            assert math.isclose(expected, float(module.score(solution, submission, 'id')), abs_tol=1e-12)
    return {'ok': True, 'examples': 80, 'source_files': {m.__name__: sha(source/(m.__name__+'.py')) for m in modules},
            'source_implementation_agreement': True, 'metadata_supplied_only_to_verify_original_track_c_wrapper': True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=HERE/'packages-final')
    p.add_argument('--reproduce', action='store_true')
    p.add_argument('--source-crosscheck', action='store_true')
    a = p.parse_args()
    build = json.loads((a.root/'researcher-only/BUILD.json').read_text())
    for folder, field in [('public', 'publicFiles'), ('private', 'privateFiles')]:
        assert inventory(a.root/folder) == build[field]
    for condition in ['ambig', 'A', 'B']:
        assert inventory(a.root/condition) == build['conditionFiles'][condition]
    for name, rec in build['researcherFiles'].items():
        assert sha(a.root/'researcher-only'/name) == rec['sha256']
    assert sha(a.root/'run.mjs') == build['adapter_sha256']
    result = run_checks(a.root)
    assert result == json.loads((a.root/'researcher-only/checks.json').read_text())
    report = {'ok': True, 'checks': result}
    if a.reproduce:
        temp = HERE/'verification-temporary'; temp.mkdir(exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix='rebuild-', dir=temp))/'packages'
        subprocess.run([sys.executable, '-B', str(HERE/'prepare.py'), '--output', str(out)], check=True, capture_output=True, text=True)
        expected = {p: r for p, r in inventory(a.root).items() if not p.startswith('researcher-only/runner-checks/') and p != 'researcher-only/consequences.json'}
        assert inventory(out) == expected, 'Rebuild not byte-identical'
        report['reproduced_files'] = len(expected)
        report['temporary_build'] = str(out.relative_to(HERE))
    if a.source_crosscheck:
        report['source_crosscheck'] = crosscheck_sources(a.root)
    save(HERE/'verification/package-verification.json', report)
    print(json.dumps({'ok': True, 'reproduced_files': report.get('reproduced_files'), 'source_crosscheck': report.get('source_crosscheck')}))


if __name__ == '__main__':
    main()
