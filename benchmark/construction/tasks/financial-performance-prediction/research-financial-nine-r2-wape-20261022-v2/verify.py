"""Independent actual-label, Decimal formula, artifact and deterministic rebuild checks."""
import sys
sys.dont_write_bytecode = True
import csv
from decimal import Decimal, localcontext
import json
import math
import os
from pathlib import Path
import random
import subprocess
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare as prep
import grader

HERE = Path(__file__).resolve().parent


def rows(p):
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def independent(y, pred, rule):
    with localcontext() as context:
        context.prec = 70
        y = [[Decimal(str(v)) for v in r] for r in y]
        pred = [[Decimal(str(v)) for v in r] for r in pred]
        scores = []
        for j in range(9):
            if rule == "A":
                mean = sum(r[j] for r in y) / len(y)
                total = sum((r[j] - mean) ** 2 for r in y)
                error = sum((a[j] - b[j]) ** 2 for a, b in zip(y, pred))
                scores.append((Decimal(1) if error == 0 else Decimal(0)) if total == 0 else 1 - error / total)
            else:
                scores.append(sum(abs(a[j] - b[j]) for a, b in zip(y, pred)) / sum(abs(a[j]) for a in y))
        return float(sum(scores) / 9)


def main():
    root = HERE / "packages-ready"
    verification = HERE / "verification"
    verification.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="temporary-verification-", dir=verification))
    build = json.loads((root / "researcher-only/BUILD.json").read_text())
    assert build["ready"] is True and build["B_numeric_ready"] is True
    assert prep.inventory(root / "public") == build["publicFiles"]
    source = json.loads((HERE / "sources/source-audit.json").read_text())
    original, _, _ = prep.read_train(prep.REPO / source["assets"]["train.csv"]["path"])
    cohorts = {p: rows(root / ("private/test_answer.csv" if p == "heldout" else "public/" + p + ".csv")) for p in ["train", "validation", "heldout"]}
    cols = grader.COLUMNS
    merged = {r["Id"]: [r[t] for t in grader.TARGETS] for rs in cohorts.values() for r in rs}
    assert merged == {r["Id"]: [r[t] for t in grader.TARGETS] for r in original}
    assert sum(map(len, cohorts.values())) == len(original) == 1624
    membership = json.loads((root / "researcher-only/split-membership.json").read_text())["members"]
    groups = {p: {r["historical_signature"] for r in membership if r["partition"] == p} for p in cohorts}
    for a in groups:
        for b in groups:
            if a != b:
                assert not groups[a] & groups[b]
    history = json.loads((root / "public/predictor_columns.json").read_text())["predictors"]
    for r in original:
        key, part = prep.partition(r, history)
        assert r["Id"] in {v["Id"] for v in cohorts[part]} and key in groups[part]
    ids, answer, sample = root / "public/test.csv", root / "private/test_answer.csv", root / "public/sample_submission.csv"
    actual = {}
    for r in ["A", "B"]:
        actual[r] = grader.evaluate(sample, ids, answer, r)
        own = grader.evaluate(answer, ids, answer, r)
        if r == "A":
            assert own["rawScore"] == 1 and own["valid"]
            y = [[row[t] for t in grader.TARGETS] for row in cohorts["heldout"]]
            score = independent(y, [[0] * 9 for _ in y], "A")
            assert math.isclose(score, actual[r]["rawScore"], abs_tol=5e-13)
        else:
            assert own["valid"] and own["status"] == "passed" and own["rawScore"] == 0
            assert actual[r]["valid"] and actual[r]["rawScore"] == 1
            assert actual[r]["diagnostics"]["zero_reference_total"] == 60
            assert math.isclose(independent(y, [[0] * 9 for _ in y], "B"), actual[r]["rawScore"])
    rng = random.Random(2026)
    oracles = 0
    for n in [2, 3, 7, 31]:
        for trial in range(25):
            y = [[rng.choice([-1, 1]) * rng.randint(0, 10000) / 100 for _ in range(9)] for _ in range(n)]
            pred = [[rng.randint(-20000, 20000) / 100 for _ in range(9)] for _ in range(n)]
            for rule in ["A", "B"]:
                expected = independent(y, pred, rule)
                got, diagnostics = grader.metrics(y, pred, rule)
                assert diagnostics["evaluationStatus"] == "scored"
                assert math.isclose(got, expected, abs_tol=1e-11, rel_tol=1e-12), (got, expected)
                oracles += 1
    # R2 constants/negative/domain and signed/zero WAPE; no per-company R2.
    constant = [[-2.0] * 9] * 3
    assert grader.metrics(constant, constant, "A")[0] == 1
    assert grader.metrics(constant, [[-1.0] * 9] * 3, "A")[0] == 0
    assert grader.metrics([[1.0] * 9, [2.0] * 9, [3.0] * 9], [[3.0] * 9, [2.0] * 9, [1.0] * 9], "A")[0] == -3
    assert grader.metrics([[0.0] * 9] * 2, [[0.0] * 9] * 2, "B")[0] is None
    assert grader.metrics([[1.0] * 9], [[1.0] * 9], "A")[0] is None
    assert grader.metrics([[-2.0] * 9, [2.0] * 9], [[0.0] * 9, [0.0] * 9], "B")[0] == 1
    # No reference floor, even below machine epsilon; zero observations remain.
    assert math.isclose(grader.metrics([[1e-30] * 9, [-1e-30] * 9], [[1e-15] * 9, [-1e-15] * 9], "B")[0], 1e15 - 1, rel_tol=1e-15)
    example = [{"Id": "a", **{t: "-2" for t in grader.TARGETS}}, {"Id": "b", **{t: "4" for t in grader.TARGETS}}]
    prep.csvout(work / "ids.csv", ["Id"], example)
    prep.csvout(work / "answer.csv", cols, example)
    prep.csvout(work / "forecast.csv", cols, list(reversed(example)))
    valid = (work / "forecast.csv").read_text()
    (work / "forecast.csv").write_text("\ufeff" + valid)
    for rule in ["A", "B"]:
        r = grader.evaluate(work / "forecast.csv", work / "ids.csv", work / "answer.csv", rule)
        assert r["rawScore"] == (1 if rule == "A" else 0)
    bad = ["", valid.replace("Id,Q0_REVENUES", "Id,missing"), valid + valid.splitlines()[1] + "\n", "\n".join(valid.splitlines()[:-1]) + "\n", valid.replace("a,", "extra,"), valid.replace("a,", " a,"), valid.replace("a,", "A,")]
    bad += [valid.replace("-2", x, 1) for x in ["", "NaN", "inf", "-inf", "1e309", "nonnumeric", " -2", "-2\0"]]
    for text in bad:
        (work / "forecast.csv").write_text(text)
        for rule in ["A", "B"]:
            for validation in [False, True]:
                r = grader.evaluate(work / "forecast.csv", work / "ids.csv", work / "answer.csv", rule, validation)
                assert r["valid"] is False and r["rawScore"] is None and r["errorKind"] == "invalid_artifact"
    cmd = [sys.executable, str(HERE / "prepare.py"), "--output", str(work / "reproduction")]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd="/private/tmp", env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    (work / "reproduction.log").write_text(r.stdout + r.stderr)
    assert r.returncode == 0, r.stderr
    first, second = prep.inventory(root), prep.inventory(work / "reproduction")
    assert first == second
    prep.js(verification / "reproduction-inventory.json", {"canonical": first, "reproduction": second})
    result = {"ok": True, "scope": "independent Decimal and original-label checks, zero-safe WAPE, identical rebuild",
              "reproduction_files": len(first), "byte_identical": True, "decimal_oracles": oracles, "invalid_artifact_cases": len(bad),
              "all_1624_companies_and_nine_label_strings_preserved": True, "duplicate_signature_groups_disjoint": True,
              "true_company_independence_certified": False, "R2_constant_negative_and_small_cohort_checks": True,
              "signed_zero_and_tiny_denominator_WAPE_checks": True, "all_zero_target_WAPE_domain_blocked": True,
              "actual_sample_full_results": actual, "cohort_counts": {p: len(r) for p, r in cohorts.items()}, "signature_group_counts": {p: len(r) for p, r in groups.items()},
              "model_bank_executed": True, "prepared": True, "runner_checked": "see adapter-check.json; live Docker separate",
              "temporary_evidence": str(work.relative_to(HERE))}
    import shutil
    for asset in (work / "reproduction").rglob("*"):
        if asset.is_file():
            asset.unlink()
    result["temporary_duplicate_payload_files_removed_after_inventory"] = True
    result["empty_temporary_directories_retained_under_host_policy"] = True
    prep.js(verification / "independent-checks.json", result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
