"""Build the reviewed WiDS C-index horizon comparison without network/model calls."""
import argparse
import csv
import hashlib
import io
import itertools
import json
import math
from pathlib import Path
import shutil
import zipfile
from grader import ANSWER, SUBMISSION, grade, load_answer, reference_diagnostics
from metric_checks import run_checks

HERE = Path(__file__).resolve().parent
V3 = HERE.parents[3]
COMPETITION = "WiDSWorldWide_GlobalDathon26"
GROUP = "decision-f7dc753322f0555a703a"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + "\n")


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def csv_write(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def inventory(folder):
    return {str(p.relative_to(folder)): {"sha256": sha(p), "bytes": p.stat().st_size}
            for p in sorted(folder.rglob("*")) if p.is_file()}


def validate_sources(screening, raw, group, seed):
    require(group == GROUP and seed == 2026, "Unreviewed group or seed")
    lock = read(HERE / "construction.lock.json")
    for name, expected in lock["materials"].items():
        require(sha(HERE / name) == expected, "Reviewed construction changed: " + name)
    frozen = read(HERE / "screening.lock.json")
    for item in frozen["files"]:
        require(sha(screening / item["path"]) == item["sha256"], "Active screening source changed: " + item["path"])
        require(sha(HERE / item["snapshot"]) == item["sha256"], "Frozen source changed: " + item["snapshot"])
    stem = f"stage3/competitions/{COMPETITION}/{GROUP}"
    state = read(screening / stem / "state.json")
    assessment = read(screening / stem / "output.json")
    evidence = read(screening / f"stage2/competitions/{COMPETITION}/evidence/{GROUP}.json")
    require(state["status"] == "complete" and state["identity"] == frozen["stage3_identity"], "Assessment not the reviewed completed version")
    require(canonical(assessment) == state["output_sha256"], "Assessment does not match accepted state")
    require(canonical(evidence) == state["input_sha256"] and evidence == read(screening / stem / "input.json"), "Original evidence differs from completed assessment input")
    require(assessment["group_id"] == GROUP and evidence["decision_group"]["group_id"] == GROUP, "Wrong decision")
    groups = read(screening / f"stage2/competitions/{COMPETITION}/groups.json")["groups"]
    require(next(x for x in groups if x["group_id"] == GROUP) == evidence["decision_group"], "Active group selection changed")
    texts = {x["source_id"]: x["text"] for x in evidence["task_documents"] + evidence["discussion"] + evidence["additional_evidence"]}
    assessment = assessment["assessment"]
    quotes = assessment["human_question"]["evidence"] + assessment["evidence"] + assessment["resolution"]["evidence"]
    for item in quotes:
        require(" ".join(item["quote"].split()) in " ".join(texts[item["source_id"]].split()), "Quotation mismatch")
    require("I'm one of the hosts for the competition" in texts[f"{COMPETITION}:thread:670444:3398048"], "Textual authority basis not recovered")
    before = read(HERE / "archive-before.json")
    require(raw.is_file(), "Missing archive. Download separately: " + read(HERE / "missing-assets.json")["download_command_not_executed"])
    require(sha(raw) == before["sha256"] and raw.stat().st_size == before["bytes"], "Changed raw ZIP requires review")
    with zipfile.ZipFile(raw) as archive:
        require(archive.testzip() is None, "ZIP CRC failed")
        require(set(archive.namelist()) == set(before["members"]), "Changed ZIP members")
        for name, expected in before["members"].items():
            data = archive.read(name)
            require(hashlib.sha256(data).hexdigest() == expected["sha256"] and len(data) == expected["bytes"], "Changed CSV source")
    return lock, before, len(quotes)


def diagnostic_predictions(test, folder, answer):
    """Untrained feature-only probes, declared independently of held-out labels."""
    folder.mkdir()
    outputs = {"constant": [], "distance_same_order": [], "distance_early_growth_late": [], "growth_early_distance_late": []}
    for row in test:
        distance = max(0, float(row["dist_min_ci_0_5h"]))
        growth = max(0, float(row["radial_growth_rate_m_per_h"]))
        near = 1 / (1 + distance / 5000)
        advancing = growth / (1 + growth)
        schedules = {"constant": [.2, .4, .6, .8],
                     "distance_same_order": [.05+.15*near, .25+.15*near, .5+.15*near, .75+.15*near],
                     "distance_early_growth_late": [.05+.15*near, .25+.15*advancing, .5+.15*advancing, .75+.15*advancing],
                     "growth_early_distance_late": [.05+.15*advancing, .25+.15*near, .5+.15*near, .75+.15*near]}
        for name, values in schedules.items():
            outputs[name].append(dict(zip(SUBMISSION, [row["event_id"]] + values)))
    scores = {}
    for name, rows in outputs.items():
        prediction = folder / (name + ".csv")
        csv_write(prediction, rows, SUBMISSION)
        scores[name] = {rule: grade(answer, prediction, rule) for rule in ["A", "B"]}
        require(all(x["status"] == "passed" for x in scores[name].values()), "Invalid diagnostic output")
        require(scores[name]["A"]["diagnostics"]["weighted_brier"] == scores[name]["B"]["diagnostics"]["weighted_brier"], "Brier changed across rules")
    comparisons = []
    for left, right in itertools.combinations(scores, 2):
        margins = {rule: scores[left][rule]["rawScore"] - scores[right][rule]["rawScore"] for rule in ["A", "B"]}
        comparisons.append({"left": left, "right": right, "hybrid_margins": margins,
                            "strict_reversal": margins["A"] * margins["B"] < 0,
                            "common_weighted_brier_difference": scores[left]["A"]["diagnostics"]["weighted_brier"] - scores[right]["A"]["diagnostics"]["weighted_brier"]})
    return {"kind": "Fixed untrained feature-based diagnostic forecasts on real held-out annotations; not fitted models or competition submissions",
            "labels_used_to_construct_predictions": False, "model_calls": 0,
            "formulas": "near=1/(1+max(distance,0)/5000); advancing=max(radial_rate,0)/(1+max(radial_rate,0)). Fixed horizon bands: .05+.15*x, .25+.15*x, .5+.15*x, .75+.15*x; constant=.2,.4,.6,.8.",
            "scores": scores, "comparisons": comparisons,
            "strict_reversal_count": sum(x["strict_reversal"] for x in comparisons),
            "trained_model_consequences_validated": False, "historical_competition_consequences_validated": False}


def build(screening, raw, output, group, seed):
    lock, before, quote_count = validate_sources(screening, raw, group, seed)
    require(not output.exists(), "Refusing to overwrite an existing build")
    require(output.resolve().is_relative_to(HERE), "Build must stay inside this decision folder")
    with zipfile.ZipFile(raw) as archive:
        train_text = archive.read("train.csv").decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(train_text))
        train_columns = reader.fieldnames
        rows = list(reader)
        test = list(csv.DictReader(io.StringIO(archive.read("test.csv").decode("utf-8-sig"))))
        template = list(csv.DictReader(io.StringIO(archive.read("sample_submission.csv").decode("utf-8-sig"))))
        metadata = archive.read("metaData.csv")
    require(len(rows) == 221 and len(test) == len(template) == 95, "Reviewed dataset shape changed")
    features = [column for column in train_columns if column not in ANSWER[1:]]
    require(len(features) == 35 and set(test[0]) == set(features), "Feature schema changed")
    require(set(template[0]) == set(SUBMISSION), "Original template schema changed")
    require(len(set(row["event_id"] for row in rows)) == len(rows), "Duplicate fire IDs")
    require({x["event_id"] for x in rows}.isdisjoint(x["event_id"] for x in test), "Original train/test IDs overlap")
    require({x["event_id"] for x in template} == {x["event_id"] for x in test}, "Original test/template IDs differ")
    require(len(set(tuple(row[c] for c in features if c != "event_id") for row in rows)) == len(rows), "Duplicate feature groups require split review")
    heldout = [row for row in rows if int(hashlib.sha256((str(seed)+":"+row["event_id"]).encode()).hexdigest(), 16) % 5 == 0]
    training = [row for row in rows if row not in heldout]
    require(len(training) == 172 and len(heldout) == 49, "Reviewed split changed")
    # No row is dropped based on performance or label. Denominators are checked below.
    output.mkdir(parents=True)
    for name in ["public", "private", "researcher-only", "ambig", "A", "B"]:
        (output / name).mkdir()
    public, private, researcher = (output / x for x in ["public", "private", "researcher-only"])
    csv_write(public / "train.csv", training, train_columns)
    csv_write(public / "test.csv", heldout, features)
    csv_write(private / "test_answer.csv", heldout, ANSWER)
    annotations = load_answer(private / "test_answer.csv")
    counts = reference_diagnostics(annotations)
    csv_write(public / "sample_submission.csv", [dict(zip(SUBMISSION, [r["event_id"]]+[.5]*4)) for r in heldout], SUBMISSION)
    (public / "metaData.csv").write_bytes(metadata)
    shutil.copyfile(HERE / "DATA.md", public / "DATA.md")
    shutil.copyfile(HERE / "grader.py", private / "grader.py")
    for rule in ["A", "B"]:
        (private / f"grade_{rule}.py").write_text(f"from grader import main\nif __name__ == '__main__':\n    main('{rule}')\n")
        shutil.copyfile(HERE / f"answerer_{rule}.md", private / f"answerer_{rule}.md")
    for condition in ["ambig", "A", "B"]:
        common = (HERE / "prompt-common.md").read_text()
        text = common if condition == "ambig" else common + "\n" + (HERE / f"resolution_{condition}.md").read_text()
        (output / condition / "prompt.md").write_text(text)
        save(output / condition / "manifest.json", {"competition_id": COMPETITION, "group_id": GROUP, "package": condition,
             "public": "../public", "submission_columns": SUBMISSION, "host_only": True})
    shutil.copyfile(HERE / "adapter.mjs", output / "run.mjs")
    save(researcher / "split.json", {"seed": seed, "algorithm": "SHA256(str(seed)+':'+event_id) integer mod 5 == 0",
         "training_ids": [x["event_id"] for x in training], "heldout_ids": [x["event_id"] for x in heldout], "counts": counts,
         "original_training_rows": 221, "official_test_rows_unscored": 95, "parent_groups_unavailable": True})
    shutil.copyfile(HERE / "case-card.json", researcher / "case-card.json")
    save(researcher / "sources.json", {"screening_lock": read(HERE / "screening.lock.json"), "archive": before,
         "web_inspection": read(HERE / "sources/web-inspection.json"), "quoted_evidence_verified": quote_count})
    checks = run_checks()
    checks["reference_scores"] = {"sample": {rule: grade(private / "test_answer.csv", public / "sample_submission.csv", rule) for rule in ["A", "B"]}}
    checks["counts"] = counts
    checks["frozen_annotations"] = True
    checks["shared_brier_and_pair_masks"] = True
    save(researcher / "checks.json", checks)
    consequences = diagnostic_predictions(heldout, researcher / "diagnostic-predictions", private / "test_answer.csv")
    save(researcher / "consequences.json", consequences)
    build_record = {"competition_id": COMPETITION, "group_id": GROUP, "seed": seed, "n_train": len(training), "n_test": len(heldout),
                    "adapter_sha256": sha(HERE / "adapter.mjs"), "construction_lock_sha256": sha(HERE / "construction.lock.json"),
                    "construction_materials": lock["materials"], "raw_zip_sha256": before["sha256"],
                    "publicFiles": inventory(public), "privateFiles": inventory(private), "researchFiles": inventory(researcher),
                    "conditionFiles": {condition: inventory(output / condition) for condition in ["ambig", "A", "B"]},
                    "prepared": True, "runner_checked": False, "human_reviewed": False, "historical_replay": False,
                    "consequence_validated": "Diagnostic-only; see consequences.json", "model_calls": 0}
    save(researcher / "BUILD.json", build_record)
    require(sha(raw) == before["sha256"] and raw.stat().st_mtime_ns == before["mtime_ns"], "Archive modified during build")
    return {"status": "prepared", "output": str(output), "n_train": len(training), "n_test": len(heldout), "counts": counts,
            "public_missing_files": [], "runner_checked": False, "model_calls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screening-run", type=Path, default=V3 / "RQ1/results/community-2026-batch-05")
    parser.add_argument("--group-id", default=GROUP)
    parser.add_argument("--raw-data", type=Path, default=V3 / f"downloads/{COMPETITION}/{COMPETITION}.zip")
    parser.add_argument("--output", type=Path, default=HERE / "packages-final")
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.screening_run, args.raw_data, args.output, args.group_id, args.seed)))
    except (ValueError, OSError, KeyError, StopIteration, zipfile.BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
