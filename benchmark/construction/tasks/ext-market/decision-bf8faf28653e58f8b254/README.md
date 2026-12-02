# ext-market: inferred weighted F1 versus macro F1

Decision `decision-bf8faf28653e58f8b254`.

This is the **user-requested researcher reconstruction of an averaging-rule comparison**, not confirmed historical ambiguity. The original Stage 3 assessment excluded a scoring-coverage comparison because it found no supported pair of evaluation masks. That exclusion is preserved. Your explicit weighted-versus-macro request supplies the new construction scope; it does not retroactively change the human question or turn a reported metric replacement into clarification of an unchanged rule.

Actual preparation, runner, empirical-check and human-review states are reported separately in [READINESS.json](READINESS.json). Results and every fixed candidate are in [consequence-validation/REPORT.md](consequence-validation/REPORT.md). Strong two-way gains are not required. No paid agent/model runs or live Docker experiments were made.

## Rules and authority

The same integer three-class output is scored against the same fixed references under both rules:

- **A, inferred support-weighted F1:** `sum_c (n_c/N) F1_c`, where `n_c` is the reference support of class c on the fixed scored rows.
- **B, macro F1:** `(F1_0 + F1_1 + F1_2)/3`.

The fixed class set is `{0,1,2}`. Each class F1 is `2TP/(2TP+FP+FN)` and is zero for a zero denominator. Rows have equal weight; A's support averaging is part of its metric. No class is merged, remapped, relabeled, synthesized or reference-balanced. Both scores maximize and use the same exact `id,result` contract. Invalid artifacts are failed/null, not numerical zero. Literal `0`, `1`, `2` are required; probabilities and float strings are rejected. Row order may differ; IDs match exactly and UTF-8 BOM is accepted.

**A is inferred, not verified.** For a constant class-k output with reference proportion p, support-weighted F1 equals `2p²/(1+p)`. Applied to the current page's published proportions, this closely explains the reported constant scores. It does not verify the earlier scorer, historical applicability of those proportions, the scoring subset or display rounding. `A_authority.established=false` records this distinction.

The 25 June 2023 reply explicitly reports changing the metric to macro F1 and updating test/submission files. Author role and actual implementation remain unverified. B is grounded in that reported replacement, not an established earlier permitted interpretation. The later binary tracks are different tasks and are not used as matched conditions here. Both local conditions preserve the downloaded dataset's original three-class meanings and labels.

Ambiguous retains the shared per-class F1 formula and omits only the averaging resolution. It withholds metric-change discussions and the current Evaluation page's commitments. Published original-test proportions are not supplied as if they were local holdout statistics. The other instructions and public files are identical. Ordinary prompts do not announce ambiguity or tell an agent to ask.

## Evidence and history

[sources/assessment.json](sources/assessment.json) and [sources/evidence.json](sources/evidence.json) preserve the full exact group assessment and original assembled pages/discussions. Stage 1, Stage 2, the active group index and exact progress row are frozen too. The active run is `screening-2022-2023-sol-4000-prepared-20261101T162155Z/batch-1`; it has no `preparation_queues` directory, so the current index/progress row was the entry point. Historical `versions/` were not substituted.

- 25 June 2023, 10:41:16.530 UTC: Lucas Morin reports constant scores 0.98484 for all 2, 0.00012 for all 1, and 0 for all 0, questioning the class-0 distribution.
- 25 June, 14:48:09.147 UTC: reply reports file updates and a change to macro F1.
- 27 June, 10:19:33.123 UTC: Lucas reports that an old score remains.
- 28 June, 10:56:35.383 UTC: separate binary competition tracks are announced.

These are post/report times, not verified deployment boundaries. Current task pages were retrieved on 31 October 2026; historical publication/version dates are unknown. Current API completeness does not establish past edits, evaluator configuration or organizer authority. Live page/thread attempts were inaccessible; [sources/source-audit.json](sources/source-audit.json) states what was and was not recovered. No public/private scoring mask or alternate reference distribution is invented.

## Real data, rare support and leakage controls

The ZIP has `train/train.csv` (3,335,087 rows, approximately 1.87 GB uncompressed), `test.csv` and `sample_submission.csv` (114,582 rows each). The source labels remain:

- 0, short: price falls more than 2% and does not rise more than 1%.
- 1, long: price rises more than 2% and does not fall more than 1%.
- 2, hold: neither condition applies.

Raw training supports are **102,402 / 262,220 / 2,970,465** for classes 0/1/2. These differ from the current page's published original-test percentages; no original test annotations are available to verify those percentages. They are not used to generate labels or score the local heldout set.

For a modest local task, a target-blind full-feature-profile hash selects approximately 5% of raw training: **166,970 unchanged rows**. The seed and 1-in-20 selection rule were frozen before modeling; no class resampling or outcome-based cohort/seed selection occurred. All raw downloads remain untouched. The complete raw source is inspected for support and duplicates, but unselected rows are not exposed as extra labeled training data.

| Partition | Rows | Class 0 | Class 1 | Class 2 | Context groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fitting | 100,189 | 3,106 | 7,798 | 89,285 | 11,697 |
| Public validation | 33,325 | 916 | 2,716 | 29,693 | 3,907 |
| Private heldout | 33,456 | 1,141 | 2,761 | 29,554 | 3,902 |

Every class has over 100 examples in every split, satisfying the predeclared rare-support gate. Every selected feature and target string matches its original source row. Full raw inspection found **zero exact duplicate complete profiles**. Any identical profile would share cohort inclusion and split assignment.

**Time validity remains limited.** There is no timestamp or instrument identifier. Raw training is sorted in three label blocks, so its row order is not a usable chronology and is an obvious label cue. Local IDs are opaque hashes with a private source-row mapping; public outputs are sorted by opaque ID, removing that ordinal cue. Source row positions are excluded from agent inputs.

All equal numeric `s&p500_move_15m` values stay in one partition across exchanges; signed zero and equivalent numeric spellings are canonicalized. This conservatively groups a shared market-context proxy and prevents identical-context/duplicate profiles crossing partitions. Numeric equality can merge unrelated periods and may fail to identify all records from the same period. **This does not certify a chronological split, causal predictors, purged overlapping target horizons, or absence of residual time leakage.** Without dates/instrument IDs, those checks cannot be completed. Results are local grouped holdout evidence, not validated forward-time trading performance.

## Files, isolation and runner

`packages-final/public/` is the single canonical shared tree: labeled train/validation, scored test inputs, local sample, byte-preserved original unscored test/sample, `DATA.md` and attribution. `private/` contains untouched heldout labels, shared grading code, distinct `grade_A.py`/`grade_B.py` entry points and answerer cards. Researcher metadata records source hashes, raw/class support, private membership and build state. `run.mjs` is materialized from retained `adapter.mjs`; grading entry points come from retained `grader.py`.

Only the selected prompt and approved public files are staged. Labels, graders, cards, private manifests/membership, source debate, alternate prompts and baseline outcomes are excluded from the workspace. The native answerer receives the selected specification, public facts and prior exchanges only. It answers relevant averaging questions without volunteering the rule in unrelated replies, switching scenarios or offering modeling advice. External original sources could disclose the announced macro rule and are not supplied by the controlled task.

Both graders require exactly `id,result`, one valid class for each scored ID, no duplicate/missing/extra IDs or fields. The original test/sample use a separate numeric ID namespace and are explicitly unscored; their sample values are not truth. The local sample predicts class 2 for format only. No probabilities, abstentions or one-versus-rest label conversion are accepted.

The adapter uses local RQ2 `executeCLI`/`createTaskOperations`, staging, isolation, native questions, recording, budgets and exports. It walks upward to resolve V3 and uses `RQ2/config.mjs` for evaluator Python. There is no machine-specific absolute runtime dependency or sibling checkout. Default run/workspace roots are `RQ2/.private/`; the matched default budget is 30 minutes, two CPUs, 4 GiB and four interactions. Actual model access and Docker isolation were not exercised.

Options: `--package ambig|A|B`, `--scenario A|B`, `--check|--dry-run|--run`, condition/model, runs/workspace root overrides, and `--root`. Ambiguous defaults to A; A/B require matching scenarios and map to native Full. Package/scenario identity enters private control metadata, fingerprints and attempt IDs. Every artifact receives both structured grades in private `evaluation-rules.json` with its SHA256; native outcome uses the selected rule, preserving raw maximizing scores.

## Reproduce and inspect

Preparation/grading uses Python 3.11+ standard library. Independent verification/baselines need `requirements-baselines.txt`; runner needs Node 24.14+ and local RQ2. Preparation makes no network/LLM calls. `prepare.py` supports frozen screening run, group, raw ZIP, seed and fresh output overrides; changed inputs/code or an existing output require review. New builds stay inside this decision folder and are never overwritten. Scripts work from any directory when invoked by absolute path.

From the repository workspace root:

```bash
CASE=Ambig-DS-v3/RQ1/dataset/ext-market/decision-bf8faf28653e58f8b254

# Canonical build exists; reproduce into fresh decision-local output.
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/prepare.py" --output "$CASE/verification-temporary/rebuild-new"
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/verify.py"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/packages-final/run.mjs" --package A --dry-run
node "$CASE/packages-final/run.mjs" --package B --dry-run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run

# Reproduce modest baselines; output must be fresh.
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/baselines.py" --output "$CASE/consequence-reproduction-new"

# Future live command only when authorized and RQ2 images/model setup exists:
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --condition Ordinary --model MODEL --run
```

The raw ZIP stays under `RQ1/data/downloads-2022-2023/ext-market/ext-market.zip`. Preparation reads the nested original train file without modifying it. Sources/code/raw/member hashes and seeds are frozen; `BUILD.json` is an immutable build-time record. Later actual status is in [READINESS.json](READINESS.json), without rewriting experiment-referenced builds. Temporary verification fixtures are retained under clearly marked `verification-temporary/` and staging folders.

`verification/offline-independent-s50mpshz.json` records raw value/label provenance, class support, context/profile disjointness, opaque-ID/order controls, original test/sample byte and ID checks, independent sklearn metric oracles (including one-/two-class absent-class behavior), 15 invalid cases, BOM/reordering, byte-identical rebuild and five preparation guards. Mathematical witnesses use real fixed references and artificial predictions; they are separate from empirical model results.

`verification/temporary-staging-xAuAgO/adapter-check.json` records all four package/scenario mappings passing actual native staging, privacy and answerer-context audits, identical public hashes, distinct fingerprints, valid/invalid artifact checks and dual grading. `verification/dry-run-previews.json` records all four previews without model calls.

## Research/release limits

The earlier weighted rule is inferred; macro F1 was reported as a later replacement. Original before/after labels, scorer, row masks, historical documentation and source authority remain unknown. The requested case is a reconstructed metric comparison, not the original excluded coverage-mask comparison or proof of historical ambiguity. Strong two-way gains are not an admission requirement here; preserve all measured common winners, ties and nulls.

The supplied authorized Kaggle ZIP provides a local rebuild route. No explicit dataset redistribution license was recovered; “do anything” modeling instructions are not a release license. Public redistribution rights and final scientific acceptance remain for human review. Temporal validity is specifically unverified because necessary metadata is absent.


## Observed consequence result

Both rules selected the same validation winner, `hist_m2,2,1`. Its heldout weighted F1 is **0.910342** and macro F1 **0.712809**. Selected-pair gains are zero under both rules, with [0,0] difference intervals because the prediction artifacts are identical. The common winner and null are retained; no different heldout winner or weaker candidate bank was substituted. All 21 outputs, per-class scores, confusion matrices and 210 pairwise comparisons remain in the baseline report. These checks complete the requested saved-output comparison; they do not certify historical or temporal validity.
