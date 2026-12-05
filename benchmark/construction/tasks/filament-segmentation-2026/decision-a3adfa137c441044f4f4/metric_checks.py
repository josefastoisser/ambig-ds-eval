"""Independent set/assignment arithmetic and mathematical fixtures, not labels."""
import csv
from contextlib import nullcontext
from fractions import Fraction
import itertools
import json
from pathlib import Path
import random
import tempfile
from grader import N, grade, pq, match_pairs, components_4, evaluate_image
from mask_codec import runs_to_rle, compress_counts


def runs(bits):
    result = []
    for pixel in sorted(bits):
        if result and result[-1][1] == pixel:
            result[-1] = (result[-1][0], pixel + 1)
        else:
            result.append((pixel, pixel + 1))
    return result


def instance(bits, rid='r'):
    return {'reference_id': rid, 'segmentation_rle': runs_to_rle(runs(bits))}


def prediction(bits, identifier='obs_p'):
    return {'id': identifier, 'runs': runs(bits)}


def assignment_oracle(weights):
    nr, nc = len(weights), len(weights[0])
    results = []
    for partners in itertools.product([*range(nc), None], repeat=nr):
        used = [j for j in partners if j is not None]
        if len(used) != len(set(used)) or any(j is not None and weights[i][j] <= 0 for i, j in enumerate(partners)):
            continue
        value = sum((weights[i][j] for i, j in enumerate(partners) if j is not None), Fraction(0))
        key = tuple(nc if j is None else j for j in partners)
        results.append((value, key, partners))
    maximum = max(r[0] for r in results)
    chosen = min((r for r in results if r[0] == maximum), key=lambda r: r[1])[2]
    return [(i, j) for i, j in enumerate(chosen) if j is not None]


def flood_oracle(bits, h, w):
    remaining, components = set(bits), []
    while remaining:
        todo = [min(remaining)]; component = set()
        while todo:
            pixel = todo.pop()
            if pixel not in remaining:
                continue
            remaining.remove(pixel); component.add(pixel)
            row, column = pixel % h, pixel // h
            todo.extend(r + c * h for r, c in [(row - 1, column), (row + 1, column),
                                               (row, column - 1), (row, column + 1)]
                        if 0 <= r < h and 0 <= c < w)
        components.append(component)
    return components


def run_checks(scratch):
    pairs = 0
    for ybits, pbits in itertools.product(range(16), repeat=2):
        y = {i for i in range(4) if ybits & 1 << i}
        p = {i for i in range(4) if pbits & 1 << i}
        expected = 1 if not y and not p else 0
        if y and p:
            iou = Fraction(len(y & p), len(y | p))
            expected = float(iou) if iou > Fraction(1, 2) else 0
        actual = pq([instance(y)] if y else [], [prediction(p)] if p else [])
        assert actual['PQ'] == expected
        pairs += 1
    assert pq([instance({1, 2})], [prediction({1})])['TP'] == 0  # exactly0.5 is ineligible
    assert pq([instance({1})], [prediction({1}), prediction({1}, 'obs_q')])['PQ'] == 2 / 3
    assert pq([instance({1}), instance({8}, 's')], [prediction({1})])['PQ'] == 2 / 3
    rng = random.Random(2026)
    assignments = 0
    for nr, nc in itertools.product(range(1, 4), repeat=2):
        for _ in range(16):
            weights = [[Fraction(rng.randrange(11), 10) for _ in range(nc)] for _ in range(nr)]
            weights = [[x if x > Fraction(1, 2) else Fraction(0) for x in row] for row in weights]
            assert match_pairs(weights) == assignment_oracle(weights)
            assignments += 1
    # Guard against greedy selection and against maximizing match count first.
    assert match_pairs([[Fraction(9, 10), Fraction(8, 10)], [Fraction(8, 10), Fraction(0)]]) == [(0, 1), (1, 0)]
    assert match_pairs([[Fraction(1), Fraction(51, 100)], [Fraction(51, 100), Fraction(0)]]) == [(0, 1), (1, 0)]
    assert match_pairs([[Fraction(1), Fraction(51, 100), Fraction(0)],
                        [Fraction(0), Fraction(1), Fraction(51, 100)],
                        [Fraction(51, 100), Fraction(0), Fraction(0)]]) == [(0, 0), (1, 1)]
    cc_cases = 0
    for _ in range(240):
        h, w = rng.randrange(2, 12), rng.randrange(2, 12)
        bits = {i for i in range(h * w) if rng.random() < .35}
        actual = [set(i for a, b in runset for i in range(a, b)) for runset in components_4(runs(bits), h, w)]
        assert actual == flood_oracle(bits, h, w)
        cc_cases += 1
    assert len(components_4([(2, 4)], 3, 2)) == 2  # adjacent flattened pixels wrap columns
    assert len(components_4([(0, 1), (4, 5)], 3, 2)) == 2  # diagonal only
    tiny, broad = {1 + 2048}, {1 + 2048, 1 + 2 * 2048, 1 + 3 * 2048}
    image = {'id': 'obs', 'height': 2048, 'width': 2048,
             'annotators': [{'id': str(i), 'instances': [instance(bits)]}
                            for i, bits in enumerate([tiny, tiny, broad])]}
    values = {s: [evaluate_image(image, [prediction(p)], s)['score'] for p in [tiny, broad]] for s in ['A', 'B']}
    assert values == {'A': [0, 1], 'B': [2 / 3, 1 / 3]}
    with nullcontext(tempfile.mkdtemp(prefix='pq-fixtures-', dir=scratch)) as directory:
        folder = Path(directory); answer = folder / 'truth.json'; output = folder / 'prediction.csv'
        answer.write_text(json.dumps([image]))
        good = [{'filament_id': 'obs_p', 'segmentation_rle': instance(tiny)['segmentation_rle']}]
        with output.open('w', newline='') as f:
            writer = csv.DictWriter(f, ['filament_id', 'segmentation_rle']); writer.writeheader(); writer.writerows(good)
        assert grade(output, answer, 'A')['rawScore'] == 0 and grade(output, answer, 'B')['rawScore'] == 2 / 3
        # Unequal annotator multiplicities must not change equal physical-image weights.
        other = {'id': 'second', 'height': 2048, 'width': 2048,
                 'annotators': [{'id': 'solo', 'instances': [instance({10})]}]}
        answer.write_text(json.dumps([image, other]))
        assert grade(output, answer, 'B')['rawScore'] == 1 / 3
        invalid = ['filament_id,wrong\n', 'filament_id,segmentation_rle\nunknown_p,X\n',
                   'filament_id,segmentation_rle\nobs_,X\n', 'filament_id,segmentation_rle\nobs_p,\n',
                   'filament_id,segmentation_rle\nobs_p,"unclosed\n',
                   'filament_id,segmentation_rle\nobs_p,' + compress_counts([N]) + '\n',
                   'filament_id,segmentation_rle\nobs_p,X,extra\n',
                   'filament_id,segmentation_rle\nobs_p,' + good[0]['segmentation_rle'] + '\nobs_p,' + good[0]['segmentation_rle'] + '\n']
        for text in invalid:
            output.write_text(text)
            assert all(grade(output, answer, s)['status'] == 'failed' and grade(output, answer, s)['rawScore'] is None for s in ['A', 'B'])
        output.write_bytes(b'filament_id,segmentation_rle\nobs_p,\xff\n')
        assert all(grade(output, answer, s)['status'] == 'failed' for s in ['A', 'B'])
    return {'ok': True, 'independent_set_PQ_examples': pairs,
            'independent_assignment_examples': assignments, 'independent_flood_fill_examples': cc_cases,
            'IoU_strict_boundary_checked': True, 'FP_FN_penalties_checked': True,
            'both_empty_and_one_empty_checked': True, 'physical_image_then_annotator_weighting_checked': True,
            'invalid_artifacts_checked': 9, 'mathematical_witness': {'scores': values,
                'P_minus_Q': {'A': -1, 'B': 1 / 3}, 'strict_reversal': True,
                'scope': 'Illustrative math fixture only, never a dataset annotation or real prediction'}}
