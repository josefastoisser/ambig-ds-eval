#!/usr/bin/env python3
"""Make human-review preparation queues from a finished three-stage screening run.

No LLM calls, package construction, or final dataset acceptance. Only active
decision_groups.json entries are considered; cached historical versions are ignored.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from collect_kaggle import digest, now, read_json, write_json
from screen_kaggle_v2 import contained, preparation_priority, require, validate_output


POLICY = {
    "version": "preparation-queues-v3",
    "shortlist": "completed schema-2.2/2.3 assessment with fixed-annotation/non-policy-change gates, observed human question, "
                 "RQ1 include_after_human_review, and high/medium preparation priority",
    "routing": {"ready_to_prepare": "prepare", "needs_retrieval": "retrieve",
                "needs_researcher_specification": "specify"},
    "note": "Queues are LLM recommendations requiring human review, not a final dataset. "
            "Historical verification and task-output consequences remain separate gates. "
            "Related groups can share evidence and are not independent occurrences. "
            "No filtering uses agent performance. A is the documented clarification when verified; otherwise A/B "
            "are proposed reconstruction rules. Older outputs have resolution_status=not_assessed.",
}


def select_queues(root):
    root = root.resolve()
    manifest = read_json(root / "manifest.json")
    require(manifest.get("pipeline") == "rq1-three-stage-v2", "Expected a three-stage screening run")
    require(manifest.get("status") == "complete", "Screening must finish before selecting queues")
    rows = read_json(root / "decision_groups.json")
    seen, records = set(), []
    for row in rows:
        key = (row["competition_id"], row["group_id"])
        require(key not in seen, f"Duplicate active decision group: {key}")
        seen.add(key)
        require(row["status"] == "complete", f"Incomplete assessment: {key}")
        assessment_path = contained(root, row["assessment_path"])
        evidence_path = contained(root, row["evidence_path"])
        output, bundle = read_json(assessment_path), read_json(evidence_path)
        require((output["competition_id"], output["group_id"]) == key, "Assessment/index ID mismatch")
        validate_output(3, output, bundle)  # Recheck schema and citations against original evidence.
        a = output["assessment"]
        modern = output["schema_version"] in {"2.2", "2.3"}
        priority = preparation_priority(a) if modern else "unassessed"
        shortlisted = (modern and a["human_question"]["status"] == "observed" and
                       a["rq1_recommendation"] == "include_after_human_review" and
                       priority in {"high", "medium"})
        disposition = a["reconstruction"]["status"]
        queue = POLICY["routing"].get(disposition, "hold") if shortlisted else (
            "legacy_review" if not modern else "not_shortlisted")
        records.append({
            "competition_id": key[0], "group_id": key[1],
            "evaluation_decision": a["evaluation_decision"], "queue": queue,
            "shortlisted": shortlisted, "requires_human_review": True,
            "rq1_recommendation": a["rq1_recommendation"], "preparation_priority": priority,
            "priority_reason": a.get("prioritization", {}).get("reason"),
            "fixed_annotations": a.get("prioritization", {}).get("fixed_annotations"),
            "policy_change_only": a.get("prioritization", {}).get("policy_change_only"),
            "reconstruction": disposition, "reconstruction_route": a["reconstruction"].get("route"),
            "historical_verification": a["history"].get("verification"),
            "resolution_status": a.get("resolution", {}).get("status", "not_assessed"),
            "resolution": a.get("resolution"),
            "ambiguity": a["ambiguity"]["verdict"], "consequence": a["consequence"]["status"],
            "researcher_choices": a["reconstruction"].get("researcher_choices", []),
            "missing_sources": a["reconstruction"]["missing_sources"],
            "blockers": a["reconstruction"]["matched_comparison_blockers"],
            "next_action": a["next_action"], "upstream_corrections": output["upstream_corrections"],
            "candidate_uids": bundle["decision_group"]["candidate_uids"],
            "assessment_path": str(assessment_path), "evidence_path": str(evidence_path),
            "assessment_sha256": digest(output), "evidence_sha256": digest(bundle),
        })
    records.sort(key=lambda r: ({"high": 0, "medium": 1}.get(r["preparation_priority"], 2),
                                r["competition_id"], r["group_id"]))
    summary = {
        "created_at": now(), "input": str(root), "source_revision": manifest.get("current_revision"),
        "decision_groups_sha256": digest(rows), "policy": POLICY,
        "active_groups": len(records), "shortlisted_groups": sum(r["shortlisted"] for r in records),
        "shortlisted_competitions": len({r["competition_id"] for r in records if r["shortlisted"]}),
        "queue_counts": {k: sum(r["queue"] == k for r in records)
                         for k in ["prepare", "retrieve", "specify", "hold", "not_shortlisted", "legacy_review"]},
        "rq1_review_groups": sum(r["rq1_recommendation"] == "include_after_human_review" for r in records),
        "final_dataset_accepted": 0,
    }
    return records, summary


def write_queues(output, records, summary):
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "summary.json", summary)
    for queue in summary["queue_counts"]:
        write_json(output / f"{queue}.json", [r for r in records if r["queue"] == queue])
    write_json(output / "rq1_review.json", [r for r in records
               if r["rq1_recommendation"] == "include_after_human_review"])
    columns = ["competition_id", "group_id", "evaluation_decision", "queue", "preparation_priority",
               "reconstruction", "reconstruction_route", "historical_verification", "resolution_status", "ambiguity",
               "consequence", "rq1_recommendation", "priority_reason", "next_action",
               "assessment_path", "evidence_path"]
    with (output / "queues.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Finished screen_kaggle_v2.py results folder")
    parser.add_argument("--output", type=Path, help="Default: INPUT/preparation_queues")
    args = parser.parse_args()
    output = (args.output or args.input / "preparation_queues").resolve()
    require(not args.input.resolve().is_relative_to(output), "Output cannot be the input folder or its parent")
    records, summary = select_queues(args.input)
    write_queues(output, records, summary)
    print(f"Preparation queues: {output}")
    print(f"{summary['shortlisted_groups']} shortlisted groups; {summary['queue_counts']}")
    print("Human review and empirical validation are required before final dataset inclusion.")


if __name__ == "__main__":
    main()
