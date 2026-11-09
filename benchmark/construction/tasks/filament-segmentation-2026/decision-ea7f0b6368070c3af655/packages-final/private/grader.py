"""Proposed two-class micro/macro Dice with identical instance processing."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
from mask_codec import foreground_runs

csv.field_size_limit(16_000_000)
N = 2048 * 2048
COLUMNS = ['filament_id', 'segmentation_rle']


def pair_scores(tp, fp, fn, tn):
    """Fixed foreground/background classes; zero-denominator class has no term."""
    numerators = [2*tp, 2*tn]
    denominators = [2*tp+fp+fn, 2*tn+fp+fn]
    defined = [num/den for num,den in zip(numerators,denominators) if den]
    return {'A':sum(numerators)/sum(denominators) if sum(denominators) else 0.0,
        'B':sum(defined)/len(defined) if defined else 0.0,
        'foreground_Dice':numerators[0]/denominators[0] if denominators[0] else None,
        'background_Dice':numerators[1]/denominators[1] if denominators[1] else None,
        'class_numerators':numerators,'class_denominators':denominators,
        'defined_class_count':len(defined)}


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


def match_pairs(weights):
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
            if '_' not in row[0]:
                raise ValueError('Filament ID must be image_id plus underscore and nonempty suffix')
            eligible_ids = [key for key in by_image if row[0].startswith(key+'_')]
            image = max(eligible_ids,key=len) if eligible_ids else None
            suffix = row[0][len(image)+1:] if image is not None else ''
            if not suffix:
                raise ValueError('Unknown image ID or empty filament suffix')
            runs = foreground_runs(row[1])
            by_image[image].append({'id': row[0], 'runs': runs})
            if len(by_image[image]) > 256:
                raise ValueError('At most 256 submitted instances per image')
    for image in by_image:
        by_image[image].sort(key=lambda x: x['id'])
    return by_image


def evaluate_image(reference, prediction):
    truth = sorted(reference['instances'], key=lambda x: x['reference_id'])
    actual = [foreground_runs(r['segmentation_rle']) for r in truth]
    predicted = [p['runs'] for p in prediction]
    a = [sum(e-s for s,e in runs) for runs in actual]
    b = [sum(e-s for s,e in runs) for runs in predicted]
    intersections = [[intersection(x, y) for y in predicted] for x in actual]
    weights = [[Fraction(tp, a[i]+b[j]-tp) if tp else Fraction(0) for j,tp in enumerate(row)] for i,row in enumerate(intersections)]
    assignment = match_pairs(weights)  # computed once, reused for both Dice rules
    pairs = []
    for i,j in assignment:
        tp = intersections[i][j]
        fp, fn, tn = b[j]-tp, a[i]-tp, N-(a[i]+b[j]-tp)
        scores = pair_scores(tp,fp,fn,tn)
        pairs.append({'reference_id': truth[i]['reference_id'], 'filament_id': prediction[j]['id'],
            'iou': float(weights[i][j]), 'TP': tp, 'FP': fp, 'FN': fn, 'TN': tn,
            'Dice_A': scores['A'], 'Dice_B': scores['B'],
            **{k:v for k,v in scores.items() if k not in ['A','B']}})
    return {'id': reference['id'], 'matched_pairs': pairs,
        'reference_instances': len(truth), 'submitted_instances': len(prediction),
        'unmatched_reference': len(truth)-len(pairs), 'unmatched_prediction': len(prediction)-len(pairs),
        'score_A': sum(p['Dice_A'] for p in pairs)/len(pairs) if pairs else 0.0,
        'score_B': sum(p['Dice_B'] for p in pairs)/len(pairs) if pairs else 0.0}


def grade(submission, answer, scenario, validate_only=False):
    reference = json.loads(Path(answer).read_text())
    if not reference or any(r['height'] != 2048 or r['width'] != 2048 for r in reference):
        raise RuntimeError('Invalid private reference domain')
    metric = 'proposed_two_class_Dice_micro' if scenario == 'A' else 'proposed_two_class_Dice_macro'
    try:
        predicted = read_submission(submission, reference)
    except (ValueError, OSError, UnicodeError, csv.Error) as e:
        return {'status':'failed','rawScore':None,'metric':metric,'direction':'maximize','diagnostics':None,'error':str(e)}
    if validate_only:
        return {'status':'passed','rawScore':None,'metric':metric,'direction':'maximize',
            'diagnostics':{'validated_rows':sum(map(len,predicted.values()))},'error':None}
    details = [evaluate_image(r, predicted[r['id']]) for r in reference]
    scores = {s:sum(d['score_'+s] for d in details)/len(details) for s in ['A','B']}
    return {'status':'passed','rawScore':scores[scenario],'metric':metric,'direction':'maximize',
        'diagnostics':{'rule':scenario,'evaluated_images':len(details),'domain_pixels':N,
            'no_match_image_score':0,'included_classes':['foreground','background'],
            'background_included_in_both_rules':True,'evaluation_unit':'matched_instance_pair',
            'zero_denominator_class':'omit from defined-class mean; zero pooled numerator/denominator terms',
            'pair_mean_then_image_mean':True,
            'shared_assignment':True,'both_rule_scores':scores,'images':details},'error':None}


def main(scenario=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--submission', required=True)
    parser.add_argument('--answer', required=True)
    parser.add_argument('--validate-only', action='store_true')
    if scenario is None:
        parser.add_argument('--scenario', choices=['A','B'], required=True)
    args = parser.parse_args()
    print(json.dumps(grade(args.submission, args.answer, scenario or args.scenario, args.validate_only),allow_nan=False))


if __name__ == '__main__':
    main()
