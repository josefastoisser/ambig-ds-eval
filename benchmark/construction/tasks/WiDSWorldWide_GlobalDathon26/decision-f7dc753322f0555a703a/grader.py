"""Frozen local survival scoring; only C-index horizon selection differs."""
import argparse
import csv
import json
import math
from pathlib import Path

ID = "event_id"
PROBS = ["prob_12h", "prob_24h", "prob_48h", "prob_72h"]
HORIZONS = [12, 24, 48, 72]
SUBMISSION = [ID] + PROBS
ANSWER = [ID, "time_to_hit_hours", "event"]


def read_table(path, fields):
    with Path(path).open(newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file, strict=True)
        if next(reader, None) != fields:
            raise ValueError("Wrong CSV header; required: " + ",".join(fields))
        rows = []
        for values in reader:
            if len(values) != len(fields):
                raise ValueError("Wrong field count or blank CSV row")
            rows.append(dict(zip(fields, values)))
    ids = [row[ID] for row in rows]
    if not ids or any(not x or x.strip() != x for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("Empty, whitespace or duplicate IDs")
    return rows


def number(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("Nonfinite value")
    return value


def load_answer(path):
    rows = read_table(path, ANSWER)
    for row in rows:
        row["time"] = number(row["time_to_hit_hours"])
        if not 0 <= row["time"] <= 72 or row["event"] not in ["0", "1"]:
            raise ValueError("Invalid fixed survival annotation")
        row["observed"] = int(row["event"])
    return rows


def load_submission(path, ids):
    rows = read_table(path, SUBMISSION)
    if {row[ID] for row in rows} != set(ids):
        raise ValueError("Submission IDs must match the held-out set exactly")
    by_id = {}
    for row in rows:
        probabilities = [number(row[column]) for column in PROBS]
        if any(not 0 <= value <= 1 for value in probabilities):
            raise ValueError("Probabilities outside [0,1]")
        if any(a > b for a, b in zip(probabilities, probabilities[1:])):
            raise ValueError("Cumulative probabilities must be monotone row-wise")
        by_id[row[ID]] = probabilities
    return [by_id[x] for x in ids]


def comparable_pairs(annotations):
    pairs = []
    for i, left in enumerate(annotations):
        for j in range(i + 1, len(annotations)):
            right = annotations[j]
            if left["time"] < right["time"] and left["observed"]:
                pairs.append((i, j))
            elif right["time"] < left["time"] and right["observed"]:
                pairs.append((j, i))
    return pairs


def reference_diagnostics(annotations):
    pairs = comparable_pairs(annotations)
    eligible = {}
    positives = {}
    for horizon in HORIZONS[1:]:
        rows = [row for row in annotations if row["observed"] or row["time"] >= horizon]
        eligible[str(horizon)] = len(rows)
        positives[str(horizon)] = sum(row["observed"] and row["time"] <= horizon for row in rows)
    if not pairs or any(not count for count in eligible.values()):
        raise ValueError("Reference set needs comparable pairs and nonempty Brier denominators")
    return {"evaluated_rows": len(annotations), "comparable_pairs": len(pairs),
            "brier_eligible_rows": eligible, "brier_positive_rows": positives}


def metrics(annotations, predictions, rule):
    if rule not in ["A", "B"] or len(predictions) != len(annotations):
        raise ValueError("Wrong rule or prediction count")
    diagnostics = reference_diagnostics(annotations)
    pairs = comparable_pairs(annotations)
    concordance = {}
    for column, horizon in enumerate(HORIZONS):
        points = sum(1 if predictions[i][column] > predictions[j][column] else
                     .5 if predictions[i][column] == predictions[j][column] else 0
                     for i, j in pairs)
        concordance[str(horizon)] = points / len(pairs)
    briers = {}
    for column, horizon in enumerate(HORIZONS[1:], start=1):
        errors = []
        for row, prediction in zip(annotations, predictions):
            if row["observed"] or row["time"] >= horizon:
                label = int(row["observed"] and row["time"] <= horizon)
                errors.append((prediction[column] - label) ** 2)
        briers[str(horizon)] = math.fsum(errors) / len(errors)
    weighted = math.fsum(weight * briers[str(h)] for h, weight in [(24, .3), (48, .4), (72, .3)])
    c_index = concordance["12"] if rule == "A" else math.fsum(concordance.values()) / 4
    score = .3 * c_index + .7 * (1 - weighted)
    diagnostics.update({"rule": rule, "c_indices": concordance, "selected_c_index": c_index,
                        "brier_by_horizon": briers, "weighted_brier": weighted,
                        "c_index_contribution": .3 * c_index, "brier_contribution": .7 * (1 - weighted)})
    return score, diagnostics


def grade(answer, submission, rule, validate_only=False):
    result = {"status": "failed", "rawScore": None, "metric": "hybrid_survival_" + rule,
              "direction": "maximize", "diagnostics": {"rule": rule}, "error": None}
    try:
        annotations = load_answer(answer)
        diagnostics = reference_diagnostics(annotations)
        predictions = load_submission(submission, [row[ID] for row in annotations])
        if validate_only:
            result.update(status="passed", diagnostics={**diagnostics, "rule": rule, "validation_only": True})
        else:
            score, diagnostics = metrics(annotations, predictions, rule)
            result.update(status="passed", rawScore=score, diagnostics=diagnostics)
    except (ValueError, OSError, csv.Error, OverflowError) as error:
        result["error"] = str(error)
    return result


def main(rule=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answer", required=True)
    parser.add_argument("--submission", required=True)
    parser.add_argument("--validate-only", action="store_true")
    if rule is None:
        parser.add_argument("--rule", choices=["A", "B"], required=True)
    args = parser.parse_args()
    print(json.dumps(grade(args.answer, args.submission, rule or args.rule, args.validate_only), allow_nan=False))


if __name__ == "__main__":
    main()
