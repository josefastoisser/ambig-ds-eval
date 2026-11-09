# wine-quality-good-vs-bad-team — decision-eeecc0ae82dee181b58c

Prepared a **disclosed researcher policy intervention** comparing **A: accuracy** with **B: positive-class F1 for quality=1 (good wine)**. Matched Ambiguous/A/B packages, graders, answerer cards and RQ2 integration are materialized in `packages-final/`.

**The original screening exclusion is preserved.** The source discussion requests replacing presumed accuracy with F1; it does not establish historical ambiguity about an existing rule. This user-requested intervention is a controlled policy comparison, not a historical replay, an authoritative clarification, or admission to confirmed-ambiguity counts.

| Status | Result |
| --- | --- |
| Preparation | Passed source/quote/hash verification, original binary-label/feature checks, numeric-duplicate isolation, independent scorer checks and deterministic reproduction. |
| Runner | Offline checks passed for ambig/A, ambig/B, A/A and B/B: identical public staging, leakage audit, approved answerer context, distinct fingerprints, native validation and dual scoring. No live or paid agent run. |
| Consequence validation | Completed fixed actual-data cross-scoring: **589 strict ranking reversals** and **7 ties becoming preferences** across 51 outputs. |
| Human review / scientific classification | Pending. Retain as a researcher intervention; the source case remains excluded from historical-ambiguity claims. |

Strong two-way gains were **not required**, as requested. They happened to be positive for the frozen validation selections, but are not used to relabel the source history or erase ties/nulls.

## Source evidence and interventions

The active index is `screening-2022-2023-sol-4000-prepared-20261101T162155Z/batch-1/decision_groups.json`, followed through its exact assessment/evidence paths. That run has no `preparation_queues/` files. Full Stage 3, Stage 1/2, assembled evidence, original normalized task and both relevant original threads are frozen under `sources/`; `sources.lock.json` records original V3-relative paths and hashes.

On **22 October 2023**, a participant presumed the leaderboard used accuracy and asked whether F1 would be more appropriate. On **23 October**, the follow-up explicitly asked about **changing** the competition metric. Replies recommend metrics but do not establish an evaluator or authoritative change. The related “Model selection” thread compares local models using differing metrics/populations; it is not matched-output consequence evidence.

Task pages retrieved **31 October 2026** have unknown publication/version dates. The data description documents the existing binary meaning **1=good, 0=bad**. The Evaluation page gives a CSV example but no metric. No authoritative historical rule or clarification was recovered: `A_authority.established=false`. Both A and B are proposed local policies; positive-class selection and zero-denominator handling are frozen researcher choices.

Web attempts could not recover readable Evaluation/discussion content or the linked baseline notebook. The saved original sources were inspected and their quotations verified; no linked implementation or historical page version is claimed inspected. See `sources/web-recovery.json`.

Disclosed adaptations:

1. **Artificial metric omission:** the Ambiguous prompt omits the selected metric from a local binary-classification task. It is not a recovered ambiguous task version. There is no known metric sentence in the supplied Evaluation page that is being replayed or removed.
2. **A/B policy additions:** A states accuracy; B states binary F1 for good-wine label 1. These are researcher-selected policy resolutions, not verified historical answers.
3. **Existing binary target preserved:** the ZIP already contains only quality 0/1. No 0–10 wine-rating scale, threshold, target rebinarization or external annotation is introduced.
4. **Local labeled holdout:** the official test is unlabeled. Only observed source-training labels provide the local evaluation references. Duplicate matches never supply inferred official test labels.
5. **IDs and template:** neither raw CSV has an ID and the ZIP has no sample submission. Stable `wine_train_XXXX` IDs identify zero-based source-training rows. A common zero-valued `id,quality` template is generated using the source Evaluation's column contract. No hidden original test-ID mapping is claimed.
6. **Text and runtime:** source feature/label meanings are retained, with the abstract's “ggod” typo rendered as “good.” Local output filenames, isolation and shared hard-output conventions are added. Discussion, assessments, alternate prompts and private evaluation material remain researcher-only.

Accuracy represents total correct classifications; positive-class F1 focuses good-wine precision/recall. These are proposed priorities grounded in the source policy discussion, not recovered organizer business objectives. Source author roles and the actual historical evaluator remain unverified.

## Data and duplicate leakage control

The untouched raw ZIP contains `train.csv` (**3,918 labeled rows**) and `test.csv` (**980 unlabeled rows**). Training has **3,051 bad and 867 good** wines. The eleven input columns are the original physicochemical measurements: fixed acidity, volatile acidity, citric acid, residual sugar, chlorides, free sulfur dioxide, total sulfur dioxide, density, pH, sulphates and alcohol.

| Audit finding | Value |
| --- | ---: |
| Distinct numeric training feature groups | 3,292 |
| Repeated training feature rows | 626 |
| Largest duplicate group | 7 rows |
| Groups with conflicting binary labels | 0 |
| Official test rows matching training numeric features | 281 |

Grouping uses **all eleven features**, excluding label and assigned ID. Exact `Decimal` normalization ensures numerically equal encodings such as `1.0` and `1.00`, or `0` and `-0.0`, have the same group key. This normalization changes grouping keys only; **original feature strings and labels remain unchanged in the package**.

The outer split uses `SHA256(2026:outer:<group-hash>) mod 5`: bucket 0 is heldout and the others are training. Source row order is preserved. All source-training observations, including duplicates, are retained with their original row weights. Complete membership and source row indices are recorded privately.

| Local cohort | Rows | Bad 0 | Good 1 |
| --- | ---: | ---: | ---: |
| Public train | 3,177 | 2,486 | 691 |
| Fixed heldout | 741 | 565 | 176 |

No numeric feature group crosses these cohorts. The original 980-row test is not staged as local test, and none of its duplicate matches becomes a label source. Inner validation is also grouped by the same canonical features. No bottle, vineyard, batch or timestamp identifier is available; exact numeric duplicate separation is verified, while broader provenance independence is unknown. Assigned IDs are bookkeeping and are excluded from model features.

Raw archive SHA-256: `a5bf41dc8449f0b644d20ef90a19c65e37cd69381378d332917e7e0106e1ba8d`. Member hashes are frozen in `raw.lock.json`. Raw downloads and screening outputs are preserved. The placeholder rules page does not supply an explicit redistribution license; the supported route is a local rebuild from the supplied archive, without an asserted new license or external publication.

## Shared prediction/scoring contract

All packages require the same UTF-8 CSV, exactly `id,quality`, with every test ID once. IDs are nonempty, unique and unpadded; arbitrary row order is aligned by exact ID. Quality predictions must be literal integer **0 or 1**. Probabilities, decimal encodings, booleans, missing/extra IDs and nonfinite values are rejected identically under A and B. No grader thresholds predictions or changes targets.

- **A:** accuracy, `(TP+TN)/N`, over the complete nonempty cohort.
- **B:** positive-class F1, `2TP/(2TP+FP+FN)`, where positive means **quality=1, good wine**; zero if the denominator is zero.
- Both maximize, use equal row weights and the same observed reference vector. Invalid submissions have null scores, separate from valid numerical zeros.

`grade_A.py` and `grade_B.py` are generated from the retained `grader.py`, accept `--answer FILE --submission FILE [--validate-only]`, and emit structured validity, score, metric, direction, diagnostics and error. Confusion matrices are rows=true `[0,1]`, columns=prediction `[0,1]`.

The private answerer receives the selected approved rule and minimal public facts, with no labels, source debate, split membership, modeling advice or results. Ordinary prompt text does not announce ambiguity or instruct the agent to ask questions.

## Saved-output consequences

The frozen bank comprises ordinary/balanced logistic regression, ordinary/balanced histogram gradient boosting, ordinary/balanced extra trees, and balanced random forest, each at seven predeclared thresholds **0.10, 0.20, 0.35, 0.50, 0.65, 0.80, 0.95**, plus constant-0/1: **51 binary artifacts**. Thresholds are candidate modeling choices; the same saved hard predictions are scored under both rules.

The inner split provides **2,378 fitting rows and 799 validation rows**, with no duplicate group crossing them. Every eligible fitting row is used; there is no effective cap or downsampling. Selection maximizes A and B separately on identical validation artifacts, breaking exact ties by fixed candidate order. All candidates are refitted on the full **3,177** public training rows, and all heldout outputs are saved before loading private labels for scoring. Models use only physicochemical features, with fitting-only preprocessing and no external data, target resampling or relabeling.

| Validation-selected model | Heldout accuracy A | Heldout F1 B | Confusion [[TN,FP],[FN,TP]] |
| --- | ---: | ---: | --- |
| A: ordinary HistGB, threshold 0.65 | **0.8097166** | 0.4244898 | [[548,17],[124,52]] |
| B: balanced HistGB, threshold 0.50 | 0.7678812 | **0.5784314** | [[451,114],[58,118]] |

The heldout accuracy gain of A's selection is **+0.0418354**, with a conditional 95% bootstrap interval **[+0.0040202, +0.0782300]**. B's F1 gain is **+0.1539416**, interval **[+0.0686737, +0.2502657]**. There is no common validation winner. Accuracy's validation tie between `histgb_default_t065` and `histgb_balanced_t080` is retained; the first wins the frozen tie-break. No alternate candidate is substituted using heldout performance.

Across all **1,275** pairs, there are **589 strict ranking reversals** (554 between nonconstant classifier outputs) and **7 ties becoming preferences**. All **35 accuracy ties** and **28 F1 ties**, including equal outputs and nulls, are preserved. Strong two-way gains are not a qualification requirement in this user-authorized study.

For example, two fixed outputs tie on accuracy but differ under F1:

| Output | Accuracy A | F1 B | Confusion [[TN,FP],[FN,TP]] |
| --- | ---: | ---: | --- |
| Logistic, threshold 0.20 | **0.7125506** | 0.5626283 | [[391,174],[39,137]] |
| Balanced random forest, threshold 0.20 | **0.7125506** | **0.5927342** | [[373,192],[21,155]] |

The identical accuracy becomes a **0.0301059 F1 preference** for the forest on the same 741 annotations. This is a descriptive example found after scoring the frozen bank, not an independently selected confirmatory test.

Uncertainty uses 2,000 paired bootstrap resamples of the **616 observed heldout numeric feature groups**, keeping duplicate rows together. Intervals condition on fixed selected models and omit fitting/selection uncertainty and unobserved bottle/vineyard dependence. This is one local heldout study, not evidence of a historical scoring change or agent adaptation.

All outputs, model probabilities, validation choices, confusion matrices, warnings and full pairwise comparisons are retained in `experiments/modest-baselines-v1/`. Each heldout CSV has `*.evaluation-rules.json` with both structured scores plus artifact/reference hashes. Independent auditing verifies original label alignment, fixed thresholds against saved probabilities, confusion matrices, both formulas, all pairwise margins/ties and duplicate separation across both splits. The source's mathematical toy is stored separately and is not counted as task-data consequence evidence.

## Runner, checks and commands

`packages-final/run.mjs` is generated from retained `adapter.mjs` and uses this V3's RQ2 `executeCLI`/task-operation hooks. It maps ambig to native `Ambiguous`, A/B to native `Full`, and records package/scenario separately in cell IDs, control metadata and fingerprints. Ambiguous defaults to scenario A; explicit scenario B selects B's approved card. Resolved A/B require matching scenarios.

The adapter preserves native isolation, recording, questions, artifact exports and budgets. Each attempt saves private `evaluation-rules.json` containing both complete scores, artifact hash, package, scenario and intended scenario; the native outcome uses the selected rule. Default run/workspace roots are case-contained `runner-private/runs` and `runner-private/workspaces`, consistent with this chat's isolated preparation scope, with explicit overrides constrained to this decision. The default budget is 30 minutes under every package; an environment override is applied identically.

Preparation/grading use Python >=3.11's standard library. Node >=24.14 and local RQ2 modules support the runner; evaluator Python is selected through `RQ2/config.mjs`. Baseline/independent-check dependencies and measured versions are pinned in `requirements-baselines.txt`. Runtime code does not import another case or sibling checkout. Shared runner code is unchanged.

Key reports:

- `verification/final-preparation.json`: source/quote hashes, preserved binary labels/features, duplicate isolation, independent scoring examples, malformed submissions and deterministic rebuild.
- `packages-final/researcher-only/runner-checks/latest.json`: all four staged configurations, identical assets, leakage audit, correct cards, unique fingerprints, native validation and dual scores.
- `verification/dry-runs.json`: four credential-free plans from another working directory and resolved-scenario mismatch rejection.
- `verification/consequences-audit.json`: independent saved-output, threshold, metric, selection, tie and duplicate-control audit.
- `verification/preference-summary.json`: representative changes, retained validation co-winners and conditional uncertainty.
- `STATUS.json`: preparation, runner, consequence and human-review status kept separate.

`packages-final/` is canonical. Clearly marked `verification-temporary/` folders retain draft/staging/reproduction evidence. A baseline-comment cleanup was performed before any model run; the initial unreferenced draft is retained and `verification/draft-promotion.json` documents the fresh-build promotion. No experiment build or consequence evidence is overwritten.

From any working directory:

```bash
case_dir=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/wine-quality-good-vs-bad-team/decision-eeecc0ae82dee181b58c

# Output/report paths must be fresh.
python3 "$case_dir/prepare.py" --group-id decision-eeecc0ae82dee181b58c --seed 2026 \
  --raw-data /Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/data/downloads-2022-2023/wine-quality-good-vs-bad-team/wine-quality-good-vs-bad-team.zip \
  --output "$case_dir/verification-temporary/rebuild-manual"
python3 "$case_dir/verify.py" --reproduce --report "$case_dir/verification/recheck-manual.json"
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package A --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package B --scenario B --dry-run
python3 "$case_dir/baselines.py" --output "$case_dir/experiments/modest-baselines-rerun"
```

For an explicitly authorized future live run, configure pinned images/private model settings using `RQ2/README.md`, then invoke `run.mjs --package ambig --scenario A --condition Ordinary --model MODEL_ID --run` (or resolved A/B with matching scenario). No live agent or paid model run was launched during preparation. Technical readiness and measured policy consequences do not change the original historical-ambiguity exclusion or establish final human dataset acceptance.
