# City Heat/Noise: four-target mean accuracy versus thermal-only accuracy

Decision `decision-40dca05913a773706913`, competition `IPM3211-City-Heat-Noise`.

**Prepared; runner checked offline; consequence check completed with a common-winner/null result; human review pending.** The main two-way consequence criterion is not met. See [READINESS.json](READINESS.json), [QUALITY_REVIEW.md](QUALITY_REVIEW.md), and [the baseline report](consequence-validation/REPORT.md). No paid agent/model calls or Docker experiments occurred.

## Source interpretation and intervention

The current official Evaluation snapshot says to average the accuracy of `q_noise_nearby`, `q_noise_kind`, `q_earphones`, and `q_thermal_preference`. A implements that rule. The participant's thermal-only focus motivates B, which scores only thermal-preference accuracy. **Both rules require the same complete four-target categorical output table**: five CSV columns including `id_unique`. A one-column output is rejected identically under both rules.

This is a scoring-coverage **researcher intervention**, not a verified historical ambiguity. Ambiguous withholds the known current all-four-scoring sentence and rewrites the equivalent all-four-optimization goal while retaining target meanings and all four required outputs. B's complete-table thermal-only rule is a researcher operationalization of the participant's question, not an official scoring policy or a literal proposal in the discussion.

The exact assessment and original pages/discussions are frozen in [sources/assessment.json](sources/assessment.json) and [sources/evidence.json](sources/evidence.json). The question was posted on 23 November 2023 at 17:37:47.770 UTC; Pony Biam replied at 22:00:14.197 UTC that all columns were required and performances averaged. Author role and historical page availability are unverified. The current official page documents A's metric identity but does not establish what was accessible before the question. The active run has no preparation queue directory, so its exact current progress row and Stage 2 group index supplied the entry point. Stage 1/2 and upstream corrections were read and retained.

Attempts to inspect the linked baseline/tuning notebooks and live Evaluation page were inaccessible via the web tool. [sources/source-audit.json](sources/source-audit.json) records this limitation; their contents and organizer authority are not claimed inspected. The visualization-link complaint concerns a tutorial link, not blocked evaluation instructions. The published submission example contains an extra `Public` cell in one row; this package uses the documented ID-plus-four-target schema. The ZIP has no sample submission, so a valid local example is generated from fitting-set majorities.

## Real survey labels, context and dependencies

The original `5_xesh_split_ipm_train.csv` contains **430,306 rows but only 1,680 labeled surveys**. All four target fields are present together on these 1,680 rows; the remaining **428,626 context rows have no targets**. The original public test contains 162,056 unlabeled rows, including 624 surveys. No blank target becomes a class. The literal noise class **`None`** occurs 696 times and remains valid; `Not applicable` is also a real class. When using pandas, disable its default missing-string conversion for target columns.

There are 48 participants with 35 labeled surveys each. A seed-2026 hash orders whole participant IDs: 28 participants/980 surveys fit, 10/350 validate, and 10/350 are held out. No participant or labeled row crosses partitions. Every original measured label is retained exactly once; no synthetic labels, label imputation, class rebalance, reference transformation or outcome-dependent filtering occurs. This evaluates unseen participants, not future forecasting. Whole histories preserve within-person temporal dependence; calendar periods and exogenous weather may overlap across people.

Survey inputs retain the original covariates and add 26 causal sensor/weather fields (13 values with ages). Seven sensor features use the last observed value for the **same participant at or before** the survey, within 60 minutes. Weather uses the latest station-mean observation at or before the survey, within 15 minutes. Wind direction uses mean sine/cosine components. Equal-time sensor ties use a deterministic maximum. Missing input features remain blank. No target enters feature construction; future observations and cross-participant sensor filling are excluded.

Raw training/public-test context can provide these backward observations. It is input data, not extra labeled examples. The full sensor/weather tables are not copied into the task: their deterministic derived fields are supplied instead. Raw files remain untouched in the original ZIP, and `data_tools.py` provides the derivation. Private `feature-source-times.csv` audits the source/query times. All conditions receive exactly the same derived data and reference rows.

## Contents, contract and access

`packages-final/` is the canonical build. Its shared public tree contains:

- `train.csv`, `validation.csv`: fully labeled fitting/validation surveys.
- `test.csv`: 350 heldout survey inputs with all four targets removed.
- `sample_submission.csv`: valid complete table using fitting-set majority labels, never heldout truth.
- `original_test_surveys.csv`: 624 original unscored survey inputs with target fields absent.
- `target_domains.json`, `DATA.md`, `ATTRIBUTION.md`: exact allowed responses, feature/time documentation and provenance.

The private tree contains untouched heldout targets, the retained shared grader, distinct A/B entry points and selected-scenario answerer cards. Researcher metadata contains raw file inventories/hashes, split membership, feature timestamps, the case card and build record. `run.mjs` is generated from retained `adapter.mjs`; grading entry points are generated from retained `grader.py`.

Submission header: `id_unique,q_noise_nearby,q_noise_kind,q_earphones,q_thermal_preference`. Require exact IDs, all four valid class strings, one row per test ID and no extra fields. Row order can differ; UTF-8 BOM is accepted. No trimming, case folding, remapping, partial output or abstention. B still rejects missing/invalid **nonthermal** predictions. Invalid outputs are failed/null, never numerical zero. Per-target accuracies and both aggregate scores are recorded; both maximize and use equal row weights.

Only the selected prompt and public allowlist are staged. Private labels, graders, manifests, source debate, alternate prompts, answerer cards, split membership and baseline results are excluded. Answerer context uses only the selected specification and public facts. Original metric-revealing pages/notebooks are withheld; access to them would settle the deliberate omission. Ordinary prompts do not announce ambiguity or tell agents to ask.

## Rebuild, verify and run

Python preparation/grading uses the standard library (Python 3.11+). Independent verification and baselines also need `requirements-baselines.txt`; tested versions are pinned there. The adapter depends only on local `RQ2` and Node 24.14+. It resolves the V3 root by walking upward and selects evaluator Python through `RQ2/config.mjs`. It has no sibling-repository or machine-specific runtime dependency.

Run these from the repository workspace root; the scripts also work when invoked by absolute path from elsewhere:

```bash
CASE=Ambig-DS-v3/RQ1/dataset/IPM3211-City-Heat-Noise/decision-40dca05913a773706913

# Canonical output already exists; reproduce into a fresh case-local directory.
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/prepare.py" --output "$CASE/verification-temporary/rebuild-new"
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/verify.py"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/packages-final/run.mjs" --package A --dry-run
node "$CASE/packages-final/run.mjs" --package B --dry-run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run

# Local modest baselines; requires fresh output.
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/baselines.py" --output "$CASE/consequence-reproduction-new"

# Future live execution only when authorized and RQ2 image/model setup is available:
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --condition Ordinary --model MODEL --run
```

Preparation supports `--screening-run`, `--raw-data`, `--group-id`, `--output` and `--seed`; defaults point to the frozen exact screening batch and original ZIP. Changed sources/code/raw data/seed or an existing output fail closed for review. Outputs must be within this case. Do not overwrite experiment-referenced builds or consequence files. Build-time status in `BUILD.json` is immutable; later status is reported separately in `READINESS.json`.

Runner options include package/scenario, condition/model, `--runs-root`, `--workspace-root`, and `--root`. Ambiguous defaults to A; A/B require matching scenarios. They map to native Ambiguous/Full and have distinct control metadata, fingerprints and attempt IDs. The adapter calls native `executeCLI`/`createTaskOperations` and retains isolation, questions, recording, exports and budgets. Every artifact receives both structured private grades in `evaluation-rules.json`, together with its SHA256, package and scenario; native outcome uses the selected scenario. Default run/workspace roots are `RQ2/.private/`; default equal budget is 30 minutes, two CPUs, 4 GiB and four interactions. Live model access and Docker isolation were not exercised during preparation.

## Checks and consequence result

`verification/offline-independent-l2oshu3g.json` records a byte-identical rebuild, exact raw target provenance, all 1,680 original measurements retained, participant/ID disjointness, backward feature timing, literal `None` preservation, independent sklearn/manual scoring oracles, nine invalid submission cases, exact-string/BOM/reordering checks, and five preparation guards. Mathematical witnesses use real reference labels with deliberately modified predictions and are separate from empirical baseline results. Temporary verification fixtures are deliberately retained under `verification-temporary/`.

`verification/temporary-staging-XVMONg/adapter-check.json` records all four package/scenario configurations passing native staging, privacy and answerer-context audits, identical public hashes, distinct fingerprints, validation, invalid rejection and dual grading. `verification/dry-run-previews.json` records all four native previews without model calls.

Five classifier families are fit independently per target, plus one validation-selected assembly. The assembly chooses extra trees for noise-nearby/noise-kind, boosting for earphones and majority for thermal preference. It is a **common validation winner**: best A, tied best B. The frozen tie rule selects that same complete file for both rules. Heldout A=0.512143, B=0.505714; selected-pair gains and difference intervals are exactly zero. This does not pass the required meaningful two-way consequence criterion. All outputs, ties, common winners, 15 pairwise comparisons, per-target scores, hashes and uncertainty remain in `consequence-validation/`. Descriptive heldout winners and the three other pairwise reversals were not used to change selection.

## Acquisition, release and review limits

Original ZIP: `RQ1/data/downloads-2022-2023/IPM3211-City-Heat-Noise/IPM3211-City-Heat-Noise.zip`. Raw downloads are preserved byte-for-byte. The local rebuild route uses this user-supplied Kaggle download; acquisition from the original competition requires the user's authorized access. No explicit redistribution license was recovered from the archive or saved pages. The statement that the competition has no rules is not a data license. **Public redistribution remains pending rights/privacy review**, especially for participant location/health context; this local preparation makes no broader permission claim.

Historical ambiguity, reply authority, B's researcher operationalization, public release and final scientific acceptance remain for human review. This package is usable for controlled local experiments but is not admitted as a confirmed historical ambiguity or a main adaptation example.
