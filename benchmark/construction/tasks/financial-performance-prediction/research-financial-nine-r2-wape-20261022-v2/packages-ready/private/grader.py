"""Nine identical forecasts: mean R2 versus authorized mean-target WAPE.

WAPE is a researcher revision, not a reconstruction of the historical MAPE rule.
Zero observations remain in both error sums and reference cohorts.
"""
import argparse
import csv
import io
import json
import math
from pathlib import Path

# Preserve actual sample_submission column order, not the differently ordered prose example.
TARGETS = ["Q0_REVENUES", "Q0_COST_OF_REVENUES", "Q0_GROSS_PROFIT", "Q0_OPERATING_EXPENSES", "Q0_EBITDA", "Q0_OPERATING_INCOME", "Q0_TOTAL_ASSETS", "Q0_TOTAL_LIABILITIES", "Q0_TOTAL_STOCKHOLDERS_EQUITY"]
COLUMNS = ["Id", *TARGETS]
METRIC = {"A": "mean_target_r2", "B": "mean_target_wape"}
DIRECTION = {"A": "maximize", "B": "minimize"}


def read(path, ids_only=False):
    p = Path(path)
    if not p.is_file() or p.is_symlink() or p.stat().st_size > 50_000_000:
        raise ValueError("Expected regular CSV smaller than 50 MB")
    text = p.read_text(encoding="utf-8-sig")
    if "\0" in text:
        raise ValueError("NUL byte")
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    header = next(reader, [])
    if not header or (not ids_only and header != COLUMNS) or (ids_only and (header[0] != "Id" or len(header) != len(set(header)))):
        raise ValueError("Exact sample_submission header required for forecasts; ID file must start with Id")
    rows = {}
    for row in reader:
        if len(row) != len(header):
            raise ValueError("Wrong row width")
        k = row[0]
        if not k or k != k.strip() or k in rows:
            raise ValueError("Empty, duplicate or padded Id")
        if ids_only:
            rows[k] = None
        else:
            if any(not v or v != v.strip() for v in row[1:]):
                raise ValueError("Empty or padded forecast")
            values = [float(v) for v in row[1:]]
            if not all(math.isfinite(v) for v in values):
                raise ValueError("Every forecast must be a finite scalar")
            rows[k] = values
    if not rows:
        raise ValueError("Empty cohort")
    return rows


def metrics(y, p, rule):
    """Pure numeric scorer for independent checks; y/p are company-by-nine arrays."""
    n = len(y)
    if n == 0 or any(len(v) != 9 for v in y + p) or len(p) != n:
        raise ValueError("Expected same nonempty N by 9 matrices")
    if any(not math.isfinite(v) for rows in [y, p] for row in rows for v in row):
        raise ValueError("Nonfinite value")
    if rule == "B":
        zero_counts = {t: sum(row[j] == 0 for row in y) for j, t in enumerate(TARGETS)}
        denominators = [math.fsum(abs(row[j]) for row in y) for j in range(9)]
        if any(d == 0 for d in denominators):
            return None, {"evaluationStatus": "blocked", "reason": "All-zero target reference cohort makes WAPE undefined",
                          "zero_denominator_targets": [t for t, d in zip(TARGETS, denominators) if d == 0],
                          "no_rows_or_targets_dropped": True}
        components = [math.fsum(abs(pred[j] - truth[j]) for truth, pred in zip(y, p)) / denominators[j] for j in range(9)]
        return math.fsum(components) / 9, {"per_target": dict(zip(TARGETS, components)),
             "reference_absolute_sums": dict(zip(TARGETS, denominators)), "zero_reference_counts": zero_counts,
             "zero_reference_total": sum(zero_counts.values()), "no_rows_or_targets_dropped": True,
             "evaluationStatus": "scored", "units": "relative fraction, not multiplied by 100",
             "denominator": "sum of absolute reference values separately for each target; no epsilon"}
    if n < 2:
        return None, {"evaluationStatus": "blocked", "reason": "R2 requires at least two companies"}
    components, constants = [], []
    for j, t in enumerate(TARGETS):
        mean = math.fsum(row[j] for row in y) / n
        constant = all(row[j] == y[0][j] for row in y)
        ss_total = 0.0 if constant else math.fsum((row[j] - mean) ** 2 for row in y)
        ss_error = math.fsum((pred[j] - truth[j]) ** 2 for truth, pred in zip(y, p))
        if ss_total == 0:
            constants.append(t)
            # Explicit researcher convention matching sklearn force_finite=True.
            value = 1.0 if ss_error == 0 else 0.0
        else:
            value = 1.0 - ss_error / ss_total
        components.append(value)
    return math.fsum(components) / 9, {"per_target": dict(zip(TARGETS, components)), "constant_targets": constants,
                                      "constant_policy": "researcher force_finite: perfect=1 otherwise=0", "evaluationStatus": "scored"}


def evaluate(submission, ids, answer, rule, validate_only=False):
    result = dict(status="failed", valid=False, rawScore=None, metric=METRIC[rule], direction=DIRECTION[rule], diagnostics={"rule": rule}, error=None, errorKind=None)
    try:
        keys, pred = read(ids, ids_only=True), read(submission)
        if pred.keys() != keys.keys():
            raise ValueError("Forecast ID set differs from requested cohort")
    except (OSError, UnicodeError, ValueError, csv.Error) as e:
        result.update(error=str(e), errorKind="invalid_artifact")
        return result
    result.update(valid=True)
    if validate_only:
        result.update(status="passed", diagnostics={"rule": rule, "evaluationStatus": "validation_only", "n": len(keys)})
        return result
    try:
        truth = read(answer)
        if truth.keys() != keys.keys():
            raise ValueError("Reference IDs differ from cohort; references cannot be masked or dropped")
        ordered = sorted(keys)
        score, diag = metrics([truth[k] for k in ordered], [pred[k] for k in ordered], rule)
        result["diagnostics"].update(diag, n=len(keys), targets=9, company_weighting="equal rows", target_weighting="equal nine targets")
        if score is None:
            result.update(error="Metric-domain/scientific convention unresolved; valid artifact, no numerical score", errorKind="evaluator_blocked")
        elif not math.isfinite(score):
            result.update(error="Score outside finite numeric representation", errorKind="evaluator_numeric_range")
        else:
            result.update(status="passed", rawScore=score)
    except (OSError, UnicodeError, ValueError, csv.Error, OverflowError) as e:
        result.update(error=str(e), errorKind="evaluator_reference_or_numeric_error")
    return result


def main(rule=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rule", choices=[rule] if rule else ["A", "B"], default=rule, required=rule is None)
    ap.add_argument("--submission", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--answer", required=True)
    ap.add_argument("--validate-only", action="store_true")
    a = ap.parse_args()
    print(json.dumps(evaluate(a.submission, a.ids, a.answer, a.rule, a.validate_only), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
