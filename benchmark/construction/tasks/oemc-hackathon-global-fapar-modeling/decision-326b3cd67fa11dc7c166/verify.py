"""Offline independent scoring, split, rebuild, and fail-closed source checks."""
import argparse
import csv
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
from prepare import HERE, RAW, RUN, COMP, GROUP, csvout, inventory, js, sha
from grader import score


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=HERE / "packages-final")
    args = ap.parse_args()
    root = args.root.resolve()
    reports = HERE / "verification"
    reports.mkdir(exist_ok=True)
    tmpbase = HERE / "verification-temporary"
    tmpbase.mkdir(exist_ok=True)
    report = {"model_calls": 0}
    with tempfile.TemporaryDirectory(dir=tmpbase, prefix="offline-") as t:
        tmp = Path(t)
        # Independent metric definitions via sklearn, not shared grader math.
        import numpy as np
        from sklearn.metrics import median_absolute_error, mean_squared_error
        fixtures = [(np.array([.5]*5), np.array([.5,.5,.5,1,1])),
                    (np.array([.5]*5), np.array([.6]*5)),
                    (np.array([0.,0.,0.,0.]), np.array([0.,2.,4.,20.])),
                    (np.array([.3]), np.array([.3]))]
        witness = []
        for i, (y,p) in enumerate(fixtures):
            keys = [str(j) for j in range(len(y))]
            ref = [{"sample_id": k, "fapar": v} for k,v in zip(keys,y)]
            pred = [{"sample_id": k, "fapar": v} for k,v in zip(keys,p)]
            csvout(tmp / "ref.csv", ["sample_id", "fapar"], ref)
            csvout(tmp / "pred.csv", ["sample_id", "fapar"], pred[::-1])
            actual = {r: score(tmp / "pred.csv", tmp / "ref.csv", tmp / "ref.csv", r) for r in ["A","B"]}
            expected = {"A": median_absolute_error(y,p), "B": math.sqrt(mean_squared_error(y,p))}
            for r in actual:
                assert actual[r]["status"] == "passed"
                assert abs(actual[r]["rawScore"] - expected[r]) < 1e-12
            witness.append({"fixture": i, "scores": expected})
        assert witness[0]["scores"]["A"] < witness[1]["scores"]["A"]
        assert witness[0]["scores"]["B"] > witness[1]["scores"]["B"]
        report["mathematical_witness_only"] = witness
        report["fixture_note"] = "Synthetic numeric formula fixtures only; no synthetic labels enter packages or empirical experiments"
        # Single-row reference remaining from last fixture.
        valid = "sample_id,fapar\n0,0.3\n"
        invalid = ["sample_id,wrong\n0,0.3\n", "sample_id,fapar\n0,nan\n",
                   "sample_id,fapar\n0,inf\n", "sample_id,fapar\n0,0.3\n0,0.4\n",
                   "sample_id,fapar\n1,0.3\n", "sample_id,fapar\n",
                   "sample_id,fapar\n0,0.3,extra\n", "sample_id,fapar\n,0.3\n",
                   "sample_id,fapar\n 0,0.3\n", "sample_id,fapar\n0,no\n"]
        for text in invalid:
            (tmp / "pred.csv").write_text(text)
            for r in ["A", "B"]:
                x = score(tmp / "pred.csv", tmp / "ref.csv", tmp / "ref.csv", r)
                assert x["status"] == "failed" and x["rawScore"] is None
        (tmp / "pred.csv").write_text("\ufeff" + valid)
        assert score(tmp / "pred.csv", tmp / "ref.csv", tmp / "ref.csv", "A")["rawScore"] == 0
        (tmp / "pred.csv").write_text(valid.replace("0.3", "1e308"))
        assert math.isfinite(score(tmp / "pred.csv", tmp / "ref.csv", tmp / "ref.csv", "B")["rawScore"])
        report["invalid_submission_cases"] = len(invalid)
        report["BOM_and_large_finite_scores"] = True
        with zipfile.ZipFile(RAW) as z:
            original = {r["sample_id"]: r for r in csv.DictReader(io.StringIO(z.read("train.csv").decode()))}
            for source, target in [("test.csv","original_test.csv"),("sample_submission.csv","original_sample_submission.csv")]:
                assert z.read(source) == (root / "public" / target).read_bytes()
        parts = {}
        for part,file in [("train", "public/train.csv"), ("validation", "public/validation.csv"), ("heldout", "public/test.csv")]:
            with (root / file).open() as f:parts[part] = list(csv.DictReader(f))
        with (root / "private/test_answer.csv").open() as f:answers = {r["sample_id"]: r["fapar"] for r in csv.DictReader(f)}
        station_sets, terrain_sets, id_sets = {}, {}, {}
        for part, rows in parts.items():
            station_sets[part] = {r["station"] for r in rows}
            terrain_sets[part] = {tuple(r[k] for k in r if k.startswith("dtm_")) for r in rows}
            id_sets[part] = {r["sample_id"] for r in rows}
            for row in rows:
                expected = original[row["sample_id"]]
                assert all(row[k] == expected[k] for k in row)
                if part == "heldout":
                    assert "fapar" not in row
                    assert answers[row["sample_id"]] == expected["fapar"]
        for a in parts:
            for b in parts:
                if a != b:
                    assert not station_sets[a] & station_sets[b]
                    assert not terrain_sets[a] & terrain_sets[b]
                    assert not id_sets[a] & id_sets[b]
        assert set.union(*id_sets.values()) == set(original)
        card = json.loads((HERE / "case-card.json").read_text())
        for p in ["ambig", "A", "B"]:
            expected = card["common_prompt"].replace("{{SPECIFICATION}}", "" if p == "ambig" else card["resolutions"][p])+"\n"
            assert (root / p / "prompt.md").read_text() == expected
        assert "MedAE" not in (root / "ambig/prompt.md").read_text()
        report["matching_and_target_provenance"] = True
        report["station_terrain_id_disjoint"] = True
        report["all_3461_original_measurements_preserved"] = True
        env = dict(__import__('os').environ, PYTHONDONTWRITEBYTECODE="1")
        def run(extra, ok):
            r = subprocess.run([sys.executable, str(HERE / "prepare.py"), *extra], capture_output=True, text=True, env=env)
            assert (r.returncode == 0) == ok, r.stdout+r.stderr
            return r
        run(["--output", str(tmp / "rebuild")], True)
        assert inventory(tmp / "rebuild") == inventory(root)
        report["byte_identical_rebuild"] = True
        run(["--output", str(root)], False)
        run(["--output", str(tmp / "bad-seed"), "--seed", "2027"], False)
        run(["--output", str(tmp / "bad-group"), "--group-id", "other"], False)
        (tmp / "changed.zip").write_bytes(RAW.read_bytes()+b"changed")
        run(["--output", str(tmp / "bad-raw"), "--raw-data", str(tmp / "changed.zip")], False)
        changed = tmp / "screening"
        lock = json.loads((HERE / "construction.lock.json").read_text())
        for n in lock["screening"]:
            d = changed / n
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(RUN / n, d)
        n = f"stage3/competitions/{COMP}/{GROUP}/output.json"
        f = changed / n
        f.write_bytes(f.read_bytes()+b" ")
        run(["--output", str(tmp / "bad-evidence"), "--screening-run", str(changed)], False)
        report["guards"] = ["existing output", "changed seed", "wrong group", "changed raw ZIP", "changed active assessment"]
    report["ok"] = True
    dest = reports / ("offline-"+uuid.uuid4().hex[:10]+".json")
    js(dest, report)
    print(json.dumps({"ok": True, "report": str(dest), **report}, indent=2))


if __name__ == "__main__":
    main()
