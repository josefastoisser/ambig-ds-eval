# predict-arbitrage: decision-f13051b9ab9a1c2ab7f9

Prepared matched Ambiguous/A/B packages for **macro F1 over {0,1} versus all-class micro F1**, with a shared threshold of **p >= 0.5**. This is an explicitly disclosed **researcher intervention**, not verified historical ambiguity or a recovered organizer clarification. The original ZIP is preserved unchanged.

| Status | Result |
| --- | --- |
| Preparation | Passed source/quote/hash checks, original-label and feature checks, matched prompts, invalid submissions, independent metric checks, and deterministic rebuild comparison. |
| Runner | Offline checks passed for ambig/A, ambig/B, A/A, B/B; native staging, leakage audit, answerer context, submission validation, distinct fingerprints, and private dual scoring. No live Docker/API experiment. |
| Consequence measurement | Completed 16 local candidates on fixed validation/heldout cohorts. Small point-estimate reversal; **meaningful two-way gains not demonstrated**. |
| Main adaptation-set criterion | **Not passed**: macro gain is small and its uncertainty interval spans zero. Preserve this result. |
| Human review / final acceptance | Pending. Historical ambiguity and a redistribution license remain unverified. |

## Evidence and rules

The active screening entry is in `sources/active-groups.json`, from `screening-2022-2023-sol-4000-prepared-20261101T162155Z/batch-1/decision_groups.json`. That run has no `preparation_queues/` files; preparation follows the active entry's exact assessment and evidence paths. Frozen full assessment, Stage 1/2 records, assembled evidence, original normalized task/thread, collection manifest, skill and quality criteria are under `sources/`; hashes and original V3-relative locations are in `sources.lock.json`.

The recovered Description explicitly names macro F1 (retrieved 31 October 2026; publication/version date unknown). Lucas Morin's question on 27 July 2023 names macro and micro F1. The sole recovered reply is an acknowledgment, without a scoring answer or verified organizer role. Stage 3 corrects the earlier stale assertion that this reply still needed recovery. Class-1 emphasis does **not** identify all-class micro F1. Positive-class F1 is a third metric and appears only as a diagnostic.

Live page checks recovered no readable Description/Evaluation body and could not access the discussion. They add no historical resolution. See `sources/web-recovery.json`. The accessible [official scikit-learn F1 reference](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html) supplies a metric reference, not proof of Kaggle's implementation. Independent checks use installed scikit-learn 1.9.1.

- **A:** `(F1_0 + F1_1)/2`, with `F1_c=2TP_c/(2TP_c+FP_c+FN_c)`. The recovered current official page supports macro averaging. The complete local operationalization is proposed, so `A_authority.established=false`; no historical organizer resolution is asserted.
- **B:** pool TP, FP and FN across **both** classes, then compute F1. In this single-label binary task this equals accuracy. Its basis is the participant's explicitly named micro alternative and generic F1 wording in the reconstructed evidence.
- **Shared:** finite probabilities in [0,1], endpoints allowed, threshold at p>=0.5, fixed classes {0,1}, no sample weighting, zero for undefined ratios, complete nonempty cohort, align by unique id, maximize. A missing class still contributes its fixed zero-denominator convention. The actual heldout contains both classes.

Macro represents equal class-level importance; micro represents overall correctness. These are proposed downstream priorities, not recovered organizer explanations.

## Researcher interventions and data

The exact macro-F1 sentence in the recovered Description is deliberately replaced by generic F1 wording. The unedited source is retained researcher-only. Thus, supplying all original current documentation would resolve the omitted decision. Other Description wording, including class-1 motivation, is retained. Shared instructions explicitly treat that emphasis as motivation while including both classes in scoring.

Other disclosed adaptations are local labeled holdout construction, assigned row IDs, consistent use of the actual target `Status` instead of `Category`/`TARGET`, adapted template IDs, a `sample_submission.csv` alias for harness staging, local submission instructions, and shared edge conventions. Discussion, original evaluation text, alternate prompts, labels, graders, cards, manifests and split membership are excluded from agent inputs. Answerers receive the selected public prompt, selected approved card and minimal public schema, with no researcher modeling recommendations or performance results.

All three raw members are inspected: **train.csv**, **test.csv**, **submission.csv**. Raw training contains **12,539 labels: 7,280 positive and 5,259 negative**. Original test has 299 rows without recovered labels; its submission file contains 299 ones and is a formatting template. It is never used as ground truth. The local template preserves that all-one placeholder convention with local test IDs.

| Cohort | Rows | Class 0 | Class 1 |
| --- | ---: | ---: | ---: |
| Public train | 10,023 | 4,225 | 5,798 |
| Private heldout | 2,516 | 1,034 | 1,482 |

Source training lacks IDs. `trainrow_XXXXX` identifies the zero-based source row, without encoding the label. Every original feature string and observed target is preserved. Canonical feature hashes, excluding target and assigned ID, determine the fixed outer split; duplicate groups cannot cross cohorts. No exact feature duplicates occur. There are no timestamps or trade/session identifiers; independence of related trades cannot be established. `Type_Network` is treated as a categorical feature, not an event identifier. The hidden Kaggle evaluation partition is not reproduced.

Archive SHA-256: `36002b4c2b1bc5d48d515e0fe5a66f32dd4c9450c92f7330e4667405660597d6`. Raw and member hashes are frozen in `raw.lock.json`. Rebuilding uses the user-provided archive. If missing, obtain it through Kaggle's authorized competition download route for `predict-arbitrage`; preparation does not download data. The permissive competition rules text is retained, but no explicit data redistribution license was recovered. No external release is claimed.

## Fixed-output consequence results

The candidate plan was frozen before fitting: two constants, six logistic variants, four random/extra-tree variants and four histogram-gradient-boosting variants. Models include unweighted and class-weight variants; threshold tuning is disabled. Numeric preprocessing and one-hot encoding are fitted only on fitting rows. No resampling, calibration, synthetic targets, paid agents or further search based on heldout results was performed.

A disjoint group-hash split of public training provides **7,497 fitting rows and 2,526 validation rows**. A and B independently select from the same validation predictions; exact ties use frozen candidate order. All candidates are then refitted on all 10,023 public training rows. All heldout prediction artifacts are saved before loading heldout labels. Combined fitting/prediction time for the entire bank was about 49 seconds on this host; each fit uses one CPU thread. Versions, warnings, durations, predictions and artifact hashes are retained.

| Validation-selected model | Heldout macro F1 (A) | Heldout micro F1 (B) | Confusion [[TN,FP],[FN,TP]] |
| --- | ---: | ---: | --- |
| A: balanced random forest | 0.635296 | 0.641494 | [[643,391],[511,971]] |
| B: default histogram gradient boosting | 0.634249 | 0.658585 | [[504,530],[329,1153]] |

- A's heldout gain under A: **+0.001047**, paired 95% bootstrap interval **[-0.015638, +0.016713]**.
- B's heldout gain under B: **+0.017091**, paired 95% bootstrap interval **[+0.001590, +0.032989]**.
- The predeclared meaningful-gain threshold was 0.005 under **each** rule, with both interval lower bounds above zero. It is not met.
- All **120** candidate pairs are retained: **35** strict heldout ranking reversals, **0** macro ties and **1** micro tie. Validation winners differ. Heldout-best candidates are reported descriptively and are never substituted for the validation selections.

The 2,000 paired bootstrap resamples use observed feature groups and fixed selected models, seed 2026. They do not capture model-fitting/selection uncertainty or unobserved trade/time dependence. Different absolute metric values alone are not consequence evidence. The mathematical fixture is separate in `packages-final/researcher-only/mathematical-witness.json` and is never treated as dataset labels or empirical predictions.

See `experiments/modest-baselines-v1/RESULTS.md` for **all 16 confusion matrices and both validation/heldout scores**, and `consequences.json` for complete comparisons and uncertainty. Each heldout CSV has a dual-score `*.evaluation-rules.json`. Independent auditing recomputes metrics and confusion matrices from saved CSVs with scikit-learn, checks selection, hashes and all preserved ties, and cross-scores against the canonical graders.

## Layout and reproducibility

`prepare.py` reads and validates frozen evidence IDs/hashes, the construction lock and raw members. It materializes every prompt, public file, grader entry point, answerer card, manifest, `run.mjs` and core audit record. It uses Python >=3.11's standard library, without network or LLM calls. Local baseline/independent checks use numpy, pandas, scipy, scikit-learn and threadpoolctl; the versions used are pinned in `requirements-baselines.txt`. Host runner imports only this V3's RQ2 modules and selects evaluator Python using `RQ2/config.mjs`. No sibling checkout or machine-specific runtime interpreter is required.

`packages-final/` is canonical. `archive/baseline-build-v1/` preserves the exact original experiment build **and implementation**. The final adapter reduces answerer context to schema plus approved card; public files, prompts, references, graders and cards are byte-identical to the original baseline build. `verification/answerer-context-promotion.json` records both build hashes. `verification/canonical-cross-scores.json` confirms identical scores for every fixed prediction under the canonical graders. No prediction generation or selection was repeated for this change.

`verification-temporary/` contains clearly marked draft/staging/rebuild residues. This host denied directory rename/deletion even with an escalated attempt. Canonical files were promoted by copy after preserving the original build; reproduction reports were retained before attempted cleanup. These residues are not alternate accepted builds or experiment results.

Important verification records:

- `verification/final-preparation.json`: final source/data/grader checks and deterministic reproduction.
- `packages-final/researcher-only/runner-checks/latest.json`: final native offline checks for all packages/scenarios.
- `verification/final-dry-runs.json`: credential-free plans and scenario mismatch rejection.
- `verification/final-consequences-audit.json`: saved-output, independent-metric and canonical-build audit.
- `packages-final/researcher-only/BUILD.json`: frozen public/private/prompt inventories and construction hashes.
- `packages-final/researcher-only/consequences.json`: separate consequence status and evidence pointers.

From any working directory:

```bash
case_dir=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/predict-arbitrage/decision-f13051b9ab9a1c2ab7f9

# Fresh rebuild only: existing outputs are refused.
python3 "$case_dir/prepare.py" --group-id decision-f13051b9ab9a1c2ab7f9 --seed 2026 \
  --raw-data /Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/data/downloads-2022-2023/predict-arbitrage/predict-arbitrage.zip \
  --output "$case_dir/verification-temporary/rebuild-manual"

# Report filenames must also be fresh.
python3 "$case_dir/verify.py" --reproduce --report "$case_dir/verification/recheck-manual.json"
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package A --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package B --scenario B --dry-run

# Optional local rerun: preserve the existing bank.
python3 "$case_dir/baselines.py" --output "$case_dir/experiments/modest-baselines-rerun"
```

For an explicitly authorized future live experiment, configure the pinned images and private model settings described in `RQ2/README.md`, then use:

```bash
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --condition Ordinary --model MODEL_ID --run
```

Ambiguous defaults to scenario A; `--scenario B` selects B's approved answerer card. Resolved A/B require the matching scenario. Default budget is 30 minutes for every package; an explicit `AMBIG_DS_EXECUTION_LIMIT_MS` override is honored identically. Run and workspace roots default to `RQ2/.private/` and accept `--runs-root`/`--workspace-root` overrides. Native isolation, questions, recording, budgets, artifact export and finalization remain owned by RQ2. Each attempt saves both complete grader results, artifact hash, package, scenario and intended scenario in private `evaluation-rules.json`; malformed submissions have null scores.
