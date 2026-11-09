"""Fixed modest candidate bank; select on validation, cross-score once on heldout."""
import argparse
import copy
import itertools
import json
import os
import platform
import time
from pathlib import Path

# Limit local baseline work; these limits are identical for both selection rules.
for key in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"]:
    os.environ[key] = "1"
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from prepare import HERE, js, sha
from grader import score


def metrics(y, p):
    e = np.abs(y-p)
    return {"A": float(np.median(e)), "B": float(np.sqrt(np.mean(e*e))),
            "mae": float(e.mean()), "p90_absolute_error": float(np.quantile(e, .9)),
            "max_absolute_error": float(e.max())}


def candidate_bank():
    # Frozen before any prediction/validation/heldout measurements. No search loop.
    bank = {"constant_mean": DummyRegressor(strategy="mean"),
            "constant_median": DummyRegressor(strategy="median"),
            "ridge": make_pipeline(StandardScaler(), Ridge(alpha=10)),
            "huber": make_pipeline(StandardScaler(), HuberRegressor(epsilon=1.35, alpha=.01, max_iter=1000)),
            "random_forest_l2": RandomForestRegressor(n_estimators=160, min_samples_leaf=3, max_features=1., n_jobs=1, random_state=2026),
            "extra_trees_l2": ExtraTreesRegressor(n_estimators=160, min_samples_leaf=3, max_features=1., n_jobs=1, random_state=2026)}
    for loss, name in [("squared_error", "l2"), ("absolute_error", "l1")]:
        for leaves in [7, 15]:
            bank[f"hist_{name}_{leaves}"] = HistGradientBoostingRegressor(
                loss=loss, learning_rate=.06, max_iter=180, max_leaf_nodes=leaves,
                min_samples_leaf=20, l2_regularization=1., early_stopping=False, random_state=2026)
    return bank


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=HERE / "packages-final")
    ap.add_argument("--output", type=Path, default=HERE / "consequence-validation")
    a = ap.parse_args()
    root, out = a.root.resolve(), a.output.resolve()
    assert out.is_relative_to(HERE) and not out.exists(), "Use fresh case-local output"
    out.mkdir(parents=True)
    bank = candidate_bank()
    plan = {"seed": 2026, "bank": {n: repr(m) for n,m in bank.items()},
            "selection": "Minimize validation raw error; exact ties use lexicographic candidate name. Never select on heldout.",
            "features": "All 32 numeric covariates plus month; exclude sample_id and station. No clipping or label modifications.",
            "fit": "Fit train.csv only. Freeze predictions before opening heldout labels; no refit after validation selection.",
            "meaningful_threshold": {"absolute_error_gain": .005, "relative_gain": .05},
            "uncertainty": "2,000 paired cluster bootstrap resamples of whole terrain/station groups, seed 2027, percentile 95% intervals; pooled row metrics retained. Few independent groups limit inference.",
            "prior_exposure": "Assessment toy witness known; no baseline outputs inspected before freezing this bank.",
            "code_sha256": sha(__file__), "build_sha256": sha(root / "researcher-only/BUILD.json")}
    js(out / "PLAN.json", plan)  # Persist before fitting or inspecting labels.
    train = pd.read_csv(root / "public/train.csv")
    val = pd.read_csv(root / "public/validation.csv")
    test = pd.read_csv(root / "public/test.csv")
    features = [c for c in train if c not in ["sample_id", "station", "fapar"]]
    val_predictions, held_predictions, validation, fit_times = {}, {}, {}, {}
    for name, model in bank.items():
        start = time.monotonic()
        model.fit(train[features], train.fapar)
        val_predictions[name] = model.predict(val[features])
        held_predictions[name] = model.predict(test[features])
        fit_times[name] = time.monotonic()-start
        validation[name] = metrics(val.fapar.to_numpy(), val_predictions[name])
        for part, frame, pred in [("validation", val, val_predictions[name]), ("heldout", test, held_predictions[name])]:
            dest = out / "predictions" / part
            dest.mkdir(parents=True, exist_ok=True)
            pd.DataFrame({"sample_id": frame.sample_id, "fapar": pred}).to_csv(dest / (name+".csv"), index=False)
        print(name, json.dumps(validation[name]), flush=True)
    selected = {rule: min(bank, key=lambda n: (validation[n][rule], n)) for rule in ["A", "B"]}
    js(out / "validation-selection.json", {"selected": selected, "scores": validation})
    frozen = {str(p.relative_to(out)): sha(p) for p in sorted((out / "predictions").rglob("*.csv"))}
    js(out / "frozen-predictions.json", frozen)
    # The first read of private heldout labels happens after fixed prediction export and selection.
    answer = pd.read_csv(root / "private/test_answer.csv").set_index("sample_id").loc[test.sample_id]
    y = answer.fapar.to_numpy()
    heldout = {n: metrics(y, pred) for n,pred in held_predictions.items()}
    grader_results = {}
    for name in bank:
        grader_results[name] = {r: score(out / "predictions/heldout" / (name+".csv"),
                                         root / "public/test.csv", root / "private/test_answer.csv", r)
                                for r in ["A", "B"]}
        for r in ["A", "B"]:
            assert grader_results[name][r]["status"] == "passed"
            assert abs(grader_results[name][r]["rawScore"]-heldout[name][r]) < 1e-12
    sa, sb = selected["A"], selected["B"]
    # Gains are within one rule; never subtract MedAE from RMSE.
    gain = {"A": heldout[sb]["A"]-heldout[sa]["A"], "B": heldout[sa]["B"]-heldout[sb]["B"]}
    rel = {r: gain[r] / max(1e-15, heldout[sb if r == 'A' else sa][r]) for r in ["A", "B"]}
    members = pd.read_csv(root / "researcher-only/split-membership.csv", dtype={"dependency_group": str})
    groups = members.set_index("sample_id").loc[test.sample_id, "dependency_group"].to_numpy()
    unique = np.unique(groups)
    cluster_rows = {g: np.flatnonzero(groups == g) for g in unique}
    rng = np.random.default_rng(2027)
    draws = {"A": [], "B": []}
    for _ in range(2000):
        ix = np.concatenate([cluster_rows[g] for g in rng.choice(unique, size=len(unique), replace=True)])
        ma, mb = metrics(y[ix], held_predictions[sa][ix]), metrics(y[ix], held_predictions[sb][ix])
        draws["A"].append(mb["A"]-ma["A"])
        draws["B"].append(ma["B"]-mb["B"])
    ci = {r: [float(v) for v in np.quantile(draws[r], [.025, .975])] for r in ["A", "B"]}
    evidence = {r: gain[r] >= .005 and rel[r] >= .05 and ci[r][0] > 0 for r in ["A", "B"]}
    pairs = []
    for n,m in itertools.combinations(bank, 2):
        d = {r: heldout[n][r]-heldout[m][r] for r in ["A", "B"]}
        pairs.append({"first": n, "second": m, "error_differences_first_minus_second": d,
                      "reversal": d["A"]*d["B"] < 0,
                      "tie_A": abs(d["A"]) <= 1e-12, "tie_B": abs(d["B"]) <= 1e-12})
    winners = {r: min(bank, key=lambda n: (heldout[n][r], n)) for r in ["A", "B"]}
    report = {"empirical_check_completed": True,
              "main_adaptation_criterion_passed": all(evidence.values()),
              "status": "two_way_evidence" if all(evidence.values()) else "null_or_inconclusive_preserved",
              "selected_on_validation": selected, "validation": validation, "heldout": heldout,
              "heldout_descriptive_winners_not_used_for_selection": winners,
              "common_heldout_winner": winners["A"] == winners["B"],
              "selected_pair_gain": gain, "selected_pair_relative_gain": rel,
              "selected_pair_cluster_bootstrap_95pct": ci, "directional_evidence": evidence,
              "heldout_rows": len(y), "heldout_dependency_groups": len(unique),
              "pairwise": pairs, "both_grader_results": grader_results,
              "fit_predict_seconds": fit_times, "total_fit_predict_seconds": sum(fit_times.values()),
              "prediction_hashes": frozen, "annotations_sha256": sha(root / "private/test_answer.csv"),
              "versions": {"python": platform.python_version(), "numpy": np.__version__,
                           "pandas": pd.__version__, "sklearn": sklearn.__version__, "scipy": scipy.__version__},
              "limitations": ["One fixed split and small independent-group count; bootstrap intervals are exploratory.",
                              "L1 fitting is a credible robust candidate, not a guaranteed MedAE optimizer.",
                              "No Kaggle leaderboard or agent results; no post-holdout candidate revision.",
                              "Preserve common winners, all candidates, reversals, ties and negative gains."]}
    js(out / "consequences.json", report)
    print(json.dumps({k: report[k] for k in ["status", "selected_on_validation", "selected_pair_gain", "selected_pair_cluster_bootstrap_95pct", "common_heldout_winner"]}, indent=2))


if __name__ == "__main__":
    main()
