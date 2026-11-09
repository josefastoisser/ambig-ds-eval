"""Audit authentic local acquisition/evidence and targets; never download or infer labels."""
import collections
import csv
import hashlib
import io
import json
import math
import shutil
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p / "RQ2/config.mjs").is_file())
REPO = V3.parent
COMP = "financial-performance-prediction"
GROUP = "research-financial-nine-r2-wape-20261022-v2"
TARGETS = ["Q0_TOTAL_ASSETS", "Q0_TOTAL_LIABILITIES", "Q0_TOTAL_STOCKHOLDERS_EQUITY", "Q0_GROSS_PROFIT", "Q0_COST_OF_REVENUES", "Q0_REVENUES", "Q0_OPERATING_INCOME", "Q0_OPERATING_EXPENSES", "Q0_EBITDA"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        raise ValueError("Refusing to overwrite audit: " + str(p))
    p.write_text(json.dumps(x, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n")


def read_train(path):
    with zipfile.ZipFile(path) as z:
        assert z.namelist() == ["train.csv"] and z.testzip() is None
        raw = z.read("train.csv")
        assert len(raw) == 3_455_035
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    return list(reader), reader.fieldnames, hashlib.sha256(raw).hexdigest()


def history_key(row, columns):
    # Numeric normalization groups equivalent CSV spellings too, without inspecting labels.
    values = []
    for c in columns:
        s = row[c]
        if not s or s.lower() == "nan":
            values.append(None)
        else:
            v = float(s)
            assert math.isfinite(v)
            values.append(v)
    return hashlib.sha256(json.dumps(values, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def statistics(rows):
    result = {}
    for t in TARGETS:
        vals = [float(r[t]) for r in rows]
        assert all(math.isfinite(v) for v in vals)
        a = sorted(abs(v) for v in vals)
        nonzero = [v for v in a if v]
        result[t] = {"n": len(vals), "missing": 0, "nonfinite": 0, "zero": sum(v == 0 for v in vals),
                     "negative": sum(v < 0 for v in vals), "constant": len(set(vals)) == 1,
                     "min": min(vals), "max": max(vals), "min_abs_nonzero": min(nonzero),
                     "abs_le_1": sum(v <= 1 for v in a), "abs_le_1000": sum(v <= 1000 for v in a),
                     "abs_le_1pct_median_abs": sum(v <= a[len(a) // 2] * .01 for v in a),
                     "median_abs": a[len(a) // 2], "distinct": len(set(vals))}
    return result


def main():
    inputs = {}
    def track(f):
        inputs[str(f.relative_to(REPO))] = sha(f)
        return json.loads(f.read_text())
    corpus = V3 / "RQ1/data/community-2024-corpus-20261020T075607Z"
    task = track(corpus / "normalized" / COMP / "task.json")
    records = {d["source_id"]: d for d in task["task_documents"]}
    threads = []
    for f in sorted((corpus / "normalized" / COMP / "threads").glob("*.json")):
        thread = track(f)
        threads.append(thread)
        records.update({d["source_id"]: d for d in thread["discussion"]})
    assert len(threads) == 5
    manual = V3 / "RQ1/reports/manual-community-2024-20261020T201500Z"
    index = track(manual / "source_index.json")
    record_checks = []
    for sid, d in records.items():
        h = hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        assert h == index[sid]["record_sha256"]
        record_checks.append({"source_id": sid, "record_sha256": h, "text_sha256": hashlib.sha256(d["text"].encode()).hexdigest()})
    assembled = track(manual / f"evidence/{COMP}/decision-8166e5612ce67844e243.json")
    for sid, h in assembled["evidence_source_hashes"].items():
        assert h == hashlib.sha256(json.dumps(records[sid], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    for n in ["stage1/" + COMP + "/483483.json", "stage2/" + COMP + "/groups.json", "stage3/" + COMP + "/decision-8166e5612ce67844e243.json", "assessment_index.json"]:
        track(manual / n)
    raw_wrapper_checks = []
    for f in sorted((corpus / "raw" / COMP).rglob("*.json")):
        x = track(f)
        if isinstance(x, dict) and {"data", "sha256"} <= x.keys():
            h = hashlib.sha256(json.dumps(x["data"], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            assert h == x["sha256"]
            raw_wrapper_checks.append({"path": str(f.relative_to(REPO)), "sha256": h})
    report = V3 / "RQ1/reports/next-2024-crossover-20261022"
    card = track(report / "cards/07_financial-performance-prediction.json")
    quotes = []
    for e in card["evidence"]:
        d = records[e["source_id"]]
        assert e["quote"] in d["text"] and e["source_url"] == d["url"]
        quotes.append({**e, "file_sha256": sha(REPO / e["source_path"]), "text_sha256": hashlib.sha256(d["text"].encode()).hexdigest(), "retrieved_at": d["retrieved_at"]})
    for f in [report / "active_preparation_queue.json", report / "agent_prompts/06_financial_performance.txt",
              V3 / "RQ1/reports/community-2024-quality-rereview-20261021T105415Z/ranked_cases/24_financial-performance-prediction.json",
              V3 / "RQ1/reports/community-2024-quality-rereview-20261021T105415Z/shard_1/document_observations.json",
              V3 / "RQ1/dataset_creation_skill/SKILL.md", V3 / "RQ1/dataset_quality_criteria.md", V3 / "RQ2/TASK_PACKAGE_CONTRACT.md"]:
        inputs[str(f.relative_to(REPO))] = sha(f)
    selected = None
    for f in sorted((V3 / "downloads/active-candidates-20261022/runs").glob("*/receipt.json")):
        r = json.loads(f.read_text())
        matches = [x for x in r.get("results", []) if x.get("competition_id") == COMP and x.get("status") == "acquired_verified"]
        if matches:
            selected = f, r, matches[-1]
    assert selected is not None, "No successful receipt"
    receipt_path, receipt, acquired = selected
    track(receipt_path)
    assert sha(Path(receipt["queue_path"])) == receipt["queue_sha256"]
    helper = report / "acquisition/download_active_candidates.py"
    assert sha(helper) == receipt["helper_sha256"]
    inputs[str(helper.relative_to(REPO))] = sha(helper)
    assert acquired["selected_source_bytes"] == 4_288_522 < 10_000_000_000
    assert acquired["additional_source_bytes"] < 10_000_000_000 and not acquired["failures"]
    assets = {}
    for r in acquired["downloads"]:
        f = Path(r["path"])
        assert f.is_file() and not f.is_symlink() and f.stat().st_size == r["downloaded_bytes"]
        assert sha(f) == r["sha256"] and r["integrity_checked"]
        assert r["status"] in ["downloaded_verified", "reused_verified"]
        if r["status"] == "reused_verified":
            old = track(Path(r["receipt"]))
            prior = list(old["results"])
            if isinstance(old.get("active_result"), dict):
                prior.append(old["active_result"])
            o = next(x for x in prior if x.get("competition_id") == COMP)
            q = next(x for x in o["downloads"] if x.get("source_name") == r["source_name"])
            assert q["sha256"] == r["sha256"] and q["path"] == r["path"]
        inputs[str(f.relative_to(REPO))] = sha(f)
        assets[r["source_name"]] = {"path": str(f.relative_to(REPO)), "sha256": sha(f), "bytes": f.stat().st_size,
                                    "advertised_source_bytes": r["item"]["bytes"], "created_at_source": r["item"]["creation_date"], "mode": oct(f.stat().st_mode & 0o777)}
    assert set(assets) == {"train.csv", "test.csv", "sample_submission.csv", "data_dictionary.txt"}
    actual = {str(f.relative_to(REPO)) for f in (V3 / "downloads/active-candidates-20261022/payloads" / COMP).rglob("*") if f.is_file()}
    assert actual == {r["path"] for r in assets.values()}, "Unexpected or missing acquired file"
    train, columns, extracted_sha = read_train(REPO / assets["train.csv"]["path"])
    with (REPO / assets["test.csv"]["path"]).open(newline="") as f:
        reader = csv.DictReader(f); test = list(reader); test_cols = reader.fieldnames
    with (REPO / assets["sample_submission.csv"]["path"]).open(newline="") as f:
        reader = csv.DictReader(f); sample = list(reader); submission_cols = reader.fieldnames
    assert set(columns) - set(test_cols) == set(TARGETS)
    assert len(train) == 1624 and len(test) == len(sample) == 406
    assert len({r["Id"] for r in train + test}) == 2030
    assert {r["Id"] for r in test} == {r["Id"] for r in sample}
    assert set(submission_cols) == {"Id", *TARGETS} and len(submission_cols) == 10
    dictionary = (REPO / assets["data_dictionary.txt"]["path"]).read_text()
    reply = records[COMP + ":thread:483483:2693734"]["text"]
    assert all(t in dictionary and t in reply for t in TARGETS)
    history = [c for c in test_cols if c.startswith("Q") and not c.startswith("Q0_")]
    assert len(history) == 170
    groups = collections.defaultdict(list)
    for r in train + test:
        groups[history_key(r, history)].append(r["Id"])
    repeated = [v for v in groups.values() if len(v) > 1]
    trids = {r["Id"] for r in train}
    timing = {"prediction_quarter": "Q3-2023", "latest_history": "Q2-2023", "earliest_history": "Q1-2021",
              "dictionary_proves_Q0_snapshot_metadata": True, "real_asof_dates_or_company_key_provided": False,
              "common_model_predictors": history, "excluded_from_predictors_but_preserved_raw": [c for c in test_cols if c not in history],
              "reason": "Q0-state metadata includes totalRevenue, ebitda, cash, analyst and valuation fields; as-of availability unresolved. Conservative common history-only rule is a researcher intervention, not historical feature restriction.",
              "repeated_history_groups": repeated, "history_group_count": len(groups),
              "repeated_history_extra_rows": sum(len(v) - 1 for v in repeated),
              "original_train_test_crossing_groups": sum(bool(trids & set(v)) and bool(set(v) - trids) for v in repeated),
              "company_disjointness_certified": False, "identity_warning": "Id is row identity, not verified CIK/ticker; exact history grouping prevents known repeats but cannot prove all company aliases are resolved.",
              "currencies": dict(collections.Counter(r["financialCurrency"] for r in train + test))}
    for a, b in [("Q0_REVENUES", "totalRevenue"), ("Q0_EBITDA", "ebitda")]:
        pairs = [(float(r[a]), float(r[b])) for r in train if r[b] not in ["", "nan"]]
        timing[a + "_versus_" + b] = {"n": len(pairs), "exact": sum(x == y for x, y in pairs), "within_1percent": sum(abs(x - y) <= .01 * max(abs(x), 1) for x, y in pairs)}
    stats = statistics(train)
    save(HERE / "sources/source-audit.json", {"competition": COMP, "construction_id": GROUP, "original_group_id": None,
         "related_excluded_target_scope_group": "decision-8166e5612ce67844e243", "quotes": quotes, "record_checks": record_checks,
         "raw_wrapper_checks": raw_wrapper_checks, "historical_backend_verified": False, "observed_metric_choice_question": False,
         "all_saved_threads_read": [t["thread_id"] for t in threads], "current_metadata_metric": task["metadata"]["evaluationMetric"],
         "receipt": str(receipt_path.relative_to(REPO)), "receipt_sha256": sha(receipt_path), "queue_and_helper_hashes_verified": True,
         "assets": assets, "advertised_source_bytes": acquired["selected_source_bytes"], "receipt_additional_source_bytes": acquired["additional_source_bytes"],
         "actual_downloaded_container_bytes": sum(a["bytes"] for a in assets.values()), "additional_bytes_this_preparation": 0,
         "train_member_sha256": extracted_sha, "train_archive_crc_checked": True, "train_rows": len(train), "test_rows": len(test),
         "train_columns": columns, "test_columns": test_cols, "submission_columns": submission_cols, "target_order_dictionary": TARGETS,
         "permission": "Rules authorize use of supplied data for competition modeling. No standalone redistribution license recovered. Local rebuild only; release permission unresolved. No gate accepted.",
         "mapE_zero_policy_recovered": False, "R2_constant_policy_recovered": False,
         "label_mapping": "Current A=mean-nine-R2/B=MAPE. Outer 20261021 ranked card A=MAPE/B=R2; its underlying assessment already has A=R2/B=MAPE. Current explicit brief controls; relabel outer card openly."})
    save(HERE / "sources/target-audit.json", {"targets": stats, "zero_entries": sum(x["zero"] for x in stats.values()), "missing_target_entries": 0,
         "signed_targets_retained": True, "constant_targets": [t for t, x in stats.items() if x["constant"]], "no_labels_generated": True,
         "no_target_or_company_dropped": True, "near_zero_definition": "Report exact zero, absolute unit thresholds and <=1% cohort median absolute magnitude separately; no threshold modifies scoring."})
    save(HERE / "sources/leakage-audit.json", timing)
    save(HERE / "sources/input-hashes.json", inputs)
    for n, h in inputs.items():
        if "/payloads/" in n:
            continue
        dest = HERE / "sources/frozen" / n
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / n, dest)
        assert sha(dest) == h
    print(json.dumps({"all_four_assets_verified": True, "zeros": sum(x["zero"] for x in stats.values()), "source_bytes": acquired["selected_source_bytes"], "known_repeated_history_groups": len(repeated)}))


if __name__ == "__main__":
    main()
