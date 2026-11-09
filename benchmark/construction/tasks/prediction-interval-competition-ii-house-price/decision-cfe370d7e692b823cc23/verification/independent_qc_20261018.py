"""Read frozen candidates; independently audit data, scores and selected margins.

No fitting, candidate reselection using test labels, or package edits.
"""
import hashlib
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

PAIR = Path(__file__).resolve().parents[1]
ROOT = PAIR / "packages-final"
STUDY = PAIR / "consequence-study"
V3 = next(p for p in PAIR.parents if (p / "RQ2/config.mjs").is_file())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scores(y, bounds):
    lower, upper = bounds[..., 0], bounds[..., 1]
    # Independent equivalent expression: sum of lower/upper pinball losses.
    e_lower, e_upper = y - lower, y - upper
    losses = 20 * (
        np.maximum(0.05 * e_lower, -0.95 * e_lower)
        + np.maximum(0.95 * e_upper, -0.05 * e_upper)
    )
    covered = (lower <= y) & (y <= upper)
    loss = losses.mean(axis=-1)
    eligible = 10 * covered.sum(axis=-1) >= 9 * len(y)
    return loss, np.where(eligible, 1 / (1 + loss), 0), covered, losses


def main():
    with zipfile.ZipFile(V3 / "downloads" / PAIR.parent.name / (PAIR.parent.name + ".zip")) as z:
        raw = pd.read_csv(z.open("dataset.csv"), dtype={"id": str}).set_index("id")
    parts = {}
    groups = {}
    for split in ["train", "calibration", "validation", "test"]:
        f = pd.read_csv(ROOT / "public" / (split + ".csv"), dtype={"id": str}).set_index("id")
        pd.testing.assert_frame_equal(f, raw.loc[f.index, f.columns], check_dtype=False, rtol=1e-12, atol=1e-12)
        parts[split] = f
        groups[split] = set(zip(f.latitude.round(4), f.longitude.round(4)))
    for i, split in enumerate(parts):
        for other in list(parts)[i + 1:]:
            assert not (groups[split] & groups[other]), (split, other)
            assert not (set(parts[split].index) & set(parts[other].index))
    truth = pd.read_csv(ROOT / "private/test_answer.csv", dtype={"id": str}).set_index("id")
    pd.testing.assert_series_equal(truth.sale_price, raw.loc[truth.index].sale_price, check_dtype=False)
    assert truth.index.tolist() == parts["test"].index.tolist()
    assert "sale_price" not in parts["test"]

    frozen = json.loads((STUDY / "frozen_before_test.json").read_text())
    recorded = json.loads((STUDY / "consequences.json").read_text())
    arrays, measured = {}, {}
    for split in ["validation", "test"]:
        path = STUDY / "predictions" / (split + ".npz")
        assert sha(path) == frozen["files"][split]
        a = np.load(path, allow_pickle=False)
        assert a["ids"].tolist() == parts[split].index.tolist()
        arrays[split] = a
        y = parts[split].sale_price.to_numpy() if split == "validation" else truth.sale_price.to_numpy()
        measured[split] = scores(y, a["bounds"])
    names = arrays["test"]["candidate_ids"].tolist()
    assert names == arrays["validation"]["candidate_ids"].tolist()
    vl, vb, _, _ = measured["validation"]
    selected = {
        "A": min(range(len(names)), key=lambda i: (vl[i], names[i])),
        "B": min(range(len(names)), key=lambda i: (-vb[i], names[i])),
    }
    assert {r: names[i] for r, i in selected.items()} == recorded["selected"]
    tl, tb, covered, losses = measured["test"]
    for i, name in enumerate(names):
        r = recorded["heldout_all_candidates"][name]
        assert np.isclose(tl[i], r["mean_winkler_loss"], rtol=1e-12)
        assert np.isclose(tb[i], r["B_utility"], rtol=1e-12, atol=1e-20)
        assert int(covered[i].sum()) == r["covered_count"]
    reversals = sum(
        (tl[j] - tl[i]) * (tb[i] - tb[j]) < 0
        for i in range(len(names)) for j in range(i + 1, len(names))
    )
    assert reversals == recorded["strict_pair_reversal_count"]

    ia, ib = selected["A"], selected["B"]
    # Paired coordinate-group bootstrap; fixed selections, no model re-fitting.
    group_ids = np.array([
        f"{lat:.4f}|{lon:.4f}"
        for lat, lon in zip(parts["test"].latitude, parts["test"].longitude)
    ])
    unique = sorted(set(group_ids))
    indices = [np.flatnonzero(group_ids == g) for g in unique]
    totals = np.array([[len(ix), losses[ia, ix].sum(), losses[ib, ix].sum(),
                        covered[ia, ix].sum(), covered[ib, ix].sum()] for ix in indices])
    rng = np.random.default_rng(20261018)
    draws = []
    for _ in range(2000):
        n, la, lb, ca, cb = totals[rng.integers(len(unique), size=len(unique))].sum(axis=0)
        ua = 1 / (1 + la / n) if 10 * ca >= 9 * n else 0
        ub = 1 / (1 + lb / n) if 10 * cb >= 9 * n else 0
        draws.append([lb / n - la / n, ub - ua])
    intervals = np.quantile(draws, [0.025, 0.975], axis=0)
    report = {
        "ok": True, "source_rows_preserved": True, "coordinate_groups_disjoint": True,
        "private_test_labels_absent_from_inputs": True, "candidate_hashes_verified": True,
        "all_candidate_scores_independently_recomputed": len(names),
        "validation_selections_reproduced": {r: names[i] for r, i in selected.items()},
        "strict_pair_reversals": int(reversals),
        "delta_A_loss_reduction": float(tl[ib] - tl[ia]),
        "delta_B_utility_gain": float(tb[ib] - tb[ia]),
        "fixed_selection_95pct_group_bootstrap": {
            "delta_A": intervals[:, 0].tolist(), "delta_B": intervals[:, 1].tolist(),
            "replicates": 2000, "seed": 20261018, "unit": "rounded coordinate group",
            "limitation": "Descriptive uncertainty for two already selected outputs; excludes fitting/selection variability and imperfect property identity."
        },
        "two_sided_selected_gain_supported": bool(tl[ib] > tl[ia] and tb[ib] > tb[ia]),
        "new_model_fits": 0, "paid_calls": 0,
    }
    (PAIR / "verification/independent-qc-20261018.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
