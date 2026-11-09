"""Local entity-set F1 comparison with frozen names, coverage and annotations."""
import argparse
import csv
from functools import lru_cache
import json
import math
from pathlib import Path

SUBMISSION = ["PXD", "prediction"]
NULLS = {"", "nan"}


def nonnull(values):
    return sorted({v for v in values if v.strip().casefold() not in NULLS})


def parse_entity(value):
    """Malformed encodings remain literal names; never create ontology labels."""
    parts = [part.strip() for part in value.split(";")]
    fields = {}
    valid = True
    for part in parts:
        if "=" not in part:
            valid = False
            break
        key, content = (x.strip() for x in part.split("=", 1))
        if not key or not content or key in fields:
            valid = False
            break
        fields[key] = content
    if valid and fields.get("NT"):
        return fields["NT"].strip().casefold(), fields.get("AC")
    return value.strip().casefold(), None


@lru_cache(maxsize=65536)
def levenshtein(left, right):
    if left == right:
        return 0
    if len(left) < len(right):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        current = [i]
        for j, b in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j-1] + (a != b)))
        previous = current
    return previous[-1]


def name_components(names):
    names = sorted(set(names))
    parent = list(range(len(names)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, left in enumerate(names):
        for j in range(i + 1, len(names)):
            right = names[j]
            length = max(len(left), len(right))
            if abs(len(left)-len(right)) * 5 > length:
                continue
            # Exact rational comparison for similarity >= 0.80.
            if length == 0 or 5 * (length - levenshtein(left, right)) >= 4 * length:
                parent[root(j)] = root(i)
    return {name: root(i) for i, name in enumerate(names)}


def match_count(reference, prediction):
    edges = [[j for j, (pc, pa) in enumerate(prediction) if rc == pc and (ra is None or ra == pa)]
             for rc, ra in reference]
    matched = {}

    def augment(i, seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in matched or augment(matched[j], seen):
                matched[j] = i
                return True
        return False

    return sum(augment(i, set()) for i in range(len(reference)))


def pair_score(reference, prediction, rule):
    left = [parse_entity(v) for v in nonnull(reference)]
    right = [parse_entity(v) for v in nonnull(prediction)]
    components = name_components([name for name, _ in left + right])
    if rule == "A":
        refs = {components[name] for name, _ in left}
        preds = {components[name] for name, _ in right}
        tp = len(refs & preds)
    elif rule == "B":
        key = lambda item: (item[0], item[1] or "")
        refs = sorted({(components[name], ac) for name, ac in left}, key=key)
        preds = sorted({(components[name], ac) for name, ac in right}, key=key)
        tp = match_count(refs, preds)
    else:
        raise ValueError("Unknown rule")
    denominator = len(refs) + len(preds)
    return (2 * tp / denominator if denominator else 1), {
        "tp": tp, "reference_entities": len(refs), "predicted_entities": len(preds),
        "reference_accessions": sum(ac is not None for _, ac in set(left)),
        "name_components": len(set(components.values()))}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def load_answer(path):
    value = json.loads(Path(path).read_text(), object_pairs_hook=unique_object)
    if not isinstance(value.get("references"), dict) or not value["references"]:
        raise ValueError("Empty reference set")
    return value


def load_submission(path, answer):
    with Path(path).open(newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file, strict=True)
        if next(reader, None) != SUBMISSION:
            raise ValueError("Required header: PXD,prediction")
        result = {}
        for row in reader:
            if len(row) != 2 or not row[0] or row[0].strip() != row[0] or row[0] in result:
                raise ValueError("Invalid field count or duplicate/empty PXD")
            values = json.loads(row[1], object_pairs_hook=unique_object)
            if not isinstance(values, dict) or set(values) - set(answer["columns"]):
                raise ValueError("Prediction must be an object with allowed metadata headers")
            if any(not isinstance(v, list) or any(not isinstance(s, str) for s in v) for v in values.values()):
                raise ValueError("Each metadata value must be a list of strings")
            if sum(len(v) for v in values.values()) > 10000 or any(len(s) > 10000 for v in values.values() for s in v):
                raise ValueError("Prediction exceeds documented artifact limits")
            result[row[0]] = values
    if set(result) != set(answer["references"]):
        raise ValueError("PXD set must match held-out publications exactly")
    return result


def evaluate(answer, predictions, rule):
    pairs = []
    details = []
    for pxd, columns in sorted(answer["references"].items()):
        for column, reference in sorted(columns.items()):
            reference = nonnull(reference)
            if reference and {x.strip().casefold() for x in reference} == {"not applicable"}:
                continue
            score, detail = pair_score(reference, predictions[pxd].get(column, []), rule)
            details.append({"PXD": pxd, "column": column, "f1": score, **detail})
            pairs.append(score)
    if not pairs:
        raise ValueError("No evaluated reference pairs")
    return math.fsum(pairs) / len(pairs), {
        "rule": rule, "evaluated_rows": len(answer["references"]), "evaluated_pairs": len(pairs),
        "accession_reference_entities": sum(x["reference_accessions"] for x in details), "pairs": details}


def grade(answer_path, submission_path, rule, validate_only=False):
    result = {"status": "failed", "rawScore": None, "metric": "mean_entity_F1_" + rule,
              "direction": "maximize", "diagnostics": {"rule": rule}, "error": None}
    try:
        answer = load_answer(answer_path)
        predictions = load_submission(submission_path, answer)
        if validate_only:
            result.update(status="passed", diagnostics={"rule": rule, "validation_only": True})
        else:
            score, diagnostics = evaluate(answer, predictions, rule)
            result.update(status="passed", rawScore=score, diagnostics=diagnostics)
    except (ValueError, OSError, KeyError, csv.Error, RecursionError) as error:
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
