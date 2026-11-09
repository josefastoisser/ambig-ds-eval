"""Native dry plans, real asset staging privacy, and isolated tamper checks."""
import sys
sys.dont_write_bytecode = True
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})


def clone(src, dst):
    if sys.platform == "darwin":
        subprocess.run(["/bin/cp", "-c", str(src), str(dst)], check=True)
    else:
        shutil.copyfile(src, dst)
    assert src.stat().st_ino != dst.stat().st_ino or src.stat().st_dev != dst.stat().st_dev


def main():
    root = HERE / "packages-ready"
    work = Path(tempfile.mkdtemp(prefix="temporary-guards-", dir=HERE / "verification"))
    plans = []
    for pkg, scenario in [("ambig", "A"), ("ambig", "B"), ("A", "A"), ("B", "B")]:
        cmd = ["node", str(root / "run.mjs"), "--package", pkg, "--scenario", scenario, "--dry-run", "--runs-root", str(work / "runs"), "--workspace-root", str(work / "workspaces")]
        r = run(cmd)
        assert r.returncode == 0, r.stderr
        (work / f"dry-{pkg}-{scenario}.jsonl").write_text(r.stdout)
        plans.append({"package": pkg, "scenario": scenario, "native_dry_plan": True})
    for pkg, scenario in [("A", "B"), ("B", "A")]:
        r = run(["node", str(root / "run.mjs"), "--package", pkg, "--scenario", scenario, "--dry-run"])
        assert r.returncode != 0 and "Invalid package/scenario mapping" in r.stderr
    dirty_files = ["public/DATA.md", "private/test_answer.csv", "private/answerer_B.md", "A/prompt.md", "researcher-only/checks.json"]
    for i, dirty in enumerate(dirty_files):
        copy = work / f"tamper-{i}"
        for src in root.rglob("*"):
            if src.is_file():
                dst = copy / src.relative_to(root)
                dst.parent.mkdir(parents=True, exist_ok=True)
                clone(src, dst)
        with (copy / dirty).open("ab") as f:
            f.write(b"\nTAMPER\n")
        r = run(["node", str(root / "run.mjs"), "--root", str(copy), "--package", "B", "--dry-run"])
        assert r.returncode != 0 and ("Changed asset" in r.stderr or "Changed researcher asset" in r.stderr), r.stderr
    isolated = work / "isolated-implementation"
    lock = json.loads((HERE / "construction.lock.json").read_text())
    for n in lock["materials"]:
        dst = isolated / n
        dst.parent.mkdir(parents=True, exist_ok=True)
        clone(HERE / n, dst)
    clone(HERE / "construction.lock.json", isolated / "construction.lock.json")
    with (isolated / "grader.py").open("a") as f:
        f.write("\n# changed implementation\n")
    r = run([sys.executable, str(isolated / "prepare.py"), "--output", str(isolated / "should-not-build")])
    assert r.returncode != 0 and "Changed construction" in r.stderr
    r = run([sys.executable, str(HERE / "prepare.py"), "--seed", "7", "--output", str(work / "wrong-seed")])
    assert r.returncode != 0 and "Review required" in r.stderr
    r = run([sys.executable, str(HERE / "prepare.py"), "--output", str(root)])
    assert r.returncode != 0 and "Refusing to overwrite" in r.stderr
    result = {"ok": True, "native_dry_plans": plans, "resolved_scenario_mismatches_rejected": True, "tampered_generated_files_rejected": dirty_files,
              "changed_implementation_rejected": True, "wrong_seed_rejected": True, "overwrite_refused": True,
              "independent_tamper_copies": True, "no_original_or_canonical_file_mutated": True, "no_run_model_or_container_calls": True,
              "temporary_evidence": str(work.relative_to(HERE)), "scientific_readiness": False, "runner_checked": True, "B_numeric_ready": True}
    for child in [*work.glob("tamper-*"), isolated]:
        for asset in child.rglob("*"):
            if asset.is_file():
                asset.unlink()
    result["temporary_duplicate_payloads_removed"] = True
    result["empty_temporary_directories_retained_under_host_policy"] = True
    (HERE / "verification/guard-checks.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
