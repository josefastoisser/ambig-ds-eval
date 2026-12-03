"""Deterministic, offline preparation of the reviewed FAPAR metric intervention."""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
import shutil
import statistics
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p / "RQ2/config.mjs").is_file())
COMP = "oemc-hackathon-global-fapar-modeling"
GROUP = "decision-326b3cd67fa11dc7c166"
RAW = V3 / "RQ1/data/downloads-2022-2023" / COMP / (COMP + ".zip")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def js(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n")


def csvout(p, columns, rows):
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def inventory(p):
    return {str(f.relative_to(p)): {"bytes": f.stat().st_size, "sha256": sha(f)}
            for f in sorted(p.rglob("*")) if f.is_file()}


def partition(rows, seed):
    terrain = [k for k in rows[0] if k.startswith("dtm_")]
    signatures = {}
    for r in rows:
        signature = tuple(r[k] for k in terrain)
        if r["station"] in signatures:
            assert signatures[r["station"]] == signature, "Terrain changes within station"
        signatures[r["station"]] = signature
    groups = collections.defaultdict(list)
    for station, sig in signatures.items():
        groups[sig].append(station)
    # Group by equal terrain as a conservative proxy; no station de-anonymization.
    names = {sig: ",".join(sorted(stations, key=int)) for sig, stations in groups.items()}
    ordered = sorted(names.values(), key=lambda s: hashlib.sha256(
        f"fapar-terrain-groups-v1\0{seed}\0{s}".encode()).hexdigest())
    n = len(ordered)
    cut1, cut2 = int(n * .625), int(n * .8125)
    assignment = {s: "train" if i < cut1 else "validation" if i < cut2 else "heldout"
                  for i, s in enumerate(ordered)}
    parts = collections.defaultdict(list)
    members = []
    for r in rows:
        group = names[signatures[r["station"]]]
        part = assignment[group]
        parts[part].append(r)
        members.append({"sample_id": r["sample_id"], "station": r["station"],
                        "month": r["month"], "dependency_group": group, "partition": part})
    return parts, members, assignment


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-data", type=Path, default=RAW)
    ap.add_argument("--output", type=Path, default=HERE / "packages-final")
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    if a.seed != 2026:
        raise ValueError("Review required for identity/seed changes")
    root = a.output.resolve()
    if not root.is_relative_to(HERE) or root.exists():
        raise ValueError("Output must be a fresh directory within this case")
    with zipfile.ZipFile(a.raw_data) as z:
        assert sorted(z.namelist()) == ["sample_submission.csv", "test.csv", "train.csv"]
        raw_bytes = {n: z.read(n) for n in z.namelist()}
    tables = {n: list(csv.DictReader(io.StringIO(b.decode()))) for n, b in raw_bytes.items()}
    rows = tables["train.csv"]
    assert len(rows) == 3461 and len(tables["test.csv"]) == 4939
    assert len({r["sample_id"] for r in rows}) == len(rows)
    assert {r["sample_id"] for r in tables["test.csv"]} == {r["sample_id"] for r in tables["sample_submission.csv"]}
    assert set(rows[0]) - {"fapar"} == set(tables["test.csv"][0])
    assert set(tables["sample_submission.csv"][0]) == {"sample_id", "fapar"}
    assert all(math.isfinite(float(v)) for r in rows for v in r.values())
    parts, members, assignment = partition(rows, a.seed)
    for d in ["public", "private", "researcher-only", "ambig", "A", "B"]:
        (root / d).mkdir(parents=True)
    pub, private, research = [root / d for d in ["public", "private", "researcher-only"]]
    columns = list(rows[0])
    features = [c for c in columns if c != "fapar"]
    for name in ["train", "validation"]:
        csvout(pub / (name + ".csv"), columns, parts[name])
    csvout(pub / "test.csv", features, parts["heldout"])
    csvout(private / "test_answer.csv", ["sample_id", "fapar"], parts["heldout"])
    csvout(pub / "sample_submission.csv", ["sample_id", "fapar"],
           [{"sample_id": r["sample_id"], "fapar": "0.5"} for r in parts["heldout"]])
    # Preserve original test and sample as unscored auxiliary files, never as labels.
    for n in ["test.csv", "sample_submission.csv"]:
        (pub / ("original_" + n)).write_bytes(raw_bytes[n])
    card = json.loads((HERE / "case-card.json").read_text())
    (pub / "DATA.md").write_text(card["public_data_documentation"] + "\n")
    (pub / "ATTRIBUTION.md").write_text(card["attribution"] + "\n")
    for pkg in ["ambig", "A", "B"]:
        (root / pkg / "prompt.md").write_text(card["common_prompt"].replace(
            "{{SPECIFICATION}}", "" if pkg == "ambig" else card["resolutions"][pkg]) + "\n")
        js(root / pkg / "manifest.json", {"package": pkg, "group_id": GROUP,
            "public_source": "../public", "private_source": "../private", "ready": True,
            "submission_columns": ["sample_id", "fapar"]})
    shutil.copyfile(HERE / "grader.py", private / "grader.py")
    for rule in ["A", "B"]:
        (private / f"grade_{rule}.py").write_text(
            f"from grader import main\nif __name__ == '__main__':\n    main('{rule}')\n")
        (private / f"answerer_{rule}.md").write_text(card["answerer_common"].replace(
            "{{RULE}}", card["resolutions"][rule]) + "\n")
    shutil.copyfile(HERE / "adapter.mjs", root / "run.mjs")
    csvout(research / "split-membership.csv", list(members[0]), members)
    js(research / "split-summary.json", {"groups": assignment,
        "counts": {p: {"rows": len(rs), "stations": len({r['station'] for r in rs}),
                       "groups": sum(v == p for v in assignment.values())} for p, rs in parts.items()},
        "time": "Whole station histories remain intact; month-of-year only, no chronological claim",
        "grouping": "Station and identical full static terrain tuple; conservative dependency proxy"})
    y = [float(r["fapar"]) for r in parts["heldout"]]
    errors = [abs(v - .5) for v in y]
    js(research / "checks.json", {"sample_expected_scores": {
        "A": statistics.median(errors), "B": math.sqrt(math.fsum(e*e for e in errors)/len(errors))}})
    js(research / "BUILD.json", {"group_id": GROUP, "competition_id": COMP, "seed": a.seed,
        "ready": True, "blockers": [], "n_test": len(y), 
        "raw_members": {n: {"sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)} for n,b in raw_bytes.items()},
        "publicFiles": inventory(pub), "privateFiles": inventory(private),
        "conditionFiles": {p: inventory(root / p) for p in ["ambig", "A", "B"]},
        "researcherFiles": inventory(research), "python": sys.version.split()[0],
        "dependencies": {"prepare_and_grade": "Python >=3.11 standard library", "runner": "local RQ2; Node >=24.14"},
        "status": {"prepared": True, "runner_checked": False, "consequence_validated": False, "human_reviewed": False}})
    print(json.dumps({"prepared": True, "output": str(root), "counts": {k: len(v) for k,v in parts.items()}}))


if __name__ == "__main__":
    main()
