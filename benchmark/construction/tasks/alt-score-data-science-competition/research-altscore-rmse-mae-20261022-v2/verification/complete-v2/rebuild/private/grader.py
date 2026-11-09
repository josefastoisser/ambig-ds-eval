"""Common scalar contract. A=global RMSE, B=global MAE; both minimize."""
import argparse
import csv
import json
import math
from pathlib import Path

COLUMNS = ["hex_id", "cost_of_living"]
METRICS = {"A": "rmse", "B": "mae"}


def table(path, columns):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 20_000_000:
        raise ValueError("Expected regular CSV smaller than 20 MB")
    text = path.read_text(encoding="utf-8-sig")
    if "\0" in text:
        raise ValueError("NUL byte")
    reader = csv.reader(text.splitlines(), strict=True)
    if next(reader, None) != columns:
        raise ValueError("Exact ordered columns required: " + ",".join(columns))
    result = {}
    for row in reader:
        if len(row) != len(columns):
            raise ValueError("Wrong row width")
        key = row[0]
        if not key or key != key.strip() or key in result:
            raise ValueError("Empty, padded or duplicate hex_id")
        if len(columns) == 1:
            result[key] = None
        else:
            if not row[1] or row[1] != row[1].strip():
                raise ValueError("Empty or padded scalar")
            value = float(row[1])
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError("Scalar must be finite and within [0,1]; no clipping")
            result[key] = value
    if not result:
        raise ValueError("Empty cohort")
    return result


def evaluate(submission, ids, answer, rule, validate_only=False):
    result = dict(status="failed", valid=False, rawScore=None, metric=METRICS[rule],
                  direction="minimize", diagnostics={"rule": rule}, error=None)
    try:
        keys = table(ids, ["hex_id"])
        pred = table(submission, COLUMNS)
        if pred.keys() != keys.keys():
            raise ValueError("Submission IDs differ from the exact requested cohort")
        result.update(status="passed", valid=True)
        if not validate_only:
            truth = table(answer, COLUMNS)
            if truth.keys() != keys.keys():
                raise ValueError("Reference IDs differ from requested cohort")
            errors = [pred[k] - truth[k] for k in sorted(keys)]
            score = math.sqrt(math.fsum(e * e for e in errors) / len(errors)) if rule == "A" else math.fsum(abs(e) for e in errors) / len(errors)
            result["rawScore"] = score
        result["diagnostics"].update(n=len(keys), weighting="equal cell", units="normalized index")
    except (OSError, UnicodeError, ValueError, csv.Error) as e:
        result.update(status="failed", valid=False, rawScore=None, error=str(e))
    return result


def main(rule=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rule", choices=["A", "B"], required=rule is None, default=rule)
    ap.add_argument("--submission", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--answer", required=True)
    ap.add_argument("--validate-only", action="store_true")
    args = ap.parse_args()
    print(json.dumps(evaluate(args.submission, args.ids, args.answer, args.rule, args.validate_only), allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
