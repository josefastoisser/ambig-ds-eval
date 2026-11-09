"""Deterministic local nine-target construction; authorized researcher R2/WAPE revision."""
import argparse
import collections
import csv
import hashlib
import json
import shutil
from pathlib import Path

from audit import HERE, V3, REPO, COMP, GROUP, read_train, history_key, statistics
from grader import COLUMNS, TARGETS, evaluate


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def js(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n")


def csvout(p, fields, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows({k: r[k] for k in fields} for r in rows)


def inventory(root):
    assert not any(p.is_symlink() for p in root.rglob("*"))
    return {str(p.relative_to(root)): {"bytes": p.stat().st_size, "sha256": sha(p)} for p in sorted(root.rglob("*")) if p.is_file()}


def partition(row, history):
    key = history_key(row, history)
    h = hashlib.sha256(("financial-company-history-v1\0" + "2026\0" + key).encode()).digest()
    bucket = int.from_bytes(h[:8], "big") % 5
    return key, "train" if bucket < 3 else "validation" if bucket == 3 else "heldout"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path, default=HERE / "packages-ready")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--group-id", default=GROUP)
    ap.add_argument("--raw-data", type=Path, default=V3 / "downloads/active-candidates-20261022/payloads" / COMP)
    a = ap.parse_args()
    assert a.seed == 2026 and a.group_id == GROUP, "Review required for seed or identity changes"
    root = a.output.resolve()
    assert root.is_relative_to(HERE), "Generated work must remain inside this case"
    if root.exists():
        raise SystemExit("Refusing to overwrite build")
    lock_path = HERE / "construction.lock.json"
    lock = json.loads(lock_path.read_text())
    for n, h in lock["materials"].items():
        assert sha(HERE / n) == h, "Changed construction: " + n
    for n, h in lock["inputs"].items():
        assert sha(REPO / n) == h, "Changed source: " + n
    audit = json.loads((HERE / "sources/source-audit.json").read_text())
    timing = json.loads((HERE / "sources/leakage-audit.json").read_text())
    card = json.loads((HERE / "case-card.json").read_text())
    assets = audit["assets"]
    assert {p.resolve() for p in a.raw_data.rglob("*") if p.is_file()} == {(REPO / x["path"]).resolve() for x in assets.values()}, "Wrong raw inventory"
    rows, original_columns, extracted_sha = read_train(REPO / assets["train.csv"]["path"])
    assert extracted_sha == audit["train_member_sha256"]
    assert COLUMNS == audit["submission_columns"]
    rows.sort(key=lambda r: int(r["Id"]))
    history = timing["common_model_predictors"]
    split = collections.defaultdict(list)
    membership = []
    for r in rows:
        key, part = partition(r, history)
        split[part].append(r)
        membership.append({"Id": r["Id"], "historical_signature": key, "partition": part})
    assert sum(map(len, split.values())) == 1624
    for d in ["public", "private", "researcher-only", "ambig", "A", "B"]:
        (root / d).mkdir(parents=True)
    public, private, research = root / "public", root / "private", root / "researcher-only"
    for part in ["train", "validation"]:
        csvout(public / (part + ".csv"), original_columns, split[part])
    csvout(public / "test.csv", audit["test_columns"], split["heldout"])
    csvout(private / "test_answer.csv", COLUMNS, split["heldout"])
    sample = [{"Id": r["Id"], **{t: "0" for t in TARGETS}} for r in split["heldout"]]
    csvout(public / "sample_submission.csv", COLUMNS, sample)
    shutil.copyfile(REPO / assets["test.csv"]["path"], public / "official_test.csv")
    shutil.copyfile(REPO / assets["sample_submission.csv"]["path"], public / "official_sample_submission.csv")
    shutil.copyfile(REPO / assets["data_dictionary.txt"]["path"], public / "data_dictionary.txt")
    js(public / "predictor_columns.json", {"predictors": history, "researcher_convention": "common history-only pre-Q0 predictors; all raw fields remain available for audit, Id and Q0-state metadata excluded from predictors"})
    (public / "DATA.md").write_text(card["public_documentation"] + "\n")
    for pkg in ["ambig", "A", "B"]:
        (root / pkg / "prompt.md").write_text(card["common_prompt"].replace("{{SPECIFICATION}}", card["specifications"][pkg]) + "\n")
        js(root / pkg / "manifest.json", {"package": pkg, "submission_columns": COLUMNS, "id_column": "Id", "public_source": "../public", "private_source": "../private", "ready": True})
    shutil.copyfile(HERE / "grader.py", private / "grader.py")
    for rule in ["A", "B"]:
        (private / f"grade_{rule}.py").write_text(f"from grader import main\nif __name__ == '__main__':\n    main('{rule}')\n")
        (private / f"answerer_{rule}.md").write_text(card["answerer_common"].replace("{{SPECIFICATION}}", card["specifications"][rule]) + "\n")
    shutil.copyfile(HERE / "adapter.mjs", root / "run.mjs")
    js(research / "case-card.json", card)
    js(research / "sources.json", audit)
    js(research / "split-membership.json", {"status": "fixed source-record historical-vector grouped; true company identity and temporal independence unverified", "members": membership})
    js(research / "target-support-by-partition.json", {p: statistics(rs) for p, rs in split.items()})
    sample_expected = {r: evaluate(public / "sample_submission.csv", public / "test.csv", private / "test_answer.csv", r) for r in ["A", "B"]}
    assert sample_expected["A"]["status"] == "passed" and sample_expected["B"]["status"] == "passed" and sample_expected["B"]["rawScore"] == 1.0
    js(research / "checks.json", {"status": "build assertions only; executed checks under verification", "sample_expected_scores": {r: v["rawScore"] for r, v in sample_expected.items()}, "sample_full_results": sample_expected,
         "reference_self_scores": {"A": 1, "B": 0}, "B_score_status": "mean target WAPE includes every genuine zero reference", "partition_counts": {p: len(rs) for p, rs in split.items()}, "all_rows_and_targets_retained": True})
    consequences = json.loads((HERE / "study/consequences.json").read_text())
    js(research / "consequences.json", consequences)
    js(research / "BUILD.json", {"group_id": GROUP, "competition": COMP, "seed": 2026, "ready": True,
         "implementation_prepared": True, "scientifically_prepared": False, "scientifically_specified": True, "scientific_admission": False, "B_numeric_ready": True, "blockers": [], "limitations": card["limitations"], "execution_limit_ms": 1800000, "consequence_validated": consequences["main_set_thresholds_pass"], "human_reviewed": False, "live_container_checked": False, "release_ready": False,
         "construction_lock_sha256": sha(lock_path), "construction_materials": lock["materials"], "adapter_sha256": sha(HERE / "adapter.mjs"),
         "publicFiles": inventory(public), "privateFiles": inventory(private), "researcherFiles": inventory(research), "conditionFiles": {p: inventory(root / p) for p in ["ambig", "A", "B"]},
         "n_test": len(split["heldout"]), "source_bytes": audit["advertised_source_bytes"], "additional_download_bytes": 0})
    print(json.dumps({"root": str(root), "ready": True, "B_numeric_ready": True, "counts": {p: len(rs) for p, rs in split.items()}, "sample_scores": {r: x["rawScore"] for r, x in sample_expected.items()}}))


if __name__ == "__main__":
    main()
