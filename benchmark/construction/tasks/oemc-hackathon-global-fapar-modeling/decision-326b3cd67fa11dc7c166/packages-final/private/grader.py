"""Private pooled MedAE/RMSE graders. Python standard library only."""
import argparse
import csv
import json
import math
import statistics
from pathlib import Path


def read_table(file):
    with Path(file).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, strict=True))
    if not rows or len(set(rows[0])) != len(rows[0]):
        raise ValueError("Empty file or duplicate column")
    header, body = rows[0], rows[1:]
    if not body or any(len(row) != len(header) for row in body):
        raise ValueError("Empty data or wrong row width")
    return header, body


def predictions(file):
    header, body = read_table(file)
    if header != ["sample_id", "fapar"]:
        raise ValueError("Expected exactly sample_id,fapar columns in that order")
    result = {}
    for key, value in body:
        if not key or key != key.strip() or key in result:
            raise ValueError("Empty, padded or duplicate ID")
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("Nonfinite prediction")
        result[key] = value
    return result


def score(submission, ids, answer, rule, validate_only=False):
    result = dict(status="failed", valid=False, rawScore=None,
                  metric="median_absolute_error" if rule == "A" else "rmse",
                  direction="minimize", diagnostics={"rule": rule}, error=None)
    try:
        h, rows = read_table(ids)
        col = h.index("sample_id")
        keys = [row[col] for row in rows]
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate expected ID")
        pred = predictions(submission)
        if set(pred) != set(keys):
            raise ValueError("Missing or extra IDs")
        result["valid"] = True
        if not validate_only:
            ref = predictions(answer)
            if set(ref) != set(keys):
                raise ValueError("Reference IDs differ")
            errors = [abs(pred[k] - ref[k]) for k in keys]
            # Scaled RMS avoids overflow from squaring large finite errors.
            if not all(math.isfinite(e) for e in errors):
                raise ValueError("Numeric overflow in residuals")
            scale = max(errors)
            value = statistics.median(errors) if rule == "A" else (
                scale * math.sqrt(math.fsum((e / scale) ** 2 for e in errors) / len(errors))
                if scale else 0.0)
            if not math.isfinite(value):
                raise ValueError("Nonfinite score")
            result["rawScore"] = value
            result["diagnostics"].update(n_rows=len(keys), equal_row_weights=True,
                                          aggregation="pooled", clipping=False)
        result["status"] = "passed"
    except (ValueError, OSError, csv.Error, OverflowError) as e:
        result.update(status="failed", rawScore=None, error=str(e))
    return result


def main(rule):
    ap = argparse.ArgumentParser()
    ap.add_argument("--submission", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--answer", required=True)
    ap.add_argument("--validate-only", action="store_true")
    a = ap.parse_args()
    print(json.dumps(score(a.submission, a.ids, a.answer, rule, a.validate_only), allow_nan=False))
