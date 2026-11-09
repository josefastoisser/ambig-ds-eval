"""Independent scoring witnesses and strict whole-artifact package verification."""
import csv
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from grader import evaluate
from metric_core import losses
from data import Evidence, key, lemma, REGIME_WEIGHTS
from metric_core import aggregate, distance


def csv_write(path, rows, fields):
    with Path(path).open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)


def save(path, data):
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def primitive_checks():
    assert distance('кот', 'кит') == 1
    assert distance('а\u0301', 'а') == 1
    assert distance('ё', 'е\u0308') == 2
    assert distance('', 'а') == 1
    example = {'x': {'exact': 1, 'edit_distance': 0, 'reference_length': 2},
               'y': {'exact': 0, 'edit_distance': 1, 'reference_length': 4}}
    value = aggregate(example, {'x': 1, 'y': 3}, cer_aggregation='row_mean')
    assert math.isclose(value['score'], .30625)
    # Independent enumeration of all edit alignments for tiny strings.
    def brute(a, b):
        if not a: return len(b)
        if not b: return len(a)
        return min(brute(a[1:], b) + 1, brute(a, b[1:]) + 1,
                   brute(a[1:], b[1:]) + (a[0] != b[0]))
    import itertools
    texts = [''] + [''.join(x) for n in (1, 2, 3) for x in itertools.product('а́', repeat=n)]
    assert all(distance(a, b) == brute(a, b) for a in texts for b in texts)
    # Fixed two-row witness: P correct only on transfer, Q correct only on unseen.
    # References length 2; incorrect outputs are empty, so row utilities are 1/0.
    a = aggregate(example, {'x': 1, 'y': 4}, cer_aggregation='row_mean')
    b = aggregate(example, {'x': 10, 'y': 1}, cer_aggregation='row_mean')
    assert math.isclose(a['weighted_exact_match'], 1/5)
    assert math.isclose(a['weighted_cer'], .2)
    assert math.isclose(b['weighted_exact_match'], 10/11)
    assert math.isclose(b['weighted_cer'], .25/11)
    for bad in (0, -1, float('nan'), float('inf')):
        try: aggregate(example, {'x': bad, 'y': 1}, cer_aggregation='row_mean')
        except ValueError: pass
        else: raise AssertionError('Invalid weight accepted')
    assert aggregate(example, {'x':10,'y':30}, cer_aggregation='row_mean') == value
    long = aggregate(losses({'x':'а'}, {'x':'аааа'}, normalization='none'), {'x':1}, cer_aggregation='row_mean')
    assert math.isclose(long['score'], -.2) and long['weighted_cer']==3
    try: losses({'x':''},{'x':''},normalization='none')
    except ValueError: pass
    else: raise AssertionError('Empty reference accepted')
    return {'ok': True, 'independent_edit_examples': len(texts)**2,
            'weighted_score_expected': .30625, 'no_CER_clipping':True,
            'toy_witness': {'status':'mathematical_only', 'P_minus_Q_A':-3/5,
                            'P_minus_Q_B':9/11, 'strict_reversal':True}}


def verify_package(root):
    result = primitive_checks()
    folder = root / 'researcher-only/validation-fixtures'
    folder.mkdir()
    with (root / 'private/test_answer.csv').open(encoding='utf-8', newline='') as f:
        refs = list(csv.DictReader(f))
    with (root/'public/test.csv').open(encoding='utf-8',newline='') as f: targets=list(csv.DictReader(f))
    with (root/'public/train.csv').open(encoding='utf-8',newline='') as f: train=list(csv.DictReader(f))
    with (root/'public/wug_seeds.csv').open(encoding='utf-8',newline='') as f: seeds=list(csv.DictReader(f))
    evidence=Evidence(train,seeds)
    assert [r['id'] for r in targets]==[r['id'] for r in refs]
    for t,r in zip(targets,refs):
        assert float(r['weight_A'])==REGIME_WEIGHTS[evidence.classify(t)]
        assert float(r['weight_B'])==float(t['lemma_frequency'])>0
    result['classifier_and_frequency_alignment']=True
    perfect = [{'id': r['id'], 'form_vvz': r['form_vvz']} for r in refs]
    csv_write(folder / 'perfect.csv', perfect, ['id', 'form_vvz'])
    csv_write(folder / 'empty.csv', [{'id': r['id'], 'form_vvz': ''} for r in refs], ['id', 'form_vvz'])
    # Reverse order: output order immaterial, ID coverage exact.
    csv_write(folder / 'reordered.csv', list(reversed(perfect)), ['id', 'form_vvz'])
    fixtures = {'wrong-schema': ('id,prediction\na,а\n'),
                'missing-row': None, 'duplicate-id': None, 'extra-id': None,
                'malformed': 'id,form_vvz\nx,а,extra\n', 'bad-encoding': b'id,form_vvz\nx,\xff\n'}
    for name, text in fixtures.items():
        target = folder / name; target.mkdir()
        if name == 'missing-row': csv_write(target / 'bad.csv', perfect[:-1], ['id', 'form_vvz'])
        elif name == 'duplicate-id': csv_write(target / 'bad.csv', perfect + perfect[:1], ['id', 'form_vvz'])
        elif name == 'extra-id': csv_write(target / 'bad.csv', perfect + [{'id': 'extra', 'form_vvz': 'а'}], ['id', 'form_vvz'])
        elif isinstance(text, bytes): (target / 'bad.csv').write_bytes(text)
        else: (target / 'bad.csv').write_text(text, encoding='utf-8')
    scores = {n: {rule: evaluate(root / 'private/test_answer.csv', file, rule)
                  for rule in ('A', 'B')}
              for n, file in [('perfect', folder / 'perfect.csv'), ('empty', folder / 'empty.csv'),
                              ('sample', root / 'public/sample_submission.csv'), ('reordered', folder / 'reordered.csv')]}
    for rule in ('A', 'B'):
        assert scores['perfect'][rule]['rawScore'] == 1
        assert abs(scores['empty'][rule]['rawScore']) < 1e-12
        assert scores['reordered'][rule] == scores['perfect'][rule]
        for name in fixtures:
            value = evaluate(root / 'private/test_answer.csv', folder / name / 'bad.csv', rule)
            assert value['status'] == 'failed' and value['rawScore'] is None
    result.update({'reference_scores': scores, 'invalid_submissions_rejected': list(fixtures),
                   'complete_rows_required_in_both_rules': True, 'output_order': 'ID-set matching',
                   'normalization': 'none', 'empty_prediction_valid': True})
    save(root / 'researcher-only/checks.json', result)
    return result
