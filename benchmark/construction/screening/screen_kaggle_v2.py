#!/usr/bin/env python3
"""RQ1: screen threads, group competition questions, assess each decision group."""
from __future__ import annotations

import argparse
import csv
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from collect_kaggle import append_json, digest, lock_folder, now, read_json, safe_name, write_json

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def enum(value, choices, label):
    require(isinstance(value, str) and value in choices.split("|"), f"Invalid {label}")


def keys(value, names, label):
    require(isinstance(value, dict), f"{label} must be an object")
    missing = set(names.split()) - value.keys()
    require(not missing, f"{label} missing fields: {','.join(sorted(missing))}")


def array(value, label, strings=False):
    require(isinstance(value, list), f"{label} must be an array")
    if strings:
        require(all(isinstance(x, str) for x in value), f"{label} must contain strings")


def source_map(payload):
    return {s["source_id"]: s["text"] for s in payload["task_documents"] + payload["discussion"]}


def evidence(items, sources, label):
    array(items, label)
    for item in items:
        keys(item, "source_id quote", label)
        require(item["source_id"] in sources, f"{label}: unknown source ID")
        quote = item["quote"]
        require(isinstance(quote, str) and bool(quote.strip()), f"{label}: empty quote")
        # Allow whitespace normalization, but never invented wording or ellipses.
        clean = lambda value: re.sub(r"\s+", " ", value).strip()
        require(clean(quote) in clean(sources[item["source_id"]]), f"{label}: quote not found in source")


def validate_legacy_output(stage, output, payload, legacy_assessment=True):
    require(isinstance(output, dict), "Response must be a JSON object")
    require(output.get("schema_version") == "1.0", "Wrong schema version")
    require(output.get("competition_id") == payload["competition_id"], "Wrong competition ID")
    sources = source_map(payload)
    if stage == 1:
        keys(output, "schema_version competition_id decision coverage_limitations candidates exclusion_summary", "stage1")
        enum(output["decision"], "candidate_found|no_candidate_found|insufficient_input", "decision")
        array(output["coverage_limitations"], "coverage_limitations", True)
        array(output["candidates"], "candidates")
        ids = []
        for candidate in output["candidates"]:
            keys(candidate, "candidate_id evaluation_decision type_tags human_question why_in_scope alternatives_explicitly_mentioned reply_evidence task_evidence context_flags stage2_question", "candidate")
            require(isinstance(candidate["candidate_id"], str) and candidate["candidate_id"], "Missing candidate ID")
            ids.append(candidate["candidate_id"])
            for key in ("evaluation_decision", "why_in_scope", "stage2_question"):
                require(isinstance(candidate[key], str) and candidate[key].strip(), f"Invalid {key}")
            for key in ("type_tags", "alternatives_explicitly_mentioned", "context_flags"):
                array(candidate[key], key, True)
            for value in candidate["type_tags"]:
                enum(value, "coverage|matching|metric|aggregation|other", "type tag")
            for value in candidate["context_flags"]:
                enum(value, "answered|possibly_already_documented|possible_bug|possible_rule_change|unclear_history", "context flag")
            for key in ("human_question", "reply_evidence", "task_evidence"):
                evidence(candidate[key], sources, key)
            discussion_ids = {x["source_id"] for x in payload["discussion"]}
            require(bool(candidate["human_question"]), "Candidate needs a human question")
            require(all(x["source_id"] in discussion_ids for x in candidate["human_question"]), "Question must cite a discussion")
        require(len(ids) == len(set(ids)), "Duplicate candidate IDs")
        require((output["decision"] == "candidate_found") == bool(ids), "Decision/candidate contradiction")
    else:
        keys(output, "schema_version competition_id assessments stage1_corrections", "stage2")
        array(output["assessments"], "assessments")
        array(output["stage1_corrections"], "stage1_corrections", True)
        expected = {x["candidate_id"] for x in payload["stage1_output"]["candidates"]}
        received = []
        for item in output["assessments"]:
            keys(item, "candidate_id evaluation_decision pre_clarification_point evidence history ambiguity reconstruction consequence rq1_recommendation next_action", "assessment")
            received.append(item["candidate_id"])
            evidence(item["evidence"], sources, "evidence")
            keys(item["history"], "before reply classification", "history")
            array(item["history"]["classification"], "classification", True)
            for value in item["history"]["classification"]:
                enum(value, "unresolved_specification|already_specified|bug|rule_change|conflicting_instructions|out_of_scope|uncertain_history", "history classification")
            a = item["ambiguity"]
            keys(a, "verdict reason interpretations", "ambiguity")
            enum(a["verdict"], "supported|not_supported|insufficient_evidence", "ambiguity verdict")
            array(a["interpretations"], "interpretations")
            alt_ids = []
            for alternative in a["interpretations"]:
                keys(alternative, "id rule basis support_source_ids why_compatible", "interpretation")
                alt_ids.append(alternative["id"])
                enum(alternative["basis"], "explicit_in_sources|inferred_from_sources", "interpretation basis")
                array(alternative["support_source_ids"], "support_source_ids", True)
                require(all(s in sources for s in alternative["support_source_ids"]), "Unknown interpretation source")
                require(isinstance(alternative["rule"], str) and alternative["rule"].strip(), "Empty rule")
            require(len(set(alt_ids)) == len(alt_ids), "Duplicate interpretation IDs")
            if a["verdict"] == "supported":
                require(len(alt_ids) >= 2 and bool(item["evidence"]), "Supported ambiguity needs two rules and evidence")
            r = item["reconstruction"]
            keys(r, "status ambiguous_package resolved_addition matched_comparison_blockers missing_sources", "reconstruction")
            enum(r["status"], "historical_material_available|discussion_grounded_reconstruction|insufficient_evidence|requires_artificial_removal|not_applicable" if legacy_assessment else
                 "ready_to_prepare|needs_retrieval|needs_researcher_specification|exclude", "reconstruction status")
            array(r["matched_comparison_blockers"], "blockers", True)
            array(r["missing_sources"], "missing_sources", True)
            c = item["consequence"]
            keys(c, "status mechanism evidence_or_witness empirical_check", "consequence")
            enum(c["status"], "demonstrated_on_task_outputs|illustrative_witness_only|plausible_unverified|not_established|rules_order_equivalent|not_assessable", "consequence status")
            enum(item["rq1_recommendation"], "include_after_human_review|exclude|needs_evidence", "RQ1 recommendation")
            if legacy_assessment:
                keys(item, "pilot_recommendation", "assessment")
                enum(item["pilot_recommendation"], "candidate_for_preparation|needs_evidence|exclude", "pilot recommendation")
                if item["rq1_recommendation"] == "include_after_human_review":
                    require(a["verdict"] == "supported", "RQ1 inclusion requires supported ambiguity")
                if item["pilot_recommendation"] == "candidate_for_preparation":
                    require(a["verdict"] == "supported" and r["status"] in {"historical_material_available", "discussion_grounded_reconstruction"}
                            and c["status"] in {"demonstrated_on_task_outputs", "illustrative_witness_only", "plausible_unverified"}, "Pilot recommendation contradicts assessment")
        require(len(received) == len(set(received)) and set(received) == expected, "Stage 2 must assess every Stage 1 candidate exactly once")
    return output


def redact(value, secret):
    if isinstance(value, str):
        return value.replace(secret, "[REDACTED]") if secret else value
    if isinstance(value, dict):
        return {k: redact(v, secret) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, secret) for v in value]
    return value


def parse_json_response(content):
    text = content.strip()
    match = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", text, re.IGNORECASE | re.DOTALL)
    if match:
        text = match.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError("Model response is not a JSON object") from error


class Client:
    def __init__(self, base_url, key, timeout):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.key, self.timeout = key, timeout

    def __call__(self, body):
        request = urllib.request.Request(self.url, json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.key})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout, context=ssl.create_default_context()) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            # Status is enough to diagnose auth/rate/context failures without logging headers.
            raise RuntimeError(f"HTTP {error.code}") from None
        except urllib.error.URLError:
            raise RuntimeError("Transport failure") from None


def _invoke_version(stage, payload, prompt, folder, args, client, secret):
    input_text = json.dumps(payload, ensure_ascii=False)
    identity = digest({"stage": stage, "payload": payload, "prompt": prompt, "model": args.model,
                       "base_url": args.base_url, "json_mode": args.json_mode})
    state_path = folder / "state.json"
    if state_path.exists():
        state = read_json(state_path)
        require(state["identity"] == identity, "Stage input changed; choose a fresh output folder")
        if state["status"] == "complete":
            output = read_json(folder / "output.json")
            require(digest(output) == state["output_sha256"], "Cached output hash mismatch")
            return validate_output(stage, output, payload), state
        if state["status"] == "failed" and not args.retry_failed:
            return None, state
    write_json(folder / "input.json", payload)
    state = {"identity": identity, "stage": stage, "updated_at": now()}
    if len(input_text) + len(prompt) > args.max_input_chars:
        state.update(status="oversized", characters=len(input_text) + len(prompt))
        write_json(state_path, state)
        return None, state
    if args.dry_run:
        state.update(status="dry_run", characters=len(input_text) + len(prompt))
        write_json(state_path, state)
        return None, state
    prior_error = None
    for retry in range(args.retries):
        attempt = folder / "calls" / (dt_stamp() + "-" + uuid.uuid4().hex[:10])
        # Fresh conversation on every call; Stage 2 sees only its explicit input,
        # never a reused assistant conversation or any hidden reasoning.
        messages = [{"role": "system", "content": prompt}, {"role": "user", "content": input_text}]
        if prior_error:
            messages.append({"role": "user", "content": "A previous independent response failed output validation: " + prior_error + ". Return a complete valid JSON object grounded in the sources."})
        body = {"model": args.model, "messages": messages}
        if args.json_mode:
            body["response_format"] = {"type": "json_object"}
        write_json(attempt / "request.json", body)
        started = time.monotonic()
        try:
            response = redact(client(body), secret)
            write_json(attempt / "response.json", response)
            choice = response["choices"][0]
            require(choice.get("finish_reason") in (None, "stop"), "Incomplete or refused model response")
            content = choice["message"]["content"]
            require(isinstance(content, str), "Response content must be text")
            output = validate_output(stage, parse_json_response(content), payload)
            if stage == 3:
                require(output["schema_version"] == "2.3", "New Stage 3 calls require schema 2.3")
            write_json(attempt / "validation.json", {"valid": True, "elapsed_seconds": time.monotonic() - started})
            write_json(folder / "output.json", output)
            state.update(status="complete", updated_at=now(), accepted_call=attempt.name,
                         output_sha256=digest(output))
            write_json(state_path, state)
            return output, state
        except Exception as error:
            # Validation messages are ours; arbitrary transport exceptions are not logged verbatim.
            prior_error = str(error)[:400] if type(error) in (ValueError, RuntimeError) else type(error).__name__
            prior_error = redact(prior_error, secret)
            write_json(attempt / "validation.json", {"valid": False, "error": prior_error,
                                                      "error_type": type(error).__name__,
                                                      "elapsed_seconds": time.monotonic() - started})
            state.update(status="failed", last_error=prior_error, updated_at=now())
            write_json(state_path, state)
            if retry + 1 < args.retries:
                time.sleep(min(2 ** (retry + 1), 20))
    return None, state


def dt_stamp():
    return now().replace(":", "").replace("+", "_")


def contained(root, relative):
    path = (root / relative).resolve()
    require(path.is_relative_to(root.resolve()), "Source path escapes collection folder")
    return path






def load_env(path):
    # Optional local execution convenience. Values are never copied into artifacts.
    values = dict(os.environ)
    if path:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("export "):
                line = line[7:]
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key.strip() in {"OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL_NAME"}:
                values.setdefault(key.strip(), value.strip().strip("\"'"))
    return values


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, help="Collector output directory; required except with --stage3-only")
    p.add_argument("--output", type=Path, required=True, help="Three-stage analysis directory; unchanged stages resume, changed stages get new versions")
    p.add_argument("--stage3-only", action="store_true", help="Reassess existing decision_groups.json using saved evidence; never read the live collection")
    p.add_argument("--prompts", type=Path, default=ROOT / "prompts")
    p.add_argument("--env-file", type=Path, help="Optional local config; existing environment variables take precedence")
    p.add_argument("--model", help="Defaults to OPENAI_MODEL_NAME; identical for all three stages")
    p.add_argument("--competition-ids", nargs="+", default=[], help="Restrict to collected competition IDs")
    p.add_argument("--reuse-stage1", type=Path, action="append", default=[], help="Import matching legacy Stage 1 screens; repeat for multiple roots")
    p.add_argument("--allow-partial-grouping", action="store_true", help="Exploratory override; default waits for all collected Stage 1 threads")
    p.add_argument("--base-url", help="Defaults to OPENAI_BASE_URL, e.g. an OpenAI-compatible marketplace /v1 endpoint")
    p.add_argument("--json-mode", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--max-threads", type=int, default=0, help="0 = all; start with a small pilot")
    p.add_argument("--max-input-chars", type=int, default=200000, help="Oversized inputs are flagged, never truncated")
    p.add_argument("--negative-review-fraction", type=float, default=0.1)
    p.add_argument("--retries", type=int, default=3, help="Maximum calls per stage per invocation")
    p.add_argument("--retry-failed", action="store_true", help="Explicitly authorize new attempts for previously failed stages")
    p.add_argument("--timeout", type=float, default=180)
    p.add_argument("--dry-run", action="store_true", help="Prepare inputs without model calls; matching cached/imported outputs may feed later stages")
    return p


def main():
    args = parser().parse_args()
    require(args.retries >= 1 and args.max_threads >= 0 and args.max_input_chars > 0 and args.timeout > 0, "Invalid limits")
    require(0 <= args.negative_review_fraction <= 1, "Review fraction must be between 0 and 1")
    env = load_env(args.env_file)
    args.model = args.model or env.get("OPENAI_MODEL_NAME")
    args.base_url = args.base_url or env.get("OPENAI_BASE_URL")
    require(bool(args.model) and bool(args.base_url), "Set --model/--base-url or OPENAI_MODEL_NAME/OPENAI_BASE_URL")
    url = urllib.parse.urlsplit(args.base_url)
    require(url.scheme == "https" or (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1"}), "Use HTTPS except for local test endpoints")
    require(not url.username and not url.password and not url.query and not url.fragment, "Endpoint must not contain credentials, query parameters, or fragment")
    secret = env.get("OPENAI_API_KEY", "")
    require(args.dry_run or bool(secret), "OPENAI_API_KEY is required")
    args.output = args.output.resolve()
    if args.stage3_only:
        require(not args.competition_ids and not args.max_threads, "Stage-3-only mode reuses the whole saved selection; omit selection filters")
    else:
        require(args.input is not None, "--input is required unless using --stage3-only")
        args.input = args.input.resolve()
        require(not args.output.is_relative_to(args.input) and not args.input.is_relative_to(args.output), "Keep analysis and collection in separate folders")
    with lock_folder(args.output):
        runner = reassess_saved if args.stage3_only else screen
        return runner(args, Client(args.base_url, secret, args.timeout), secret)


# Three-stage grouping and assessment preserve the existing Stage 1 contract.

PROMPTS = ("01_screen_evaluation_questions.txt", "02_group_evaluation_decisions.txt",
           "03_assess_decision_group.txt")


def all_sources(payload):
    result = {}
    for record in (payload.get("task_documents", []) + payload.get("discussion", [])
                   + payload.get("additional_evidence", [])):
        keys(record, "source_id text", "source record")
        require(isinstance(record["source_id"], str) and bool(record["source_id"]), "Missing source ID")
        require(isinstance(record["text"], str), "Invalid source text")
        require(record["source_id"] not in result or result[record["source_id"]] == record, "Conflicting source IDs")
        result[record["source_id"]] = record
    return result


def validate_output(stage, output, payload):
    if stage == 1:
        return validate_legacy_output(1, output, payload)
    keys(output, "schema_version competition_id", "output")
    require(output["schema_version"] in ({"2.0", "2.1", "2.2", "2.3"} if stage == 3 else {"2.0"}), "Wrong schema version")
    require(output["competition_id"] == payload["competition_id"], "Wrong competition ID")
    if stage == 2:
        keys(output, "groups unassigned_candidates grouping_notes", "grouping output")
        array(output["groups"], "groups")
        array(output["unassigned_candidates"], "unassigned_candidates")
        array(output["grouping_notes"], "grouping_notes", True)
        candidates = {c["candidate_uid"] for c in payload["candidates"]}
        threads = {t["thread_id"] for t in payload["thread_inventory"]}
        docs = {d["source_id"] for d in payload["document_inventory"]}
        assigned, group_ids = set(), []
        for group in output["groups"]:
            keys(group, "group_id evaluation_decision candidate_uids historical_period additional_thread_ids document_source_ids uncertainty_notes missing_evidence", "group")
            safe_name(group["group_id"])
            group_ids.append(group["group_id"])
            require(isinstance(group["evaluation_decision"], str) and group["evaluation_decision"].strip(), "Empty decision")
            for key in ("candidate_uids", "additional_thread_ids", "document_source_ids", "uncertainty_notes", "missing_evidence"):
                array(group[key], key, True)
                require(len(group[key]) == len(set(group[key])), f"Duplicates in {key}")
            require(bool(group["candidate_uids"]) and set(group["candidate_uids"]) <= candidates, "Unknown/empty candidate references")
            require(set(group["additional_thread_ids"]) <= threads, "Unknown related thread ID")
            require(set(group["document_source_ids"]) <= docs, "Unknown document reference")
            keys(group["historical_period"], "start end description", "historical_period")
            for key in ("start", "end"):
                require(group["historical_period"][key] is None or isinstance(group["historical_period"][key], str), "Invalid period date")
            require(isinstance(group["historical_period"]["description"], str), "Missing historical period description")
            assigned.update(group["candidate_uids"])
        require(len(group_ids) == len(set(group_ids)), "Duplicate group IDs")
        unassigned = []
        for item in output["unassigned_candidates"]:
            keys(item, "candidate_uid reason", "unassigned candidate")
            require(item["candidate_uid"] in candidates and isinstance(item["reason"], str) and item["reason"].strip(), "Invalid unassigned candidate")
            unassigned.append(item["candidate_uid"])
        require(len(unassigned) == len(set(unassigned)), "Duplicate unassigned candidate")
        require(not assigned.intersection(unassigned), "Candidate both grouped and unassigned")
        require(assigned | set(unassigned) == candidates, "Every candidate must be grouped or explicitly marked for review")
    elif stage == 3:
        keys(output, "group_id assessment upstream_corrections", "assessment output")
        require(output["group_id"] == payload["decision_group"]["group_id"], "Wrong decision group")
        array(output["upstream_corrections"], "upstream_corrections", True)
        item = output["assessment"]
        keys(item, "group_id human_question", "assessment")
        require(item["group_id"] == output["group_id"], "Assessment group ID mismatch")
        question = item["human_question"]
        keys(question, "status summary evidence", "human_question")
        enum(question["status"], "observed|not_verified", "human question status")
        require(isinstance(question["summary"], str), "Invalid human question summary")
        evidence(question["evidence"], {k: r["text"] for k, r in all_sources(payload).items()}, "human question evidence")
        discussion_ids = {r["source_id"] for r in payload["discussion"]}
        require(all(r["source_id"] in discussion_ids for r in question["evidence"]), "Human question must cite discussion")
        if question["status"] == "observed":
            require(bool(question["evidence"]), "Observed question needs source evidence")
        converted = copy.deepcopy(item)
        converted["candidate_id"] = converted.pop("group_id")
        converted.pop("human_question")
        converted_payload = dict(payload, task_documents=payload["task_documents"] + payload["additional_evidence"],
                                 stage1_output={"candidates": [{"candidate_id": output["group_id"]}]})
        validate_legacy_output(2, {"schema_version": "1.0", "competition_id": output["competition_id"],
                                  "assessments": [converted], "stage1_corrections": output["upstream_corrections"]}, converted_payload,
                               legacy_assessment=output["schema_version"] == "2.0")
        if item["rq1_recommendation"] == "include_after_human_review":
            require(question["status"] == "observed", "Inclusion requires an observed question")
            require("out_of_scope" not in item["history"]["classification"], "RQ1 inclusion must be in scope")
        if output["schema_version"] == "2.3":
            resolution = item.get("resolution")
            keys(resolution, "status rule evidence authority_basis date", "resolution")
            enum(resolution["status"], "authoritative_clarification|no_verified_clarification", "resolution status")
            evidence(resolution["evidence"], {k: r["text"] for k, r in all_sources(payload).items()}, "resolution evidence")
            alternatives = {a["id"]: a for a in item["ambiguity"]["interpretations"]}
            require(set(alternatives) <= {"A", "B"}, "Interpretation labels must be A/B")
            require(resolution["date"] is None or isinstance(resolution["date"], str) and resolution["date"].strip(),
                    "Invalid resolution date")
            if resolution["status"] == "authoritative_clarification":
                require(bool(resolution["evidence"]) and all(e["source_id"] in discussion_ids for e in resolution["evidence"]),
                        "Authoritative clarification needs cited discussion evidence")
                require(isinstance(resolution["authority_basis"], str) and resolution["authority_basis"].strip(),
                        "Authoritative clarification needs an authority basis")
                require("A" in alternatives and resolution["rule"] == alternatives["A"]["rule"] and
                        alternatives["A"]["basis"] == "explicit_in_sources",
                        "A must equal the documented clarification")
                require(all(e["source_id"] in alternatives["A"]["support_source_ids"] for e in resolution["evidence"]),
                        "A must cite its clarification sources")
            else:
                require(all(resolution[k] is None for k in ("rule", "authority_basis", "date")) and
                        not resolution["evidence"], "Unverified resolution must not claim an authoritative rule")
        if output["schema_version"] in {"2.1", "2.2", "2.3"}:
            keys(item["history"], "verification", "history")
            enum(item["history"]["verification"], "verified|partial|unknown", "historical verification")
            r, p = item["reconstruction"], item.get("prioritization")
            keys(r, "route researcher_choices", "reconstruction")
            enum(r["route"], "historical|discussion_grounded|researcher_intervention|undetermined", "reconstruction route")
            array(r["researcher_choices"], "researcher choices", True)
            keys(p, "alternatives_supported operationalizable isolatable reason", "prioritization")
            for key in ("alternatives_supported", "operationalizable", "isolatable"):
                require(type(p[key]) is bool, f"{key} must be boolean")
            require(isinstance(p["reason"], str) and p["reason"].strip(), "Prioritization needs a reason")
            if output["schema_version"] in {"2.2", "2.3"}:
                keys(p, "fixed_annotations policy_change_only", "prioritization")
                for key in ("fixed_annotations", "policy_change_only"):
                    require(type(p[key]) is bool, f"{key} must be boolean")
                if not p["fixed_annotations"] or p["policy_change_only"]:
                    require(r["status"] == "exclude", "Reference-construction and policy-change-only cases cannot enter the benchmark")
            if p["alternatives_supported"]:
                alternatives = item["ambiguity"]["interpretations"]
                require(len(alternatives) >= 2 and all(a["support_source_ids"] for a in alternatives),
                        "Supported alternatives need at least two sourced rules")
            if r["route"] == "historical":
                require(item["history"]["verification"] == "verified", "Historical route requires verified history")
            if r["route"] == "researcher_intervention" or r["status"] == "needs_researcher_specification":
                require(bool(r["researcher_choices"]), "Researcher specifications must name their choices")
            if r["status"] == "needs_retrieval":
                require(bool(r["missing_sources"]), "Retrieval disposition needs specific missing sources")
            if r["status"] == "ready_to_prepare":
                require(item["rq1_recommendation"] == "include_after_human_review" and
                        preparation_priority(item) == "high" and r["route"] != "undetermined" and
                        not r["matched_comparison_blockers"] and
                        all(isinstance(r[k], str) and r[k].strip() for k in ("ambiguous_package", "resolved_addition")),
                        "Ready preparation requires a sourced question, isolated alternatives, consequence, route and specified pair")
            if "out_of_scope" in item["history"]["classification"]:
                require(r["status"] == "exclude", "Out-of-scope cases cannot enter the benchmark")
    else:
        raise ValueError("Unknown stage")
    return output


def preparation_priority(assessment):
    """Preparation potential, not historical confidence or empirical validity."""
    if assessment["reconstruction"]["status"] == "exclude":
        return "excluded"
    p = assessment["prioritization"]
    if p.get("fixed_annotations") is False or p.get("policy_change_only") is True:
        return "excluded"
    consequential = assessment["consequence"]["status"] in {
        "demonstrated_on_task_outputs", "illustrative_witness_only", "plausible_unverified"}
    if p["alternatives_supported"] and consequential:
        return "high" if p["operationalizable"] and p["isolatable"] else "medium"
    return "low"


def identity_for(stage, payload, prompt, args):
    # Deliberately preserves legacy Stage 1 identities, including the endpoint.
    return digest({"stage": stage, "payload": payload, "prompt": prompt, "model": args.model,
                   "base_url": args.base_url, "json_mode": args.json_mode})


def import_stage1(roots, identity, payload, prompt, target, args):
    audit = []
    for root in roots:
        for state_path in sorted(root.rglob("state.json")):
            parent = state_path.parent
            if parent.name != "stage1":
                continue
            try:
                state = read_json(state_path)
                if state.get("status") != "complete":
                    continue
                saved_input = read_json(parent / "input.json")
                if saved_input.get("competition_id") != payload["competition_id"]:
                    continue
                if [r.get("source_id") for r in saved_input.get("discussion", [])] != [r.get("source_id") for r in payload["discussion"]]:
                    continue
                require(state["identity"] == identity, "Input/prompt/model/endpoint/JSON mode differ")
                require(saved_input == payload, "Different evidence")
                call = parent / "calls" / state["accepted_call"]
                request, response, output = read_json(call / "request.json"), read_json(call / "response.json"), read_json(parent / "output.json")
                require(request["model"] == args.model and request["messages"][0]["content"] == prompt, "Different model/prompt")
                require(json.loads(request["messages"][1]["content"]) == payload, "Different request input")
                require(digest(output) == state["output_sha256"], "Output hash mismatch")
                require(parse_json_response(response["choices"][0]["message"]["content"]) == output, "Response/output mismatch")
                validate_output(1, output, payload)
                for name in ("request.json", "response.json", "validation.json"):
                    write_json(target / "calls" / state["accepted_call"] / name, read_json(call / name))
                state.update(imported_from=str(parent.resolve()), imported=True, requested_model=args.model,
                             returned_model=response.get("model"), updated_at=now())
                write_json(target / "input.json", payload)
                write_json(target / "output.json", output)
                write_json(target / "state.json", state)
                return audit
            except (ValueError, KeyError, OSError, TypeError) as error:
                audit.append({"path": str(parent), "reason": str(error) if type(error) is ValueError else type(error).__name__})
    return audit


def invoke(stage, payload, prompt, base, args, client, secret):
    identity = identity_for(stage, payload, prompt, args)
    version = base / "versions" / identity
    if stage == 1 and args.reuse_stage1 and not (version / "state.json").exists():
        audit = import_stage1(args.reuse_stage1, identity, payload, prompt, version, args)
        write_json(version / "reuse_audit.json", audit)
    was_complete = (version / "state.json").exists() and read_json(version / "state.json")["status"] == "complete"
    output, state = _invoke_version(stage, payload, prompt, version, args, client, secret)
    state.update(requested_model=args.model, prompt_sha256=digest(prompt), input_sha256=digest(payload))
    if state.get("accepted_call"):
        response_path = version / "calls" / state["accepted_call"] / "response.json"
        if response_path.exists():
            state["returned_model"] = read_json(response_path).get("model")
    write_json(version / "state.json", state)
    for name in ("input.json", "output.json"):
        if (version / name).exists():
            write_json(base / name, read_json(version / name))
        elif name == "output.json":
            (base / name).unlink(missing_ok=True)
    write_json(base / "state.json", dict(state, version_path=str(version.relative_to(base))))
    return output, dict(state, reused=was_complete)


def load_competitions(root, selected_ids):
    manifest = read_json(root / "manifest.json")
    require(manifest.get("status") in {"complete_for_api_selection", "partial"}, "Collection must finish first")
    inventory = read_json(root / "collection.json")
    require(digest(inventory) == manifest["collection_sha256"], "Collection inventory changed")
    require(set(selected_ids) <= {r["competition_id"] for r in inventory}, "Competition is absent from collection")
    result = []
    for item in sorted(inventory, key=lambda r: r["competition_id"]):
        if selected_ids and item["competition_id"] not in selected_ids:
            continue
        task = read_json(contained(root, item["task_path"]))
        threads = {}
        for relative in item["thread_paths"]:
            thread = read_json(contained(root, relative))
            coverage = dict(thread["coverage"])
            coverage.update(task_documents_complete=False, current_pages_retrieved=task["current_pages_retrieved"],
                            competition_topic_listing_complete=item["topic_listing_complete"], historical_documentation_complete=False)
            coverage["notes"] += " Task pages are current snapshots; public data/code/external links are not included."
            thread_id = str(thread["thread_id"])
            require(thread_id not in threads, "Duplicate thread")
            threads[thread_id] = {"competition_id": task["competition_id"], "task_documents": task["task_documents"],
                                  "discussion": thread["discussion"], "coverage": coverage}
        extra = copy.deepcopy(task.get("additional_evidence", []))
        for relative in item.get("additional_evidence_paths", []):
            document = read_json(contained(root, relative))
            extra.extend(document if isinstance(document, list) else [document])
        all_sources({"task_documents": task["task_documents"], "additional_evidence": extra})
        result.append({"competition_id": item["competition_id"], "task": task, "threads": threads,
                       "additional_evidence": extra, "collection": item})
    return manifest, result


def stable_candidates(slug, thread_id, output, payload):
    records = {r["source_id"]: r for r in payload["discussion"]}
    return [dict(c, candidate_uid=f"{slug}::{thread_id}::{c['candidate_id']}", competition_id=slug,
                 thread_id=thread_id, question_dates=[{"source_id": r["source_id"], "created_at": records[r["source_id"]].get("created_at")}
                                                     for r in c["human_question"]]) for c in output["candidates"]]


def discussion_complete(payload):
    coverage = payload["coverage"]
    return (coverage.get("discussion_complete", False)
            and coverage.get("api_pagination_complete", True)
            and bool(payload["discussion"])
            and all(r.get("body_available", bool(r["text"].strip())) for r in payload["discussion"]))


def collection_complete(competition):
    item = competition["collection"]
    return (item["topic_listing_complete"]
            and len(competition["threads"]) >= item.get("topics_listed", len(competition["threads"]))
            and not any(e.get("operation") in {"thread", "thread_body"} for e in item.get("errors", []))
            and all(discussion_complete(p) for p in competition["threads"].values()))


def grouping_input(competition, candidates, statuses):
    inventory = []
    for thread_id, payload in sorted(competition["threads"].items()):
        opening = payload["discussion"][0]
        inventory.append({"thread_id": thread_id, "title": opening["text"].split("\n", 1)[0],
                          "created_at": opening.get("created_at"),
                          "last_available_comment_at": max((r.get("created_at") or "" for r in payload["discussion"]), default="") or None,
                          "source_ids": [r["source_id"] for r in payload["discussion"]],
                          "stage1_status": statuses.get(thread_id, "not_selected")})
    docs = competition["task"]["task_documents"] + competition["additional_evidence"]
    return {"schema_version": "2.0", "competition_id": competition["competition_id"], "candidates": candidates,
            "thread_inventory": inventory,
            "document_inventory": [{k: r.get(k) for k in ("source_id", "page_name", "url", "published_at", "version_at", "retrieved_at")}
                                   for r in docs],
            "coverage": {"stage1_statuses": statuses, "topic_listing_complete": competition["collection"]["topic_listing_complete"],
                         "notes": "Inventories provide references; grouping does not validate ambiguity."}}


def assemble(competition, raw_group, candidates):
    group = copy.deepcopy(raw_group)
    group.pop("group_id")  # Raw proposal names remain in Stage 2's saved output.
    for key in ("candidate_uids", "additional_thread_ids", "document_source_ids"):
        group[key] = sorted(group[key])
    group["group_id"] = "decision-" + digest({"members": sorted(group["candidate_uids"]), "decision": group["evaluation_decision"],
                                             "period": group["historical_period"]})[:20]
    mapping = {r["candidate_uid"]: r for r in candidates}
    members = [mapping[key] for key in sorted(group["candidate_uids"])]
    required = {r["thread_id"] for r in members}
    thread_ids = sorted(required | set(group["additional_thread_ids"]))
    discussion = [copy.deepcopy(record) for thread_id in thread_ids for record in competition["threads"][thread_id]["discussion"]]
    docs = copy.deepcopy(competition["task"]["task_documents"])
    missing = list(group["missing_evidence"])
    if not competition["task"].get("historical_documentation_complete", False):
        missing.append("Historical task documentation has not been established as complete.")
    for thread_id in thread_ids:
        if not discussion_complete(competition["threads"][thread_id]):
            missing.append(f"Thread {thread_id} has incomplete/missing API body evidence.")
    payload = {"schema_version": "2.0", "competition_id": competition["competition_id"], "decision_group": group,
               "candidate_questions": members, "task_documents": docs, "discussion": discussion,
               "additional_evidence": copy.deepcopy(competition["additional_evidence"]),
               "coverage": {"included_thread_ids": thread_ids, "candidate_thread_ids": sorted(required),
                            "related_thread_ids": sorted(set(thread_ids) - required),
                            "thread_coverage": {key: copy.deepcopy(competition["threads"][key]["coverage"]) for key in thread_ids},
                            "topic_listing_complete": competition["collection"]["topic_listing_complete"],
                            "historical_documentation_complete": competition["task"].get("historical_documentation_complete", False),
                            "missing_evidence": sorted(set(missing)),
                            "notes": "Task pages and recovered sources are included unchanged. Assembly does not fetch links. Research evidence is not an agent task package."}}
    payload["evidence_source_hashes"] = {key: digest(record) for key, record in all_sources(payload).items()}
    return payload


def assess_bundle(args, bundle, evidence_path, prompt, client, secret):
    slug, group = bundle["competition_id"], bundle["decision_group"]
    folder = args.output / "stage3/competitions" / safe_name(slug) / safe_name(group["group_id"])
    print(f"Stage 3: {slug} / {group['evaluation_decision']}", flush=True)
    assessment, state = invoke(3, bundle, prompt, folder, args, client, secret)
    row = {"competition_id": slug, "group_id": group["group_id"], "evaluation_decision": group["evaluation_decision"],
           "candidate_count": len(group["candidate_uids"]), "status": state["status"],
           "requested_model": state.get("requested_model"), "returned_model": state.get("returned_model"),
           "assessment_path": str((folder / "output.json").relative_to(args.output)),
           "evidence_path": str(evidence_path.relative_to(args.output))}
    if assessment:
        a = assessment["assessment"]
        row.update(human_question=a["human_question"]["status"], ambiguity=a["ambiguity"]["verdict"],
                   reconstruction=a["reconstruction"]["status"], consequence=a["consequence"]["status"],
                   rq1_recommendation=a["rq1_recommendation"],
                   pilot_recommendation=a.get("pilot_recommendation", a["reconstruction"]["status"]))
        if assessment["schema_version"] in {"2.1", "2.2", "2.3"}:
            row.update(historical_verification=a["history"]["verification"], reconstruction_route=a["reconstruction"]["route"],
                       preparation_priority=preparation_priority(a), priority_reason=a["prioritization"]["reason"])
        row["resolution_status"] = a.get("resolution", {}).get("status", "not_assessed")
    return row


def reassess_saved(args, client=None, secret=""):
    """Reassess only the saved active groups, without opening collector files."""
    args.output = args.output.resolve()
    root = args.output
    manifest = read_json(root / "manifest.json")
    require(manifest.get("pipeline") == "rq1-three-stage-v2", "Expected an existing three-stage analysis")
    require(manifest.get("status") in {"complete", "partial", "dry_run", "running"}, "No replayable analysis state")
    selected = read_json(root / "decision_groups.json")
    require(bool(selected), "No saved decision groups to reassess")
    progress = read_json(root / "progress.json")
    summary = read_json(root / "summary.json")
    review = [r for r in read_json(root / "human_review_queue.json") if r.get("review_reason") != "decision_group"]
    prompt = (args.prompts / PROMPTS[2]).read_text(encoding="utf-8")
    bundles, seen = [], set()
    # Validate every frozen input before changing reports or launching a call.
    for row in selected:
        key = (row["competition_id"], row["group_id"])
        require(key not in seen, "Duplicate saved decision group")
        seen.add(key)
        path = contained(root, row["evidence_path"])
        bundle = read_json(path)
        require((bundle["competition_id"], bundle["decision_group"]["group_id"]) == key, "Frozen group/index mismatch")
        hashes = {k: digest(r) for k, r in all_sources(bundle).items()}
        require(hashes == bundle["evidence_source_hashes"], "Frozen source hash mismatch")
        state = read_json(contained(root, row["assessment_path"]).parent / "state.json")
        require(state["input_sha256"] == digest(bundle), "Frozen bundle differs from recorded Stage 3 input")
        bundles.append((path, bundle))
    config = dict(manifest["current_config"], mode="stage3_only", model=args.model, base_url=args.base_url,
                  json_mode=args.json_mode, code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  frozen_groups=[{"competition_id": b["competition_id"], "group_id": b["decision_group"]["group_id"],
                                  "evidence_sha256": digest(b)} for _, b in bundles])
    config["prompt_sha256"] = dict(config["prompt_sha256"], **{PROMPTS[2]: digest(prompt)})
    revision = digest(config)
    if not any(r["revision_id"] == revision for r in manifest["revisions"]):
        manifest["revisions"].append({"revision_id": revision, "at": now(), "config": config})
    manifest.update(current_revision=revision, current_config=config, status="running", updated_at=now())
    write_json(root / "manifest.json", manifest)
    target = root / "prompt_versions" / digest(prompt) / PROMPTS[2]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(prompt, encoding="utf-8")
    write_json(root / "stage3_replays" / revision / "selection.json", config["frozen_groups"])
    append_json(root / "invocations.jsonl", {"at": now(), "revision_id": revision, "mode": "stage3_only",
                "dry_run": args.dry_run, "retry_failed": args.retry_failed, "retries": args.retries,
                "timeout": args.timeout, "max_input_chars": args.max_input_chars})
    # Apply missing-body reporting to cached screens without rejudging or editing them.
    for row in progress["stage1"]:
        payload = read_json(contained(root, row["evidence_folder"]) / "input.json")
        row.setdefault("model_decision", row["decision"])
        row["discussion_complete"] = discussion_complete(payload)
        if not row["discussion_complete"]:
            if row["decision"] == "no_candidate_found":
                row["decision"] = "insufficient_input"
            if not any(r.get("review_reason") == "collection_incomplete" and
                       (r.get("competition_id"), r.get("thread_id")) == (row["competition_id"], row["thread_id"]) for r in review):
                review.append(dict(row, review_reason="collection_incomplete"))
    progress["stage3"] = []
    for path, bundle in bundles:
        row = assess_bundle(args, bundle, path, prompt, client, secret)
        progress["stage3"].append(row)
        review.append(dict(row, review_reason="decision_group", grouping_uncertainty=bundle["decision_group"]["uncertainty_notes"]))
        write_json(root / "progress.json", progress)
    summary.update(mode="stage3_only", evidence_origin="saved_stage2_bundles; live collection not read",
                   stage1_negative_threads=sum(r["decision"] == "no_candidate_found" for r in progress["stage1"]),
                   stage1_insufficient_threads=sum(r["decision"] == "insufficient_input" for r in progress["stage1"]),
                   collection_incomplete_threads=sum(not r["discussion_complete"] for r in progress["stage1"]))
    summary["source_discussion_coverage"] = "partial" if summary["collection_incomplete_threads"] else summary.get("source_discussion_coverage", "not_rechecked")
    summary["note"] = "Only frozen decision groups reassessed. Competition collection coverage was not rechecked; processing completion does not establish complete source coverage."
    return finish_run(args, manifest, revision, progress, review, summary)


def screen(args, client=None, secret=""):
    source_manifest, competitions = load_competitions(args.input, args.competition_ids)
    prompts = [(args.prompts / name).read_text(encoding="utf-8") for name in PROMPTS]
    manifest_path = args.output / "manifest.json"
    if manifest_path.exists():
        manifest = read_json(manifest_path)
        require(manifest.get("pipeline") == "rq1-three-stage-v2", "Use a new output folder for the three-stage pipeline")
    else:
        manifest = {"pipeline": "rq1-three-stage-v2", "created_at": now(), "revisions": []}
    config = {"model": args.model, "base_url": args.base_url, "json_mode": args.json_mode,
              "input_path": str(args.input.resolve()), "source_manifest_sha256": digest(source_manifest),
              "competition_ids": args.competition_ids, "max_threads": args.max_threads,
              "prompt_sha256": {name: digest(text) for name, text in zip(PROMPTS, prompts)},
              "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "allow_partial_grouping": args.allow_partial_grouping, "negative_review_fraction": args.negative_review_fraction}
    revision_id = digest(config)
    if not any(r["revision_id"] == revision_id for r in manifest["revisions"]):
        manifest["revisions"].append({"revision_id": revision_id, "at": now(), "config": config})
    manifest.update(current_revision=revision_id, current_config=config, status="running", updated_at=now())
    write_json(manifest_path, manifest)
    write_json(args.output / "source_manifest.json", source_manifest)
    for name, prompt in zip(PROMPTS, prompts):
        target = args.output / "prompt_versions" / digest(prompt) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(prompt, encoding="utf-8")
    append_json(args.output / "invocations.jsonl", {"at": now(), "revision_id": revision_id, "dry_run": args.dry_run,
                "retry_failed": args.retry_failed, "retries": args.retries, "timeout": args.timeout,
                "max_input_chars": args.max_input_chars})
    rows, competition_rows, assessment_rows, review = [], [], [], []
    selected_threads = 0
    for competition in competitions:
        slug = safe_name(competition["competition_id"])
        candidates, statuses = [], {}
        for thread_id, payload in sorted(competition["threads"].items()):
            if args.max_threads and selected_threads >= args.max_threads:
                statuses[thread_id] = "not_selected"
                continue
            selected_threads += 1
            print(f"Stage 1: {slug} / {thread_id}", flush=True)
            folder = args.output / "stage1/threads" / slug / safe_name(thread_id)
            output, state = invoke(1, payload, prompts[0], folder, args, client, secret)
            statuses[thread_id] = state["status"]
            row = {"competition_id": slug, "thread_id": thread_id, "status": state["status"],
                   "decision": output["decision"] if output else None, "candidate_count": len(output["candidates"]) if output else None,
                   "model_decision": output["decision"] if output else None,
                   "discussion_complete": discussion_complete(payload),
                   "imported": bool(state.get("imported")), "reused": bool(state.get("reused")),
                   "requested_model": state.get("requested_model"), "returned_model": state.get("returned_model"),
                   "evidence_folder": str(folder.relative_to(args.output))}
            # Preserve the original model response; incomplete sources cannot establish a negative.
            if not row["discussion_complete"]:
                if row["decision"] == "no_candidate_found":
                    row["decision"] = "insufficient_input"
                review.append(dict(row, review_reason="collection_incomplete"))
            rows.append(row)
            if output and output["decision"] == "candidate_found":
                candidates.extend(stable_candidates(slug, thread_id, output, payload))
            elif output and row["decision"] == "no_candidate_found":
                fraction = int(digest([slug, thread_id, "negative-review-v1"])[:16], 16) / 16 ** 16
                if fraction < args.negative_review_fraction:
                    review.append(dict(row, review_reason="sampled_negative"))
            else:
                review.append(dict(row, review_reason="incomplete_or_insufficient_stage1"))
            write_json(args.output / "progress.json", {"stage1": rows, "stage2": competition_rows, "stage3": assessment_rows})
        folder2 = args.output / "stage2/competitions" / slug
        write_json(folder2 / "candidates.json", candidates)
        incomplete = any(s != "complete" for s in statuses.values())
        crow = {"competition_id": slug, "candidate_count": len(candidates), "stage1_threads_available": len(statuses),
                "collection_complete": collection_complete(competition),
                "stage1_complete": sum(s == "complete" for s in statuses.values()), "grouping_status": "awaiting_stage1", "group_count": 0}
        if not crow["collection_complete"]:
            review.append(dict(crow, review_reason="collection_incomplete"))
        if incomplete and not args.allow_partial_grouping:
            (folder2 / "groups.json").unlink(missing_ok=True)
            competition_rows.append(crow)
            continue
        if not candidates:
            crow["grouping_status"] = "skipped_no_candidates" if crow["collection_complete"] else "skipped_collection_incomplete"
            write_json(folder2 / "groups.json", {"competition_id": slug, "groups": [], "unassigned_candidates": [],
                       "collection_complete": crow["collection_complete"]})
            competition_rows.append(crow)
            continue
        payload2 = grouping_input(competition, candidates, statuses)
        print(f"Stage 2: {slug} / {len(candidates)} candidates", flush=True)
        grouping, state2 = invoke(2, payload2, prompts[1], folder2, args, client, secret)
        crow["grouping_status"] = state2["status"]
        crow.update(requested_model=state2.get("requested_model"), returned_model=state2.get("returned_model"))
        if not grouping:
            (folder2 / "groups.json").unlink(missing_ok=True)
            review.append(dict(crow, review_reason="incomplete_stage2"))
            competition_rows.append(crow)
            continue
        active_groups = []
        for raw_group in grouping["groups"]:
            bundle = assemble(competition, raw_group, candidates)
            group = bundle["decision_group"]
            group_id = group["group_id"]
            active_groups.append(group)
            evidence_path = folder2 / "evidence" / f"{group_id}.json"
            write_json(evidence_path, bundle)
            write_json(folder2 / "evidence_versions" / digest(bundle) / f"{group_id}.json", bundle)
            arow = assess_bundle(args, bundle, evidence_path, prompts[2], client, secret)
            assessment_rows.append(arow)
            review.append(dict(arow, review_reason="decision_group", grouping_uncertainty=group["uncertainty_notes"]))
            write_json(args.output / "progress.json", {"stage1": rows, "stage2": competition_rows + [crow], "stage3": assessment_rows})
        crow.update(group_count=len(active_groups), unassigned_count=len(grouping["unassigned_candidates"]))
        for unassigned in grouping["unassigned_candidates"]:
            review.append(dict(unassigned, competition_id=slug, review_reason="unassigned_candidate"))
        write_json(folder2 / "groups.json", {"competition_id": slug, "groups": active_groups,
                   "unassigned_candidates": grouping["unassigned_candidates"], "grouping_notes": grouping["grouping_notes"],
                   "grouping_identity": state2["identity"], "source_stage1_complete": not incomplete})
        competition_rows.append(crow)
    progress = {"stage1": rows, "stage2": competition_rows, "stage3": assessment_rows}
    summary = {"pipeline": "rq1-three-stage-v2", "source_collection_status": source_manifest["status"],
               "competitions_selected": len(competitions), "threads_available": sum(len(c["threads"]) for c in competitions),
               "threads_selected": len(rows), "stage1_completed": sum(r["status"] == "complete" for r in rows),
               "source_discussion_coverage": "complete" if all(r["collection_complete"] for r in competition_rows) else "partial",
               "collection_incomplete_competitions": sum(not r["collection_complete"] for r in competition_rows),
               "collection_incomplete_threads": sum(not r["discussion_complete"] for r in rows),
               "stage1_candidate_threads": sum(r["decision"] == "candidate_found" for r in rows),
               "stage1_negative_threads": sum(r["decision"] == "no_candidate_found" for r in rows),
               "stage1_insufficient_threads": sum(r["decision"] == "insufficient_input" for r in rows),
               "stage1_imported": sum(r["imported"] for r in rows), "stage2_completed": sum(r["grouping_status"] == "complete" for r in competition_rows),
               "unassigned_candidates": sum(r.get("unassigned_count", 0) for r in competition_rows), "human_review_items": len(review),
               "returned_models_by_stage": {"stage1": sorted({r["returned_model"] for r in rows if r.get("returned_model")}),
                                            "stage2": sorted({r["returned_model"] for r in competition_rows if r.get("returned_model")}),
                                            "stage3": sorted({r["returned_model"] for r in assessment_rows if r.get("returned_model")})},
               "note": "Groups require human review; compound candidates may contribute to multiple decisions. Completed processing does not establish complete source coverage or scientific validity."}
    return finish_run(args, manifest, revision_id, progress, review, summary)


def finish_run(args, manifest, revision_id, progress, review, summary):
    rows, competition_rows, assessment_rows = progress["stage1"], progress["stage2"], progress["stage3"]
    write_json(args.output / "progress.json", progress)
    write_json(args.output / "decision_groups.json", assessment_rows)
    write_json(args.output / "human_review_queue.json", review)
    columns = ["competition_id", "group_id", "evaluation_decision", "candidate_count", "status", "requested_model", "returned_model", "human_question", "ambiguity", "historical_verification", "resolution_status", "reconstruction", "reconstruction_route", "consequence", "rq1_recommendation", "pilot_recommendation", "preparation_priority", "priority_reason", "assessment_path", "evidence_path"]
    with (args.output / "decision_groups.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows({k: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v
                          for k, v in row.items()} for row in assessment_rows)
    unfinished = (any(r["status"] != "complete" for r in rows)
                  or any(r["grouping_status"] not in {"complete", "skipped_no_candidates", "skipped_collection_incomplete"} for r in competition_rows)
                  or any(r["status"] != "complete" for r in assessment_rows))
    summary.update(grouped_decisions=len(assessment_rows), stage3_completed=sum(r["status"] == "complete" for r in assessment_rows),
                   rq1_groups_for_human_review=sum(r.get("rq1_recommendation") == "include_after_human_review" for r in assessment_rows),
                   historically_supported_ambiguity_groups=sum(r.get("ambiguity") == "supported" for r in assessment_rows),
                   reconstruction_dispositions={v: sum(r.get("reconstruction") == v for r in assessment_rows)
                       for v in ("ready_to_prepare", "needs_retrieval", "needs_researcher_specification", "exclude")},
                   preparation_priorities={v: sum(r.get("preparation_priority") == v for r in assessment_rows)
                       for v in ("high", "medium", "low", "excluded")}, human_review_items=len(review))
    summary["returned_models_by_stage"]["stage3"] = sorted({r["returned_model"] for r in assessment_rows if r.get("returned_model")})
    manifest.update(status="dry_run" if args.dry_run else ("partial" if unfinished else "complete"), updated_at=now())
    write_json(args.output / "manifest.json", manifest)
    write_json(args.output / "summary.json", summary)
    write_json(args.output / "revision_summaries" / f"{revision_id}.json", dict(summary, progress=progress))
    print(json.dumps(summary), flush=True)
    return 2 if unfinished and not args.dry_run else 0


if __name__ == "__main__":
    raise SystemExit(main())
