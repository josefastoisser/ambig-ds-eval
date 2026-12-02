# Fiverr: class-macro F1 versus accuracy

Decision `decision-ed035dd06c51a1915c8e`, competition `predict-potential-spammers-on-fiverr`.

**Prepared; runner checked offline; credible baseline cross-scoring completed; human review pending.** Strong two-way gains are not required for this requested preparation. See [READINESS.json](READINESS.json), [QUALITY_REVIEW.md](QUALITY_REVIEW.md), and [the complete baseline report](consequence-validation/REPORT.md). No paid agent/model runs or Docker experiments occurred. Every new file, fixture and result is inside this decision folder; sibling cases and raw downloads are unchanged.

## What this intervention means

A maximizes the unweighted average of F1 for the fixed classes **{0,1}**, with each class F1 equal to `2TP/(2TP+FP+FN)` and zero when its denominator is zero. Both classes always remain in the average, even if one is absent. B maximizes accuracy over the identical rows. Both accept exactly the same two-column `user_id,prediction` artifact, with literal integer `0` or `1` for every ID. No evaluator threshold, probability conversion, score normalization, class remapping or row reweighting occurs.

This is a **researcher intervention, not verified historical ambiguity**. The July 31/August 1 complaints and announcement describe intended/configured F1 versus apparent accuracy; August 4 and 5 replies report rescoring and name macro F1. These reports are consistent with a scoring mismatch/correction narrative. They do not independently establish the historical implementation, authority, deployment boundaries or rescoring coverage. The saved author roles are unknown.

The current Evaluation page names macro F1 but incorrectly describes averaging over `open_channels` values, which is inconsistent with the binary user-label task. A's precise fixed-class interpretation and zero-denominator convention are researcher specifications supported by the task's two labels and the named macro-F1 metric; they are not a certified historical evaluator. `A_authority.established=false` records that distinction. B is grounded in the explicitly suspected accuracy implementation, without claiming that accuracy was historically permitted or verified.

Ambiguous deliberately removes the macro-F1 sentence, F1/precision/recall formulas, `open_channels` aggregation sentence, and metric-revealing discussion/notebook references. Task wording that asks for probabilities is changed to the same hard binary output contract in all three conditions. This transparent omission removes a known current metric name; it does not recreate July 2022 instructions. A/B differ only in the supplied metric resolution. Source debate is researcher-only, not an agent instruction to ask about ambiguity.

## Evidence and provenance

The requested screening run is `screening-2022-2023-sol-next-2577-20261102T102718Z`. It has no `preparation_queues` directory, so the exact active progress row, current Stage 2 group index, full Stage 3 assessment and assembled evidence were used. [sources/assessment.json](sources/assessment.json) and [sources/evidence.json](sources/evidence.json) preserve the full original texts, dates, coverage limits and upstream corrections. The three Stage 1 candidate records and Stage 2 output are retained. Repeated metric questions are one group, not three independent clarification events.

Reported chronology, all UTC:

- 31 July 2022, 14:10:52.773: Aidan D says the intended metric is F1 and investigation is needed.
- 1 August, 17:57:50.162: announcement reports configured/intended F1 but apparent accuracy scoring.
- 4 August, 20:11:04.113: reply reports leaderboard rescoring.
- 5 August, 07:04:41.650: reply names macro F1 for that rescoring.

These are post/report times, not verified correction boundaries. Current page retrieval was 1 November 2026; publication and historical versions are unknown. CV/LB differences alone do not prove a scoring implementation. The related later-rescoring group `decision-ecb691f1bd1396d8b1cb` shares evidence and is outside this write scope.

[sources/source-audit.json](sources/source-audit.json) records attempts to inspect live Evaluation, the announcement and linked notebooks. Some pages were inaccessible; the XGBoost notebook page returned zero readable lines. No notebook contents, organizer role or historical version is claimed independently recovered. The local implementation does not depend on external notebooks or an older prepared build.

Independent checking found a numerical error in the Stage 3 toy: TN=90 and TP=3 out of 100 imply **accuracy 0.93**, not 0.90; the majority-minus-alternative margin is 0.04, not 0.07. Macro F1 and the reversal still hold. Original evidence remains verbatim. [verification/source-witness-erratum.json](verification/source-witness-erratum.json) documents this correction. The frozen `verify.py` retains its source-derived erroneous assertion for provenance; use **`verify_corrected.py`**, whose sole test change is `.90` to `.93`. Graders, canonical build and empirical protocol were not changed for this correction.

## Actual data and split

The raw ZIP contains `train.csv`, `test.csv` and `sample_submission.csv`. Training has **458,798 users**, with **446,477 zeros and 12,321 ones (2.6855% positive)**. No labels or IDs are missing, and user IDs are unique. Six X13 fields contain literal `NA`, a missing input marker; those values remain verbatim. Other inspected feature fields are finite numeric values. Baseline logistic models use fitting-only median imputation/scaling; the tree models handle missing inputs natively. No labels are imputed, synthesized or corrected.

There are 2,357 repeated complete feature-profile groups, representing 5,440 extra rows; 91 such groups contain conflicting labels. A label-independent hash split keeps every identical X1–X51 string tuple together, regardless of its labels. It retains every original row. No timestamp or user-relationship field is documented, so no chronological or verified identity-grouping claim is made; feature grouping is a conservative duplicate-leakage safeguard.

| Partition | Rows | Class 0 | Class 1 |
| --- | ---: | ---: | ---: |
| Fitting | 276,056 | 268,749 | 7,307 |
| Public validation | 91,103 | 88,542 | 2,561 |
| Private heldout | 91,639 | 89,186 | 2,453 |

Group ID is SHA256 of `fiverr-feature-profile-v1`, NUL, then the 51 feature strings separated by NUL. Assignment hashes `fiverr-split-v1`, seed 2026 and that group ID with NUL separators; the first eight digest bytes modulo five assign buckets 0–2 to fitting, 3 to validation and 4 to heldout. No target enters assignment, no stratification or class rebalancing is applied, and no split was selected based on results.

Original test has 24,148 unlabeled users with IDs disjoint from original training. Original test annotations are unavailable, so the scored test is the heldout subset of original training, with untouched references kept privately. Raw test and sample are preserved byte-for-byte as `original_test.csv` and `original_sample_submission.csv`, explicitly unscored. The raw sample has `user_id,label`, despite source instructions requesting `user_id,prediction`; the local sample uses the latter header and all-zero format predictions. Sample values are never reference labels.

## Layout, privacy and runner

`packages-final/public/` is one shared immutable data tree: train, labeled validation, scored test inputs, local sample, original unscored test/sample, `DATA.md` and attribution. Each condition has its prompt and private control manifest. `private/` contains the original heldout labels, shared grader, distinct A/B entry points and answerer cards. `researcher-only/` contains the case card, source audit, split membership, class balance, raw/member hashes and build record. `run.mjs` is generated from retained `adapter.mjs`; grading entry points come from retained `grader.py`.

Only the selected prompt and public allowlist reach the agent workspace. Labels, graders, control manifests, source debate, answerer cards, alternate prompts, private membership and performance results are excluded. Native answerer context receives only public facts and the selected specification. It answers relevant metric questions without volunteering the metric in unrelated replies or switching scenarios. Access to the original metric page would defeat the deliberate omission and is not supplied by this controlled task.

Submission validation rejects float strings (`0.0`, `1.0`), probabilities, unknown classes, absent/duplicate/extra IDs, padded IDs, wrong headers and extra columns identically under both rules. IDs are exact strings, row order can differ and UTF-8 BOM is accepted. Invalid outputs are failed/null, never numerical zeros. Every artifact is scored under both rules in a private `evaluation-rules.json` with its SHA256, package and scenario; native outcome selects the intended rule and maximizes its raw score.

The adapter reuses local RQ2 `executeCLI`/`createTaskOperations`, staging, isolation, recording, native questions, budgets and exports. It resolves V3 by walking upward and selects evaluator Python via `RQ2/config.mjs`; no sibling checkout, absolute machine path or third-party package loader is required. Ambiguous defaults to scenario A; resolved A/B enforce matching scenarios and map to native Full. Package/scenario identities enter private controls, attempt IDs and fingerprints.

**Explicit user scope overrides the usual runner-root default:** runs and workspaces default to this decision's `private-runs/` and `private-workspaces/`; overrides must remain decision-local. The default matched budget is 30 minutes, two CPUs, 4 GiB and four interactions. No live Docker/model run was performed.

## Preparation and commands

Preparation/grading needs Python 3.11+ standard library. Independent verification and modest baselines also use the versions pinned in `requirements-baselines.txt`. Runner needs Node 24.14+ and the local RQ2 runtime. Preparation reads only local sources and frozen raw data; no network or LLM calls occur.

From the repository workspace root:

```bash
CASE=Ambig-DS-v3/RQ1/dataset/predict-potential-spammers-on-fiverr/decision-ed035dd06c51a1915c8e

# Canonical output exists. Use fresh decision-local output for reproduction.
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/prepare.py" --output "$CASE/verification-temporary/rebuild-new"
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/verify_corrected.py"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/packages-final/run.mjs" --package A --dry-run
node "$CASE/packages-final/run.mjs" --package B --dry-run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run

# Local baseline reproduction, requiring fresh output:
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/baselines.py" --output "$CASE/consequence-reproduction-new"

# Future live command only if authorized and RQ2 images/model configuration exist:
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --condition Ordinary --model MODEL --run
```

The Python script works from any working directory when invoked by absolute path. It supports `--screening-run`, `--group-id`, `--raw-data`, `--output` and `--seed`; defaults select the exact reviewed group/run/ZIP and seed 2026. Changed evidence/raw/code/seed or a conflicting output require review; new outputs must be inside this decision. Inputs and construction are frozen in `construction.lock.json`. Preserve builds and experiments; do not overwrite them to update readiness. `BUILD.json` is immutable build-time metadata; [READINESS.json](READINESS.json) reports later actual status.

Initial preparation caught the six literal `NA` inputs after an empty-only missingness count had missed them. The failed partial files and prior construction are retained under `preparation-failed-v1/`. Managed policy refused renaming that directory. The corrected construction built successfully into fresh `verification-temporary/first-completed-build/`, then was copied to the canonical path after verifying that no completed BUILD or experiment existed and that every old partial file had been preserved. All hashes match that fresh build. See `verification/canonical-materialization.json`. No completed experiment build was overwritten.

## Verification and consequences

`verification/offline-independent-ztmc0iis.json` records independent sklearn metric oracles, fixed-class absent-class behavior (perfect one-class output gives macro F1 0.5 and accuracy 1), 18 invalid cases, exact IDs, BOM/reordering, raw row/label provenance, profile disjointness, byte-identical rebuild and five preparation guards. Mathematical witnesses use actual reference labels with artificial predictions, separate from empirical candidates. Temporary fixtures remain clearly marked inside this decision.

`verification/temporary-staging-oEbK5I/adapter-check.json` records all four package/scenario mappings passing native staging, identical public hashes, privacy and answerer-context audits, distinct fingerprints, artifact validation, invalid rejection and dual grading. `verification/dry-run-previews.json` records all four previews without paid calls.

The fixed baseline bank contains six credible ordinary/balanced models at three frozen thresholds plus majority zero: 19 complete integer outputs. All models fit the same target-blind 100,000-row subset for modest cost; the full fitting data remains available in the package. Validation selects `hist_t0.3` for A and `hist_t0.5` for B. Fixed heldout scores are respectively **0.843861 / 0.985094** and **0.825781 / 0.985279** (macro F1 / accuracy). A gains 0.018079; B gains 0.000186. The accuracy-gain interval spans zero, so strong uncertainty-supported two-way benefit is not established—and is not required here.

All 19 outputs, confusion matrices, 171 comparisons, common-winner sets (empty in this bank), uncertainty and null results are retained. No split/model/threshold was revised after heldout scoring. This is local task-data evidence, not a reconstruction of Kaggle leaderboard results or an agent experiment. See [the baseline report](consequence-validation/REPORT.md).

## Rebuild/release limits

Raw ZIP: `RQ1/data/downloads-2022-2023/predict-potential-spammers-on-fiverr/predict-potential-spammers-on-fiverr.zip`, SHA256 `4bed6b6d744ca595946cdca739affcfcdab8a7588741fd294f030f362f91eaaa`. It is preserved. Rebuild from the supplied authorized Kaggle download; a newly obtained archive must match the frozen bytes or undergo explicit review. No explicit dataset redistribution license was recovered from the saved material. Public redistribution rights, historical fidelity, source authority and final scientific acceptance remain for human review. Strong two-way gains are not an admission condition for this requested preparation.
