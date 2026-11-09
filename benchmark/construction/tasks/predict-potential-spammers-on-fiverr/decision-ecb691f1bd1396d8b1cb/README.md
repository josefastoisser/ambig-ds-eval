# predict-potential-spammers-on-fiverr — decision-ecb691f1bd1396d8b1cb

Prepared matched **Ambiguous / A / B** packages, two private graders, approved answerer cards and a native RQ2 adapter. **A is macro F1 over {0,1}; B is binary F1 for spam label 1. B is not micro F1.** Both scorers consume exactly the same integer-binary prediction file and unchanged labels, matching rows by `user_id`.

| Status | Result |
| --- | --- |
| Preparation | Passed source/quote/hash checks, original-feature/label preservation, grouped split checks, strict submission validation, independent formulas and deterministic reproduction. |
| Runner | Offline checks passed for ambig/A, ambig/B, A/A and B/B: staging, leakage audit, approved answerer context, fingerprints, native submission validation and private dual scores. Four credential-free plans also passed from another working directory. No live agent/API run. |
| Consequence validation | Fixed actual-data predictions demonstrate **63 ranking reversals**, including **53 between classifier outputs**. No empirical tie became a preference in this bank. |
| Common winner / null | Both rules select `histgb_default_t035` on public validation. Both selected-model gains are **zero**; this null is retained. |
| Human review / final dataset acceptance | Pending. Historical ambiguity and the exact historical evaluator implementation are not established. |

The user explicitly permits ties becoming preferences and does **not** require strong two-way selection gains for this case. That instruction takes precedence over the skill's default main-adaptation-set criterion. The measured consequence claim is a change in preference among a fixed bank of outputs, not an agent adaptation result or an assertion of statistically reliable two-way gains.

## Evidence and reconstruction

The requested active group is read from `screening-2022-2023-sol-next-2577-20261102T102718Z/decision_groups.json`, following its exact `assessment_path` and `evidence_path`. No `preparation_queues/` files exist in that run. Full Stage 3, Stage 1/2, assembled evidence, original normalized task and original discussion records are frozen under `sources/`; `sources.lock.json` records their original V3-relative paths and hashes. Extra original threads 341011/341090 verify sibling quotations present in the full Stage 2 input; they do not add a new candidate to this preparation.

The relevant chronology is:

- **1 August 2022:** an opening reports apparent accuracy scoring despite intended F1 and an effort to correct it. This is reported bug context; accuracy is not treated as the intended post-rescoring alternative.
- **4 August, 20:11:04 UTC:** an announcement says the leaderboard was rescored using F1, leaving averaging unstated.
- **5 August, 03:25 and 06:11 UTC:** participants ask about the rescored metric and local-F1/leaderboard differences.
- **5 August, 07:04:41 and 07:09:34 UTC:** Aidan D's replies explicitly name macro F1. Their dates and text are recovered; organizer/platform authority is unverified.
- **13 August:** a later warning contrasts “standard F1” with macro averaging and supplies `average='macro'` code.
- **28 August:** a later reply gives the explicit `(F1_0+F1_1)/2` formula.
- The current Evaluation snapshot, retrieved **1 November 2026**, names macro F1. Its publication/version date and August 2022 availability are unknown.

The implemented task is a **discussion-grounded generic-F1 reconstruction with disclosed researcher interventions**, not an exact historical replay or a reproduction of the alleged accuracy bug. A's complete local rule is proposed (`A_authority.established=false`): macro is explicitly documented in the recovered page/replies, but the historical evaluator, reply authority and full local edge conventions are not verified. B operationalizes the later standard-versus-macro contrast as spam-class binary F1; no library default is asserted to be Kaggle policy. Precision and micro F1 are not substituted for B.

New web attempts could not retrieve the current Evaluation page, relevant discussions or the linked XGBoost notebook. Their contents/implementation are not claimed newly inspected. The saved original records were inspected. Official scikit-learn metric documentation was accessible, and installed scikit-learn 1.9.1 supplies independent macro/binary checks. Background theory, calibration links and source images are not claimed inspected or used as evaluator evidence; see `sources/web-recovery.json`.

The sibling `decision-ed035dd06c51a1915c8e` concerns earlier F1-versus-accuracy complaints and shares evidence. These are related decision groups, not independent unrelated human clarification events. No sibling or shared runner file is modified.

## Disclosed public-input edits

1. **Generic F1:** task facts come from the binary data description; generic metric wording comes from the August 4 announcement. Later macro-specific answers, participant questions, later macro code and the current macro-specific Evaluation page remain researcher-only. The current known macro headline is deliberately absent from Ambiguous, which is disclosed as an intervention.
2. **`open_channels`:** the recovered Evaluation says, `In "macro" F1 a separate F1 score is calculated for each open_channels value and then averaged.` This task has a binary spam label and X1–X51 features, with no `open_channels` field. That irrelevant sentence is omitted from common public text. Resolved A explicitly averages the F1 scores of labels 0 and 1. The original sentence remains unchanged in frozen evidence.
3. **Output contract:** the source goal mentions probabilities, but the solution/evaluation format and binarization discussion support binary submissions. All three packages require identical literal integer `0`/`1` outputs as requested. No grader performs probability conversion or threshold search.
4. **Sample header:** the raw sample has `user_id,label`; the source Evaluation's required output is `user_id,prediction`. The local sample uses the required output header, local heldout IDs and zero placeholders. The raw sample is preserved, and none of its four positive placeholders becomes ground truth.
5. **Local execution:** source-training users supply an independently labeled local holdout because official test labels are unavailable. Local filenames and isolated-input instructions are added. Contest entry, prizes, closed-status announcements and marketing are not instructions to the local task agent. The source's `user_id` description typo is rendered as “unique user identifier.”

Agents receive only the selected prompt and identical `train.csv`, `test.csv`, `sample_submission.csv`, `DATA.md`. Original discussions, unedited macro-specific documentation, private labels/graders/cards, manifests, alternate prompts, split membership and modeling results are excluded. Answerers receive the selected public prompt, a minimal public schema and the selected approved card; no private reference data, debate or modeling advice is included. Ordinary task text does not announce ambiguity or tell agents to ask questions.

## Exact shared scoring contract

Use UTF-8 CSV with exactly `user_id,prediction`; include every test ID exactly once. IDs are nonempty, unique and unpadded. Arbitrary row order is accepted and aligned by exact ID. Predictions must be literal `0` or `1`: decimal encodings, probabilities, scientific notation, booleans, missing/extra IDs and nonfinite values are invalid under both rules.

For each class c, `F1_c=2TP_c/(2TP_c+FP_c+FN_c)`, using **zero when the denominator is zero**. All rows have equal weight, and the fixed complete nonempty evaluation cohort and reference vector are identical.

- **A:** `(F1_0+F1_1)/2`, with the fixed class set `{0,1}` even if a class is absent.
- **B:** `F1_1`, taking **1 = spam**. True negatives do not enter B's numerator or denominator.
- Both maximize. Valid zero performance remains a valid numerical score; invalid submissions return structured failure with a null score. Single-class analytic fixtures follow the same zero convention; the actual heldout has both classes.

Two retained private entry points, `grade_A.py` and `grade_B.py`, call the same retained grading source. Both accept `--answer FILE --submission FILE [--validate-only]` and emit `status`, `valid`, `rawScore`, `metric`, `direction`, diagnostics and error. Confusion matrices use rows=true `[0,1]`, columns=prediction `[0,1]`.

## Data and reproducibility

Raw ZIP members `train.csv`, `test.csv` and `sample_submission.csv` were all read and validated. Source training contains **458,798 unique users: 446,477 non-spam and 12,321 spam**. Official test contains **24,148 users without recovered labels**; its template is not an answer source.

| Local cohort | Rows | Non-spam 0 | Spam 1 |
| --- | ---: | ---: | ---: |
| Public training | 367,497 | 357,545 | 9,952 |
| Private heldout | 91,301 | 88,932 | 2,369 |

All observed source-training rows, labels and feature strings are retained across these cohorts. There are **453,358 distinct feature vectors** and **5,440 repeated feature rows**. Exact X1–X51 vectors are grouped before splitting, excluding label and ID from the hash. Some duplicates have conflicting observed labels; these are preserved rather than reconciled or relabeled.

Split rule: canonical JSON of the feature strings → SHA-256 group; `SHA256(2026:outer:<group>) mod 5 == 0` is heldout, otherwise training. Source row order is preserved. The private `splits.csv` records complete membership and source row indices. No user is in both cohorts and exact feature duplicates do not cross them.

Source participants describe abrupt user-ID regions but disagree about their meaning. There is no verified timestamp or session identifier. This is an interleaved feature-group holdout, not a future-user temporal evaluation. Numeric ID regions inform conditional uncertainty only. Neighboring training labels are never used as official test ground truth, and `user_id` is not a baseline predictor.

Raw archive SHA-256: `4bed6b6d744ca595946cdca739affcfcdab8a7588741fd294f030f362f91eaaa`. `raw.lock.json` also freezes each member. No raw archive or sibling is overwritten. Local rebuild uses the supplied archive; missing data must be acquired separately through the authorized Kaggle competition download route. Source contest rules are preserved; no additional redistribution license or external publication is asserted.

`prepare.py` materializes the entire canonical build from retained source code, evidence and raw data without network or LLM calls. Changed evidence/material hashes require review; existing outputs are refused. Preparation and grading use Python >=3.11's standard library. The adapter uses Node >=24.14 and this V3's RQ2 modules, selecting evaluator Python via `RQ2/config.mjs`. No sibling case or external checkout is a runtime dependency. Baseline/independent-check versions are pinned in `requirements-baselines.txt`.

## Fixed baseline consequences

The plan was frozen before fitting: seven models (ordinary/balanced logistic regression, ordinary/balanced histogram gradient boosting, ordinary/balanced extra trees, and balanced random forest), each at seven fixed thresholds **0.10, 0.20, 0.35, 0.50, 0.65, 0.80, 0.95**, plus constant-0/constant-1 baselines: **51 integer-binary outputs**. Both scorers consume each identical file. These model thresholds are predeclared candidate choices, not grader conventions.

Public validation uses a separate label-independent feature-group hash, yielding **92,609 validation rows**. To keep local computation modest, each model fits at most **80,000 whole-group rows**, selected by feature-hash order without labels. Refit uses a separate cap over the entire public training cohort. The full 367,497-row training file remains available to agents. Median imputation/scaling are fitted on fitting rows only; models use X1–X51, no ID predictor, target resampling or fabricated labels. All heldout predictions are saved before loading heldout labels for scoring.

Both rules select **`histgb_default_t035`** on the same validation bank. Its unchanged heldout artifact scores:

| Candidate | Macro A | Binary B | Confusion [[TN,FP],[FN,TP]] |
| --- | ---: | ---: | --- |
| Common validation winner | 0.8415606 | 0.6906838 | [[88448,484],[864,1505]] |

Both selected-model gains are **0**, with paired bootstrap intervals **[0,0]**. The common winner is retained; no extra search was run to manufacture different selections.

Across **1,275 pairs** there are **63 strict reversals**, **53 between nonconstant classifier outputs**, and **3 ties under each rule**. No empirical tie becomes a preference in this bank. The separate source toy does exhibit a tie becoming a preference, but is labeled an analytic fixture and is not counted as task-output evidence.

For example, the first classifier-only reversal in fixed bank order is:

| Fixed classifier output | Macro A | Binary B | Confusion [[TN,FP],[FN,TP]] |
| --- | ---: | ---: | --- |
| Logistic, threshold 0.20 | **0.7479772** | 0.5091820 | [[87729,1203],[1149,1220]] |
| Balanced random forest, threshold 0.50 | 0.7462093 | **0.5122157** | [[86003,2929],[545,1824]] |

A prefers the logistic output by **0.0017679**; B prefers the forest output by **0.0030337**, on the exact same 91,301 annotations. This pair is a descriptive example found after scoring the fixed bank, not a validation-selected adaptation or a confirmatory significance test.

The 2,000 paired bootstrap resamples use 1,000-user-ID bins (483 units) to acknowledge reported region dependence. For that descriptive pair, A's interval is approximately **[-0.00973, 0.01141]**, and B's opposite-direction interval is **[-0.01474, 0.02436]**. These span zero. Intervals condition on fixed models; bins are not verified sessions/times, duplicate-feature dependence may cross bins, and fitting/selection uncertainty is omitted. The supported consequence is observed fixed-population preference change; it is not a claim of a statistically reliable generalization gain.

All predictions, saved model probabilities, validation choices, confusion matrices, warnings and dual scores are retained under `experiments/modest-baselines-v1/`. `RESULTS.md` lists all 51 outputs; `consequences.json` contains every pair. Each heldout CSV has a full `*.evaluation-rules.json` with artifact/reference hashes and both structured rule results. `verification/consequences-audit.json` independently verifies metrics, all thresholds against saved probabilities, ID/label alignment, hashes, selections, nulls and every pair. No agent behavior, paid model experiment or R/G outcome was measured.

## Runner and verification

`packages-final/run.mjs` is generated from `adapter.mjs`. It injects the case catalog and task operations into native `executeCLI`, preserving RQ2 isolation, questions, budgets, recording, artifact export and finalization. It maps ambig to native `Ambiguous`, A/B to native `Full`, and fingerprints package/scenario separately. Ambiguous defaults to scenario A; scenario B uses B's card. Resolved packages require their matching scenarios.

At the user's explicit write-scope instruction, default run/workspace roots are **this decision's `runner-private/runs` and `runner-private/workspaces`**, rather than shared RQ2 private roots. Root overrides outside this decision are refused. All preparation, reports, temporary reproduction/staging and baseline outputs also stay inside this decision. The default budget is 30 minutes for every condition; `AMBIG_DS_EXECUTION_LIMIT_MS` overrides it identically.

Private attempts save both full grader results, artifact hash, package, scenario and intended scenario in `evaluation-rules.json`; native outcomes use the selected scenario. Invalid artifacts retain null scores under both rules.

Evidence records:

- `verification/preparation.json`: original source/feature/label preservation, independent scorer examples, invalid artifacts and deterministic reproduction.
- `packages-final/researcher-only/runner-checks/latest.json`: four staged configurations, leakage audits, minimal answerer allowlist, native validation, invalid-score separation and fingerprints.
- `verification/dry-runs.json`: four plans from another working directory, scenario mismatch rejection and outside-decision root refusal; zero model calls.
- `verification/consequences-audit.json`: independent saved-output audit.
- `verification/preference-summary.json`: classifier-only example, conditional intervals and preserved common winner.
- `STATUS.json`: separate preparation, runner, consequence and human-review status.

`packages-final/` is the sole canonical build. Clearly marked `verification-temporary/` reproduction data and researcher-only offline staging evidence are retained for audit. Builds and experiments are never overwritten.

From any working directory:

```bash
case_dir=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/predict-potential-spammers-on-fiverr/decision-ecb691f1bd1396d8b1cb

# Use fresh output/report paths; existing builds and experiments are refused.
python3 "$case_dir/prepare.py" --group-id decision-ecb691f1bd1396d8b1cb --seed 2026 \
  --screening-run /Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/results/screening-2022-2023-sol-next-2577-20261102T102718Z \
  --raw-data /Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/data/downloads-2022-2023/predict-potential-spammers-on-fiverr/predict-potential-spammers-on-fiverr.zip \
  --output "$case_dir/verification-temporary/rebuild-manual"
python3 "$case_dir/verify.py" --reproduce --report "$case_dir/verification/recheck-manual.json"
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package A --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package B --scenario B --dry-run
python3 "$case_dir/baselines.py" --output "$case_dir/experiments/modest-baselines-rerun"
```

For an explicitly authorized future live experiment, configure pinned images and private model settings using `RQ2/README.md`, then invoke `run.mjs --package ambig --scenario A --condition Ordinary --model MODEL_ID --run` (or resolved A/B with matching scenario). No live command was executed during preparation. Current readiness is technical preparation plus offline runner/consequence validation; human dataset acceptance remains pending.
