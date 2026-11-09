Current readiness — 2026-11-03

Ready for Opus/Sol evaluation using `packages-run-ready-20261103-v2/run.mjs`. The active revision is pinned in `ACTIVE_PACKAGE.json`; prior packages remain historical evidence.

Public documentation no longer reveals private A/B mapping; source-generated synthetic data disclosed, with no new fabricated rows or labels.

The fixed-output preference criterion passes. This is a disclosed researcher reconstruction; final acceptance and historical human clarification are not established. Current evidence: `repair-qc/READY.json`. Earlier two-way-gain requirements below are superseded.

---
Historical preparation report follows.

# Reservation cancellation: ROC AUC versus accuracy

Preparation and offline runner checks pass. Consequence QC is complete but does **not** validate a strong-solution preference change: the same gradient-boosting model wins both rules. Human review and dataset acceptance remain pending. See `STATUS.json` and `verification/quality-criteria.json`.

This is the user-requested researcher metric-omission case, identified as `research-accuracy-rocauc`, with no asserted historical clarification event. The saved classroom competition already specifies ROC AUC. Under the skill's authority policy **A is documented ROC AUC**, while **B is researcher-proposed accuracy at 0.5**. Removing the metric selection from Ambiguous is an explicit intervention; B is not claimed to be a historically plausible organizer rule. Retain this as a control/reconstruction rather than a verified historical ambiguity example.

## Evidence and source substitution

`sources/task.json` preserves the competition description, evaluation and data documentation, retrieved 2026-11-01. The [competition Evaluation](https://www.kaggle.com/competitions/binary-classification-reservation-cancellation/overview/Evaluation) explicitly declares ROC AUC. Publication and historical version dates are unknown. The description links [Playground Series S3E7](https://www.kaggle.com/competitions/playground-series-s3e7/overview) and the [original reservation dataset](https://www.kaggle.com/datasets/gauravduttakiit/reservation-cancellation-prediction).

The actual input is the public S3E7 `train.csv`, preserved at `RQ1/data/public-originals-20261103/reservation-cancellation/train.csv`. This substitutes public labeled training data for unavailable classroom competition files/private labels. It does not reconstruct the classroom's exact train/test partition. S3E7 data were already synthetically generated; this preparation adds no invented rows or targets. The raw file SHA-256 is `617098a2dcefa187e717f2fba56bb24e0b29f60949a88189ce390087343912ad`.

There are 42,100 rows, with source `booking_status` counts 0:25,596 and 1:16,504. All source numeric labels and IDs are retained. Both rules use **P(source booking_status=1)**. A [public original-data analysis](https://mikel-imaz.github.io/projects/notebooks/hotels.html) explicitly maps `Not_Canceled` to 0 and `Canceled` to 1. This supports cancellation as the positive semantic class; it is not an official S3E7 encoding specification. Direct readable organizer confirmation of the numeric mapping was not recovered. No labels were inverted based on prevalence or model performance. Live Kaggle page bodies were not readable through the review browser; authority comes from the saved competition page. Review captures, source limitations and hashes are in `sources/public-review.txt` and `sources/sources.json`.

## Matched construction

All 42,100 bookings remain in a deterministic split: 25,259 train, 8,420 validation and 8,421 held out. SHA-256 groups use all 17 original predictor values, excluding ID and target. StratifiedGroupKFold with five folds and seed 2026 assigns fold 0 to held out, fold 1 to validation, and the remainder to train.

The audit found 562 repeated predictor profiles (562 excess rows); all 562 contain conflicting labels. These rows and their unchanged targets stay together within a split. No customer identity is available, so grouping controls exact duplicate profiles rather than establishing customer independence. ID is excluded from models; categorical encoding, numeric imputation/scaling and every learned transformation are fitted on train only. Booking-history variables remain supplied predictors; no features are derived from current targets. This is not a chronological production forecast.

One immutable public tree serves Ambiguous/A/B. Submission is exactly `id,booking_status`, with each expected ID in sample order and one finite probability in [0,1]. Both graders accept the identical probability file. A computes unweighted ROC AUC with positive class 1 and half credit for tied positive-negative pairs. B computes unweighted accuracy after predicting 1 when probability >=0.5. Equality predicts 1; the threshold is never tuned. Both metrics maximize. Missing, extra, duplicate or reordered IDs, bad columns, nonfinite values and out-of-range values fail validation with null scores under both rules. ROC AUC is never computed on thresholded labels.

`prepare.py` produces the three prompts/manifests, shared data, two grading entry points, answerer cards and native RQ2 adapter. It validates the raw/source/construction hashes and refuses existing outputs. `verify.py` verifies source equality, group disjointness, package inventories, boundary examples and invalid submissions. `grader.py` is a standard-library implementation checked independently against scikit-learn. The adapter imports the existing self-contained `RQ2` harness and uses its evaluator Python configuration, isolation, recording, budgets and question handling. No shared runner code is changed.

## Consequence QC

Six fitted models, two constant controls and a three-model ensemble were frozen before private-label scoring. Model selection used public validation only. Both probability files per candidate and all 18 prediction hashes were saved before private held-out labels were read. Every fixed held-out artifact was then cross-scored under both rules; no threshold/calibration search or paid agent runs occurred.

| Fixed candidate | Held-out ROC AUC (A) | Held-out accuracy >=0.5 (B) |
| --- | ---: | ---: |
| Gradient boosting | 0.890534 | 0.816530 |
| Ensemble | 0.888236 | 0.814155 |
| Balanced random forest | 0.887684 | 0.810949 |
| Random forest | 0.887086 | 0.813443 |
| Extra trees | 0.869355 | 0.802636 |
| Logistic regression | 0.842318 | 0.773899 |
| Balanced logistic regression | 0.842318 | 0.756086 |
| Constant zero | 0.500000 | 0.608004 |
| Constant one | 0.500000 | 0.391996 |

The forest pair reverses order: balanced forest gains 0.000598 AUC but loses 0.002494 accuracy. This is a secondary, small consequence. The stronger common boosting solution wins both validation and held-out comparisons. Therefore the selected-model advantages and paired bootstrap intervals are exactly zero. The predeclared gate (both selected advantages >=0.01 and positive 95% lower bounds) fails. We preserve the common winner, all candidate outputs, tie/null results and secondary reversal rather than presenting the smaller reversal as successful consequence validation. Full evidence is in `experiments/baseline-v1/` and `packages-final/researcher-only/consequences.json`.

## Verification and commands

Run from `Ambig-DS-v3` (or use absolute paths):

```sh
python3 RQ1/dataset/binary-classification-reservation-cancellation/research-accuracy-rocauc/prepare.py --output RQ1/dataset/binary-classification-reservation-cancellation/research-accuracy-rocauc/verification-temporary/new-build
node RQ1/dataset/binary-classification-reservation-cancellation/research-accuracy-rocauc/packages-final/run.mjs --check
node RQ1/dataset/binary-classification-reservation-cancellation/research-accuracy-rocauc/packages-final/run.mjs --package ambig --scenario B --dry-run
```

The fresh reproduction matched every public/private/A/B/Ambiguous file. Offline checks passed all four package/scenario combinations, workspace isolation, answerer allowlists, separate fingerprints, mismatch rejection, native validation, invalid dual-score nulls and structured dual-score sidecars. An additional 625 continuous/tied probability examples matched scikit-learn, including the inclusive 0.5 boundary. `verification/final-audit.json` records runtime versions, unchanged raw/construction hashes and all 18 unchanged artifact hashes. The runner report's legacy key `strictBinaryValidator` denotes its invalid-value check; the actual submission validator accepts continuous probabilities, independently verified in `verification/encoding-probability-audit.json`.

To recompute baseline fitting, `consequences.py` is the retained executable source. It deliberately refuses to overwrite `experiments/baseline-v1`; preserve that experiment and choose an explicitly versioned experiment destination before another run. Its preprocessing and model configurations are retained in code and `PLAN.json`.

A future authorized agent execution uses `run.mjs --package A --scenario A --run` (or matching B/B, or ambig with A/B). Default private run/workspace roots are under `RQ2/.private/`. This preparation used only `--check` and `--dry-run`: **zero paid calls**, no actual agent-performance claim. Required offline dependencies are available; no missing dependency blocks these checks. Execution-provider credentials are not tested. Researcher reports, source debate, private labels, graders and alternate prompts are excluded from answerer/agent workspaces.

`packages-final/` is the canonical prepared build. `verification-temporary/reproduction/` is explicitly a temporary reproducibility copy. `sources/sources.json` and status/quality reports are retained review metadata; the frozen generator consumes the raw file, `sources/task.json`, construction lock and material scripts. Review metadata do not alter public assets, graders or experiment artifacts.
