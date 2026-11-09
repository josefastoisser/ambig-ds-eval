"""Paired native CSVs; exact macro-F1 and integer lexicographic priority."""
import argparse
import csv
import io
import json
import stat
import zipfile
from fractions import Fraction
from pathlib import Path

MEMBERS = ['T1_submission.csv', 'T2_submission.csv']
SCALE = 1_000_000


def read_rows(text, exact=True):
    reader = csv.DictReader(io.StringIO(text, newline=''), strict=True)
    fields = reader.fieldnames or []
    if (fields != ['row_id', 'class_id'] if exact else not {'row_id', 'class_id'} <= set(fields)):
        raise ValueError('Required columns: row_id,class_id')
    rows = list(reader)
    if not rows or any(None in r or r.get('row_id') is None or r.get('class_id') is None for r in rows):
        raise ValueError('Empty or malformed CSV')
    ids = [r['row_id'] for r in rows]
    if any(not x or x.strip() != x for x in ids) or len(ids) != len(set(ids)):
        raise ValueError('Every nonempty row_id must appear exactly once')
    if any(r['class_id'] not in ['0', '1', '2', '3', '4'] for r in rows):
        raise ValueError('class_id must be an integer from 0 to 4')
    return {r['row_id']: int(r['class_id']) for r in rows}


def read_bundle(path, expected_ids):
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        if sorted(i.filename for i in infos) != MEMBERS or len(infos) != 2:
            raise ValueError('Bundle must contain exactly T1_submission.csv and T2_submission.csv at its root')
        if any(i.file_size > 10_000_000 or i.flag_bits & 1 or stat.S_ISLNK(i.external_attr >> 16) for i in infos):
            raise ValueError('Oversized, encrypted or symbolic-link bundle member')
        result = {head: read_rows(z.read(head + '_submission.csv').decode('utf-8')) for head in ['T1', 'T2']}
    if any(set(rows) != set(expected_ids) for rows in result.values()):
        raise ValueError('Missing or unknown row IDs in a head')
    return result


def macro_f1(truth, prediction):
    matrix = [[0] * 5 for _ in range(5)]
    for key, value in truth.items():
        matrix[value][prediction[key]] += 1
    scores = []
    for c in range(5):
        tp = matrix[c][c]
        denominator = sum(matrix[c]) + sum(row[c] for row in matrix)
        scores.append(Fraction(2 * tp, denominator) if denominator else Fraction(0))
    return sum(scores, Fraction(0)) / 5, matrix


def rank_report(truth, predictions, rule):
    component, matrices = {}, {}
    for head in ['T1', 'T2']:
        component[head], matrices[head] = macro_f1(truth, predictions[head])
    ticks = {h: round(v * SCALE) for h, v in component.items()}
    first, second = ('T2', 'T1') if rule == 'A' else ('T1', 'T2')
    pair = [ticks[first], ticks[second]]
    numerator = pair[0] * (SCALE + 1) + pair[1]
    denominator = SCALE * (SCALE + 2)
    return dict(status='passed', valid=True, rawScore=numerator / denominator,
                metric='lexicographic_macro_F1', direction='maximize', error=None,
                diagnostics=dict(rule=rule, component_macro_F1={h: float(v) for h, v in component.items()},
                    exact_component_macro_F1={h: str(v) for h, v in component.items()},
                    component_ticks=ticks, rank_pair=pair, primary=first, secondary=second,
                    scalar_numerator=numerator, scalar_denominator=denominator,
                    confusion_matrices=matrices, instances=len(truth), tie_rounding='6 decimals, exact half-even'))


def evaluate(submission, answer, rule, validate_only=False):
    if rule not in ['A', 'B']:
        raise ValueError('Unknown priority rule')
    truth = read_rows(Path(answer).read_text(encoding='utf-8'), exact=False)
    try:
        predictions = read_bundle(submission, truth)
    except (OSError, UnicodeError, ValueError, csv.Error, zipfile.BadZipFile, RuntimeError) as exc:
        return dict(status='failed', valid=False, rawScore=None, metric='lexicographic_macro_F1',
                    direction='maximize', diagnostics={'rule': rule, 'rank_pair': None}, error=str(exc))
    if validate_only:
        return dict(status='passed', valid=True, rawScore=None, metric='lexicographic_macro_F1',
                    direction='maximize', diagnostics={'rule': rule}, error=None)
    return rank_report(truth, predictions, rule)


def csv_text(ids, values):
    text = io.StringIO(newline='')
    writer = csv.writer(text, lineterminator='\n')
    writer.writerow(['row_id', 'class_id'])
    writer.writerows(zip(ids, values))
    return text.getvalue()


def bundle(path, ids, T1, T2):
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_STORED) as z:
        for head, values in [('T1', T1), ('T2', T2)]:
            info = zipfile.ZipInfo(head + '_submission.csv', date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            z.writestr(info, csv_text(ids, values))


def main(fixed_rule=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--submission', required=True)
    parser.add_argument('--answer', required=True)
    parser.add_argument('--rule', choices=['A', 'B'], default=fixed_rule or 'A')
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    if fixed_rule and args.rule != fixed_rule:
        parser.error('Fixed grading entry point cannot switch rules')
    print(json.dumps(evaluate(args.submission, args.answer, args.rule, args.validate_only), allow_nan=False))


if __name__ == '__main__':
    main()
