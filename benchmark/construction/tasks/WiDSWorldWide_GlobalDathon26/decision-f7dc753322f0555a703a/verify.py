"""Verify reproducibility, matching, provenance, grading and build guards offline."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import prepare
from grader import ANSWER, SUBMISSION, grade, load_answer, reference_diagnostics
from metric_checks import run_checks


def csv_rows(path):
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=prepare.HERE / "packages-final")
    parser.add_argument("--output", type=Path, default=prepare.HERE / "verification/checks.json")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a fresh verification output")
    h, root = prepare.HERE, args.root.resolve()
    screening = prepare.V3 / "RQ1/results/community-2026-batch-05"
    raw = prepare.V3 / f"downloads/{prepare.COMPETITION}/{prepare.COMPETITION}.zip"
    _, before, quotes = prepare.validate_sources(screening, raw, prepare.GROUP, 2026)
    record = prepare.read(root / "researcher-only/BUILD.json")
    for directory, field in [("public", "publicFiles"), ("private", "privateFiles")]:
        assert prepare.inventory(root / directory) == record[field]
    for condition in ["ambig", "A", "B"]:
        assert prepare.inventory(root / condition) == record["conditionFiles"][condition]
        common = (h / "prompt-common.md").read_text()
        expected = common if condition == "ambig" else common + "\n" + (h / f"resolution_{condition}.md").read_text()
        assert (root / condition / "prompt.md").read_text() == expected
    assert (root / "run.mjs").read_bytes() == (h / "adapter.mjs").read_bytes()
    split = prepare.read(root / "researcher-only/split.json")
    training, test = csv_rows(root / "public/train.csv"), csv_rows(root / "public/test.csv")
    truth = csv_rows(root / "private/test_answer.csv")
    assert [x["event_id"] for x in training] == split["training_ids"]
    assert [x["event_id"] for x in test] == split["heldout_ids"] == [x["event_id"] for x in truth]
    assert set(split["training_ids"]).isdisjoint(split["heldout_ids"])
    assert len(training) == 172 and len(test) == len(truth) == 49
    assert not set(ANSWER[1:]).intersection(test[0])
    for rule in ["A", "B"]:
        score = grade(root / "private/test_answer.csv", root / "public/sample_submission.csv", rule)
        assert score["status"] == "passed" and abs(score["rawScore"] - .675) < 1e-12
        assert score["diagnostics"]["comparable_pairs"] > 0
    checks = run_checks()
    checks.update({"quote_entries_verified": quotes, "source_files_verified": len(prepare.read(h / "screening.lock.json")["files"]),
                   "matched_prompts_only_resolution_differs": True, "split_disjoint": True,
                   "test_labels_not_staged": True, "public_private_condition_hashes_verified": True,
                   "sample_hybrid_A": .675, "sample_hybrid_B": .675})
    temporary = h / "temporary-builds"
    temporary.mkdir(exist_ok=True)
    reproduction = Path(tempfile.mkdtemp(prefix="reproduction-", dir=temporary)) / "packages"
    command = [sys.executable, str(h / "prepare.py"), "--output", str(reproduction)]
    with tempfile.TemporaryDirectory(prefix="wids-cwd-") as cwd:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
    expected_files = {**{"public/"+k:v for k,v in record["publicFiles"].items()},
                      **{"private/"+k:v for k,v in record["privateFiles"].items()},
                      **{"researcher-only/"+k:v for k,v in record["researchFiles"].items()},
                      **{c+"/"+k:v for c, items in record["conditionFiles"].items() for k,v in items.items()}}
    expected_files["run.mjs"] = {"bytes": (root / "run.mjs").stat().st_size, "sha256": prepare.sha(root / "run.mjs")}
    expected_files["researcher-only/BUILD.json"] = {"bytes": (root / "researcher-only/BUILD.json").stat().st_size,
                                                  "sha256": prepare.sha(root / "researcher-only/BUILD.json")}
    assert prepare.inventory(reproduction) == expected_files
    checks["fresh_cwd_reproduction"] = {"byte_identical": True, "files": expected_files}
    # Retain verification-created copies: this environment denies directory removal.
    checks["reproduction_retained"] = str(reproduction.relative_to(h))
    with tempfile.TemporaryDirectory(prefix="wids-guard-") as cwd:
        cwd = Path(cwd)
        for name, flags, expect in [
            ("changed_seed", ["--seed", "2027"], "Unreviewed group or seed"),
            ("changed_group", ["--group-id", "decision-other"], "Unreviewed group or seed"),
            ("missing_raw", ["--raw-data", str(cwd / "missing.zip")], "Missing archive"),
            ("existing_build", ["--output", str(root)], "Refusing to overwrite"),
            ("changed_raw", ["--raw-data", str(cwd / "other.zip")], "Changed raw ZIP")]:
            if name == "changed_raw":
                (cwd / "other.zip").write_bytes(b"not the reviewed archive")
            result = subprocess.run([sys.executable, str(h / "prepare.py"), *flags], cwd=cwd, text=True, capture_output=True)
            assert result.returncode == 2 and expect in result.stderr, (name, result.stderr)
            checks[name + "_rejected"] = True
        copied = cwd / "case"
        copied.mkdir()
        for item in h.iterdir():
            if item.name in ["packages-final", "verification", "temporary-builds", "__pycache__"]:
                continue
            if item.is_dir():
                shutil.copytree(item, copied / item.name)
            else:
                shutil.copyfile(item, copied / item.name)
        frozen = prepare.read(h / "screening.lock.json")["files"][0]["snapshot"]
        (copied / frozen).write_bytes((copied / frozen).read_bytes() + b"\n")
        prepare.HERE = copied
        try:
            try:
                prepare.validate_sources(screening, raw, prepare.GROUP, 2026)
            except ValueError as error:
                assert "Frozen source changed" in str(error)
                checks["changed_frozen_evidence_rejected"] = True
            else:
                raise AssertionError("Changed source accepted")
        finally:
            prepare.HERE = h
    # Read-only comparison against archive strings independently confirms unaltered labels.
    import zipfile
    import io
    with zipfile.ZipFile(raw) as archive:
        originals = {x["event_id"]: x for x in csv.DictReader(io.StringIO(archive.read("train.csv").decode()))}
    assert all(all(x[k] == originals[x["event_id"]][k] for k in ANSWER) for x in truth)
    assert prepare.sha(raw) == before["sha256"] and raw.stat().st_mtime_ns == before["mtime_ns"]
    # Re-check active evidence after all tests: never modify the running batch.
    prepare.validate_sources(screening, raw, prepare.GROUP, 2026)
    checks["original_annotations_unmodified"] = True
    checks["raw_zip_and_completed_screening_unchanged"] = True
    consequences = prepare.read(root / "researcher-only/consequences.json")
    checks["diagnostic_consequences"] = {"strict_reversal_count": consequences["strict_reversal_count"],
                                        "trained_models_or_agent_runs": 0, "kind": consequences["kind"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    prepare.save(args.output, checks)
    print(json.dumps({"status": "passed", "verification": str(args.output), "quotes": quotes,
                      "n_train": 172, "n_test": 49, "reproducible_files": len(expected_files)}))


if __name__ == "__main__":
    main()
