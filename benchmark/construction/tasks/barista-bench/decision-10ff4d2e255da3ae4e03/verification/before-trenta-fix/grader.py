"""Frozen JSON row accuracy, changing string-value lowercasing only."""
import argparse
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path
import platform
import sys
import unicodedata

SUBMISSION = ["id", "predicted_json"]
ANSWER = ["id", "expected_json"]
LOWERCASE_RUNTIME = {"implementation": "CPython", "python": [3, 12], "unicode": "15.0.0"}


def check_runtime():
    actual = {"implementation": platform.python_implementation(), "python": list(sys.version_info[:2]),
              "unicode": unicodedata.unidata_version}
    if actual != LOWERCASE_RUNTIME:
        raise ValueError("Evaluator runtime differs from frozen lowercase implementation: " + str(actual))


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Duplicate JSON object key")
        value[key] = item
    return value


def nonfinite(value):
    raise ValueError("Nonfinite JSON number: " + value)


def parse_order(text):
    value = json.loads(text, parse_float=Decimal, parse_int=int, parse_constant=nonfinite,
                       object_pairs_hook=unique_object)
    if not isinstance(value, dict) or set(value) != {"items", "total_price"}:
        raise ValueError("Expected exactly items and total_price keys")
    if not isinstance(value["items"], list):
        raise ValueError("items must be a list")
    price = value["total_price"]
    if type(price) not in [int, Decimal] or not Decimal(price).is_finite():
        raise ValueError("total_price must be a finite JSON number excluding booleans")
    for item in value["items"]:
        if not isinstance(item, dict) or set(item) != {"name", "size", "quantity", "modifiers"}:
            raise ValueError("Wrong item keys or type")
        if not isinstance(item["name"], str) or (item["size"] is not None and not isinstance(item["size"], str)):
            raise ValueError("Wrong name/size type")
        if type(item["quantity"]) is not int or item["quantity"] <= 0:
            raise ValueError("quantity must be a positive JSON integer excluding booleans")
        if not isinstance(item["modifiers"], list) or any(not isinstance(v, str) for v in item["modifiers"]):
            raise ValueError("modifiers must be a list of strings")
    return value


def canonical_order(order, rule):
    if rule not in ["A", "B"]:
        raise ValueError("Unknown rule")
    normalize = str.lower if rule == "A" else lambda value: value
    items = []
    for item in order["items"]:
        size = (0, "") if item["size"] is None else (1, normalize(item["size"]))
        items.append((normalize(item["name"]), size, item["quantity"],
                      tuple(sorted(normalize(v) for v in item["modifiers"]))))
    return Counter(items), Decimal(order["total_price"])


def row_match(reference, text, rule):
    try:
        prediction = parse_order(text)
    except (ValueError, TypeError, RecursionError) as error:
        return False, str(error)
    return canonical_order(reference, rule) == canonical_order(prediction, rule), None


def table(path, expected):
    with Path(path).open(newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file, strict=True)
        if next(reader, None) != expected:
            raise ValueError("Wrong CSV header; required: " + ",".join(expected))
        rows = {}
        for values in reader:
            if len(values) != 2 or not values[0] or values[0].strip() != values[0] or values[0] in rows:
                raise ValueError("Wrong field count or duplicate/empty ID")
            rows[values[0]] = values[1]
    if not rows:
        raise ValueError("Empty artifact")
    return rows


def load_answer(path):
    return {key: parse_order(value) for key, value in table(path, ANSWER).items()}


def grade(answer_path, submission_path, rule, validate_only=False):
    result = {"status": "failed", "rawScore": None, "metric": "JSON_row_accuracy_" + rule,
              "direction": "maximize", "diagnostics": {"rule": rule}, "error": None}
    try:
        check_runtime()
        references = load_answer(answer_path)
        predictions = table(submission_path, SUBMISSION)
        if set(predictions) != set(references):
            raise ValueError("Submission ID set must match held-out IDs exactly")
        correct = []; invalid = []
        for key, reference in references.items():
            match, error = row_match(reference, predictions[key], rule)
            if match:
                correct.append(key)
            if error is not None:
                invalid.append({"id": key, "error": error})
        diagnostics = {"rule": rule, "evaluated_rows": len(references), "correct_rows": len(correct),
                       "invalid_json_schema_rows": len(invalid), "invalid_row_examples": invalid[:20],
                       "lowercase_runtime": LOWERCASE_RUNTIME, "validation_only": validate_only}
        # JSON/schema errors are row zeros by the specified metric, not missing IDs.
        result.update(status="passed", rawScore=None if validate_only else len(correct)/len(references), diagnostics=diagnostics)
    except (ValueError, OSError, csv.Error, RecursionError) as error:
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
