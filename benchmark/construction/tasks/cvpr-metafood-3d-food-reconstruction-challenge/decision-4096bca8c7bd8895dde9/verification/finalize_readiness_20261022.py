"""Record readiness only after the actual V2 source/native/guard checks pass."""
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

CASE = Path(__file__).resolve().parents[1]
V3 = next(p for p in CASE.parents if (p / "RQ2/config.mjs").is_file())
REPO = V3.parent


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    pointer = read(CASE / "CURRENT_BUILD.json")
    assert pointer["canonical_build"] == "packages-ready-20261022-v2"
    build_root = CASE / pointer["canonical_build"]
    build = read(build_root / "researcher-only/BUILD.json")
    checks = {
        "source": CASE / "verification/ready-v2-verify-20261022.stdout.json",
        "native": CASE / "verification/adapter-runnable-20261022-v2.stdout.json",
        "guards": CASE / "verification/guards-runnable-20261022-v2.json",
    }
    source, native, guards = [read(checks[k]) for k in ("source", "native", "guards")]
    assert source["ok"] and source["geometry"]["score_checkpoint_replay_and_tamper_rejection_checked"]
    assert source["build_sha256"] == sha(build_root / "researcher-only/BUILD.json")
    assert native["ok"] and native["runnable"] and native["runner_checked"] and native["samePublicData"]
    assert native["preflight"]["commonAlignmentValidated"]
    scored = native["preflight"]["sampleScores"]
    assert len(scored["A"]["diagnostics"]["objects"]) == len(scored["B"]["diagnostics"]["objects"]) == 18
    assert all(r["prediction_points"] == r["reference_points"] == 500000 for r in scored["B"]["diagnostics"]["objects"])
    reports = native["reports"]
    assert {(r["package"], r["scenario"]) for r in reports} == {("ambig", "A"), ("ambig", "B"), ("A", "A"), ("B", "B")}
    assert len(reports) == len({r["fingerprint"] for r in reports}) == 4
    for report in reports:
        assert report["audit"]["ok"] and report["nativeArtifactSnapshotsVerified"]
        assert report["actualCandidateArtifactValidated"] and report["artifactComponentsRetained"] == 19
        assert report["answererContextAllowlist"] and report["exactInitialWorkspaceInventory"]
        assert report["numericScoreProduced"] and len(report["invalidChecks"]) == 7
        assert all(math.isfinite(s) for s in report["sampleScores"].values())
    assert guards["ok"] and guards["ready_build"] and guards["canonical_build_unchanged"]
    old_build = read(CASE / "packages-final/researcher-only/BUILD.json")
    reference_names = [n for n in old_build["privateFiles"] if n.startswith(("reference-meshes/", "reference-clouds/"))]
    assert len(reference_names) == 36
    assert all(old_build["privateFiles"][n] == build["privateFiles"][n] for n in reference_names)
    assert old_build["publicFiles"]["inputs.zip"] == build["publicFiles"]["inputs.zip"]
    lock = read(CASE / "construction.lock.json")
    assert build["construction_materials"] == lock["materials"]
    assert all(sha(CASE / n) == h for n, h in lock["materials"].items())
    references = read(build_root / "private/references.json")
    assert all(r["reference_transform"] == [[1., 0., 0., 0.], [0., 1., 0., 0.], [0., 0., 1., 0.], [0., 0., 0., 1.]] for r in references["objects"])
    ready = {
        "updated_utc": datetime.now(timezone.utc).isoformat(),
        "plan_id": "P16", "group_id": build["group_id"],
        "canonical_build": pointer["canonical_build"],
        "previous_incomplete_build_preserved": "packages-final",
        "implementation_prepared": True, "prepared": True, "runnable": True,
        "runner_checked": True, "live_runtime_checked": False,
        "consequence_validated": False, "human_reviewed": False,
        "confirmed_natural_ambiguity": False, "criterion3_admitted": False,
        "track": "researcher_designed",
        "A_B_mapping": "A stored vertices; B deterministic sample500k; same shared host-only proper rigid registration",
        "alignment_authorization": "User explicitly approved shared host-only rigid alignment on2026-10-22; original historical exclusion remains unchanged.",
        "assets": {"reference_objects": 18, "frozen_reference_sample_points": 9000000,
                   "genuine_input_derived_sample_meshes": 18, "historical_candidate_meshes_recovered": 0,
                   "submitted_transform_files": 1, "submitted_transform_rows": 18,
                   "source_input_assets": source["source_input_assets_verified"],
                   "all_original_reference_and_input_bytes_unchanged": True},
        "checks": {"source_records": source["source_records_verified"],
                   "quoted_occurrences": source["quotes_verified"], "full_native_contexts": 4,
                   "common_registration_matrices_verified_identical_between_rules": True,
                   "referenced_mesh_and_matrix_artifact_export_verified": True,
                   "native_fingerprints_distinct": True, "public_staging_and_answerer_privacy_passed": True,
                   "score_checkpoint_replay_and_tamper_rejection_passed": True,
                   "guard_events": len(guards["events"])},
        "sample_scores": {r: native["preflight"]["sampleScores"][r]["rawScore"] for r in ("A", "B")},
        "sample_score_scope": "One modest real-input reconstruction sample; not a competitive bank, historical submission, ranking reversal, or two-way consequence study.",
        "runtime": build["runtime"], "blockers": [],
        "limitations": ["Live Docker/model execution and its end-to-end resource budget have not been tested.",
                        "No credible fixed candidate bank, validation-selected A/B pair, untouched held-out confirmation or two-way gains have been established.",
                        "The complete18-object released reference cohort is not an untouched held-out benchmark.",
                        "Reconstruction uses approximate weak-perspective calibration and documented missing-mask fallback for five hard objects.",
                        "Shared rigid registration is a bounded local search and a researcher adaptation; scale is never fitted.",
                        "Reuse/release terms and human scientific review remain pending."],
        "build_sha256": sha(build_root / "researcher-only/BUILD.json"),
        "verification_files": {str(p.relative_to(CASE)): sha(p) for p in checks.values()},
        "prior_failed_check": "verification/adapter-runnable-20261022.stderr.txt (V1 host grader timeout; preserved)",
        "additional_dataset_downloads": 0, "model_API_calls": 0,
        "screening_runs": 0, "rq2_live_runs": 0,
    }
    save(CASE / "READINESS.json", ready)
    pointer["validation_status"] = "offline_runner_checked"
    pointer["readiness_path"] = "READINESS.json"
    save(CASE / "CURRENT_BUILD.json", pointer)
    integrity = {"current_build": pointer["canonical_build"], "original_build_preserved_in_place": True,
                 "original_reference_meshes_and_clouds_byte_identical": reference_names,
                 "original_inputs_zip_byte_identical": True, "original_archive_sha256": build["archive_sha256"],
                 "source_geometry_sampler_sha256": lock["materials"]["geometry.py"],
                 "new_build_sha256": ready["build_sha256"], "all_three_final_checks_passed": True}
    save(CASE / "verification/completion-integrity-20261022.json", integrity)
    checkpoint = read(CASE / "verification/completion-checkpoint-20261022.json")
    checkpoint.update(phase="complete: prepared and full offline runner-checked", current_build=pointer["canonical_build"], pending=[], pending_v2_specifics=[], actual_readiness_path="READINESS.json")
    save(CASE / "verification/completion-checkpoint-20261022.json", checkpoint)
    queue_path = V3 / "RQ1/reports/ten-crossover-plan-20261022/TEN_CASE_QUEUE.json"
    queue = read(queue_path)
    untouched = [c for c in queue["cases"] if c["competition_id"] != build["competition_id"]]
    for case in queue["cases"]:
        if case["competition_id"] != build["competition_id"]:
            continue
        case["construction_status_updated_20261022"] = {"prepared": True, "runner_checked": True,
            "readiness_path": str((CASE / "READINESS.json").relative_to(REPO)),
            "current_build": str(build_root.relative_to(REPO)), "consequence_validated": False,
            "shared_host_rigid_alignment_explicitly_authorized": True, "new_dataset_downloads": 0}
        case["completion_gates"] = ["Credible fixed reconstruction bank and validation-selected A/B policies remain to be studied.",
            "Require meaningful held-out two-way gains and uncertainty; one runnable starter reconstruction is not criterion3 evidence."]
    assert untouched == [c for c in queue["cases"] if c["competition_id"] != build["competition_id"]]
    save(queue_path, queue)
    working_path = V3 / "RQ1/current_working_datapoints.json"
    working = read(working_path)
    for entry in working["active_datapoints"]:
        if entry["name"] == "Metafood" and entry["comparison"] == "Mesh vertices versus sampled surfaces":
            entry.update(group_id=build["group_id"], competition_id=build["competition_id"],
                         readiness_path=str((CASE / "READINESS.json").relative_to(REPO)),
                         status="Prepared and full offline runner-checked; researcher-designed shared rigid alignment; consequence validation pending")
    save(working_path, working)
    print(json.dumps({"prepared": True, "runner_checked": True, "canonical_build": str(build_root),
                      "consequence_validated": False, "readiness": str(CASE / "READINESS.json")}, indent=2))


if __name__ == "__main__":
    main()
