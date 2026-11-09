"""Common exact PQ; whole-image annotator foreground union versus strict majority."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
from mask_codec import foreground_runs

csv.field_size_limit(16_000_000)
N = 2048 * 2048
COLUMNS = ['filament_id', 'segmentation_rle']


def intersection(a, b):
    i = j = total = 0
    while i < len(a) and j < len(b):
        total += max(0, min(a[i][1], b[j][1]) - max(a[i][0], b[j][0]))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return total


def optimal_value(weights):
    """Rectangular Hungarian optimization in exact rational arithmetic."""
    if not weights:
        return Fraction(0)
    nr = len(weights)
    nc = len(weights[0]) + nr  # independent dummy columns allow unmatched refs
    cost = [[-x for x in row] + [Fraction(0)] * nr for row in weights]
    u, v, p, way = [Fraction(0)]*(nr+1), [Fraction(0)]*(nc+1), [0]*(nc+1), [0]*(nc+1)
    for i in range(1, nr + 1):
        p[0] = i
        j0, mins, used = 0, [None]*(nc+1), [False]*(nc+1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], None, None
            for j in range(1, nc+1):
                if used[j]:
                    continue
                current = cost[i0-1][j-1] - u[i0] - v[j]
                if mins[j] is None or current < mins[j]:
                    mins[j], way[j] = current, j0
                if delta is None or mins[j] < delta:
                    delta, j1 = mins[j], j
            for j in range(nc+1):
                if used[j]:
                    u[p[j]] += delta; v[j] -= delta
                elif mins[j] is not None:
                    mins[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    return sum((-cost[p[j]-1][j-1] for j in range(1,nc+1) if p[j]), Fraction(0))


def dense_match_pairs(weights):
    # Inputs sorted by reference UUID and submitted filament ID. Select the
    # lexicographically earliest optimal partner for each reference; unmatched last.
    if not weights:
        return []
    available = list(range(len(weights[0])))
    remaining = optimal_value(weights)
    matches = []
    for i, row in enumerate(weights):
        candidates = [j for j in available if row[j] > 0] + [None]
        for j in candidates:
            rest = [k for k in available if k != j]
            value = row[j] if j is not None else Fraction(0)
            residual = optimal_value([[weights[r][k] for k in rest] for r in range(i+1,len(weights))])
            if value + residual == remaining:
                if j is not None:
                    matches.append((i, j)); available.remove(j)
                remaining -= value
                break
        else:
            raise RuntimeError('Exact assignment refinement failed')
    return matches


def match_pairs(weights):
    """Drop only zero-degree vertices, preserving exact objective and tie order."""
    rows = [i for i, row in enumerate(weights) if any(x > 0 for x in row)]
    columns = sorted({j for i in rows for j, x in enumerate(weights[i]) if x > 0})
    if not rows or not columns:
        return []
    pairs = dense_match_pairs([[weights[i][j] for j in columns] for i in rows])
    return [(rows[i], columns[j]) for i, j in pairs]


def merge_runs(runs):
    merged = []
    for start, end in sorted(runs):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def components_4(runs, height=2048, width=2048):
    """Exact 4-connectivity in column-major intervals, including column edges.

    Split foreground runs at column boundaries. Vertically contiguous pixels
    form nodes; nodes in adjacent columns join only on positive row overlap.
    Flattened adjacency across the bottom/top boundary is never an edge.
    """
    columns = [[] for _ in range(width)]
    pieces = []
    for start, end in merge_runs(runs):
        while start < end:
            column = start // height
            stop = min(end, (column + 1) * height)
            columns[column].append((start % height, stop - column * height, len(pieces)))
            pieces.append((start, stop))
            start = stop
    parents = list(range(len(pieces)))
    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i
    for column in range(1, width):
        previous, current = columns[column - 1], columns[column]
        j = 0
        for start, end, i in current:
            while j < len(previous) and previous[j][1] <= start:
                j += 1
            k = j
            while k < len(previous) and previous[k][0] < end:
                if previous[k][1] > start:
                    a, b = root(i), root(previous[k][2])
                    parents[max(a, b)] = min(a, b)
                k += 1
    groups = {}
    for i, interval in enumerate(pieces):
        groups.setdefault(root(i), []).append(interval)
    return [merge_runs(groups[k]) for k in sorted(groups)]


def vote_runs(annotator_runs, scenario):
    """One foreground vote per explicit record; overlapping instances never double-vote.

    Empty lists are explicit zero foreground votes and remain in the denominator.
    Absent records are never manufactured. With no explicit records the reference
    is unknown, rather than a known empty mask, and is rejected.
    """
    if scenario not in ['A', 'B'] or not annotator_runs:
        raise ValueError('Unknown rule or no explicit annotator records')
    threshold = 1 if scenario == 'A' else len(annotator_runs) // 2 + 1
    events = {}
    for record in annotator_runs:
        for start, end in merge_runs(record):
            events[start] = events.get(start, 0) + 1
            events[end] = events.get(end, 0) - 1
    points = sorted(events)
    votes = 0
    selected = []
    for index, start in enumerate(points[:-1]):
        votes += events[start]
        end = points[index + 1]
        if votes >= threshold and end > start:
            selected.append((start, end))
    return merge_runs(selected)


def merged_reference(image, scenario='A'):
    from mask_codec import runs_to_rle
    annotator_runs = [[run for instance in annotator['instances']
                      for run in foreground_runs(instance['segmentation_rle'])]
                     for annotator in image['annotators']]
    runs = vote_runs(annotator_runs, scenario)
    return [{'reference_id': 'merged_cc_%06d' % (i + 1),
             'segmentation_rle': runs_to_rle(component)}
            for i, component in enumerate(components_4(runs))]


def read_submission(file, reference):
    by_image = {r['id']: [] for r in reference}
    seen = set()
    with Path(file).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f, strict=True)
        if next(reader, None) != COLUMNS:
            raise ValueError('Submission header must be filament_id,segmentation_rle')
        for row in reader:
            if len(row) != 2 or not row[0] or row[0] != row[0].strip() or row[0] in seen:
                raise ValueError('Filament IDs must be unique nonempty exact strings')
            seen.add(row[0])
            eligible = [key for key in by_image if row[0].startswith(key + '_')]
            image = max(eligible, key=len) if eligible else None
            suffix = row[0][len(image) + 1:] if image is not None else ''
            if not suffix:
                raise ValueError('Unknown physical image ID or empty filament suffix')
            runs = foreground_runs(row[1])
            if not runs:
                raise ValueError('Every submitted instance mask must be nonempty; omit rows for no predictions')
            by_image[image].append({'id': row[0], 'runs': runs})
            if len(by_image[image]) > 256:
                raise ValueError('At most 256 submitted instances per physical image')
    for image in by_image:
        by_image[image].sort(key=lambda x: x['id'])
    return by_image


def pq(instances, prediction):
    truth = sorted(instances, key=lambda x: x['reference_id'])
    actual = [foreground_runs(r['segmentation_rle']) for r in truth]
    if any(not runs for runs in actual):
        raise RuntimeError('Private reference instances must be nonempty')
    prediction = sorted(prediction, key=lambda p: p['id'])
    predicted = [p['runs'] for p in prediction]
    a = [sum(e - s for s, e in runs) for runs in actual]
    b = [sum(e - s for s, e in runs) for runs in predicted]
    weights = []
    for i, x in enumerate(actual):
        row = []
        for j, y in enumerate(predicted):
            overlap = intersection(x, y)
            union = a[i] + b[j] - overlap
            iou = Fraction(overlap, union)
            row.append(iou if iou > Fraction(1, 2) else Fraction(0))
        weights.append(row)
    assignment = match_pairs(weights)
    numerator = sum((weights[i][j] for i, j in assignment), Fraction(0))
    tp = len(assignment)
    fp, fn = len(predicted) - tp, len(actual) - tp
    denominator = Fraction(2 * tp + fp + fn, 2)
    score = numerator / denominator if denominator else Fraction(1)
    return {'PQ': float(score), 'PQ_exact': str(score), 'sum_IoU': float(numerator),
            'denominator': float(denominator), 'TP': tp, 'FP': fp, 'FN': fn,
            'reference_instances': len(truth), 'predicted_instances': len(predicted),
            'matched_pairs': [{'reference_id': truth[i]['reference_id'],
                              'filament_id': prediction[j]['id'], 'IoU': float(weights[i][j])}
                             for i, j in assignment]}


def evaluate_image(image, prediction, scenario):
    reference = merged_reference(image, scenario)
    result = pq(reference, prediction)
    return {'id': image['id'], 'score': result['PQ'], 'merged': result,
            'eligible_annotators': len(image['annotators']),
            'explicit_empty_annotators': sum(not a['instances'] for a in image['annotators']),
            'foreground_pixels': sum(sum(b-a for a,b in foreground_runs(r['segmentation_rle'])) for r in reference),
            'reference_rule': 'any_explicit_annotator' if scenario == 'A' else 'strict_pixel_majority'}


def grade(submission, answer, scenario, validate_only=False):
    if scenario not in ['A', 'B']:
        raise ValueError('Unreviewed scoring scenario')
    reference = json.loads(Path(answer).read_text())
    if (not reference or len({r['id'] for r in reference}) != len(reference)
            or any(r['height'] != 2048 or r['width'] != 2048 or not r['annotators'] for r in reference)):
        raise RuntimeError('Invalid private reference population/domain')
    metric = 'researcher_reconstructed_PQ'
    try:
        predicted = read_submission(submission, reference)
    except (ValueError, OSError, UnicodeError, csv.Error) as e:
        return {'status': 'failed', 'rawScore': None, 'metric': metric, 'direction': 'maximize',
                'diagnostics': {'rule': scenario}, 'error': str(e)}
    if validate_only:
        return {'status': 'passed', 'rawScore': None, 'metric': metric, 'direction': 'maximize',
                'diagnostics': {'validated_rows': sum(map(len, predicted.values()))}, 'error': None}
    details = [evaluate_image(r, predicted[r['id']], scenario) for r in reference]
    return {'status': 'passed', 'rawScore': sum(r['score'] for r in details) / len(details),
            'metric': metric, 'direction': 'maximize', 'error': None,
            'diagnostics': {'rule': scenario, 'evaluated_images': len(details),
                            'domain_pixels': N, 'classes': 'class_agnostic_foreground_instances',
                            'matching': 'one_to_one_maximum_sum_IoU_with_IoU_strictly_greater_than_0.5',
                            'both_empty_score': 1, 'one_empty_score': 0,
                            'physical_image_average': 'equal',
                            'reference_evaluations_per_image': 1,
                            'vote_unit': 'union_of_instances_within_each_explicit_annotator_record',
                            'missing_annotators': 'not_inferred_and_not_counted',
                            'explicit_empty_records': 'eligible_zero_foreground_votes',
                            'empty_consensus': 'zero_instances_image_remains_evaluated',
                            'reference_storage_changed': False, 'images': details}}


def main(scenario=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--submission', required=True)
    parser.add_argument('--answer', required=True)
    parser.add_argument('--validate-only', action='store_true')
    if scenario is None:
        parser.add_argument('--scenario', choices=['A', 'B'], required=True)
    args = parser.parse_args()
    print(json.dumps(grade(args.submission, args.answer, scenario or args.scenario, args.validate_only), allow_nan=False))


if __name__ == '__main__':
    main()
