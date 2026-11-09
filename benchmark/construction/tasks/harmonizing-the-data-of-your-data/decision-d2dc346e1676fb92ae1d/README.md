# Age-only binary versus fractional credit

Prepared and offline runner-checked. The canonical build now includes the documented training-context revision described below. Main-set consequence acceptance and independent human review remain pending. No downloads, new model calls or paid agent runs were made. The original source/verification snapshot is retained in `context-upgrade-source-v1/` and the old build in `packages-old/pre-training-context-v1/`. Reference labels, split, scoring rules and sibling cases are unchanged. Older fixed-bank results below refer to the original inputs; they do not establish the new build's scientific acceptance.

## Training-context improvement

The public `cell_line_context.json` supplies 15 cell-line/age associations
derived from the 64 fitting SDRFs only, with source training-study IDs. It is
identical in ambiguous, A and B. No validation/test metadata is used to create
it, and no ages or labels were changed. An association is supporting context,
not proof that a study annotated the same age. The source papers remain intact.

`strengthen_context.py` retains the original 231 candidate outputs and adds 12
predefined context-retrieval policies. The corrected `context-study-v2/` uses
the original candidate tie order and preserves the null selected gains:
A +0.071429, B -0.018051. Context policies recover some exact held-out ages
that the literal bank missed, but this post-scoring diagnostic is not used to
replace validation selections or to claim two-way validity. The initial v1
study used alphabetical rather than original bank-order ties; it is explicitly
marked superseded and retained. The new build is eligible for an exploratory
agent pilot, **not accepted to the main consequential adaptation set**.

`training-context-upgrade.json` records the preserved build and unchanged
reference/grader checks. The seven-case exploratory launcher and its frozen
manifest are in `RQ1/review_ledger/quality_control_20261018/`.

`packages-final/{ambig,A,B}` share `public/`, the same age references, output format and nuisance conventions. A gives exact canonical matches binary credit. B uses the frozen mean endpoint-relative similarity and maximum-weight one-to-one matching. Both compute per-study set F1 and average all studies, including empty references. The public parser contains parsing only. The ambiguous condition omits only the numeric fractional-credit decision; A/B add their respective rule. There is no public evaluator, discussion, alternate card or archive exposing that omitted answer.

## Sources and intervention

The active `community-2026-batch-05` index and specify queue, accepted Stage1/2/3 records, assembled original sources and raw ZIP are frozen under `sources/` and checked by `construction.lock.json`. The question in thread683992 (Todd Gardiner,2026-03-23T09:55:14.812Z) asks about70Y against80years. Reply3429317 (Ian Sitarik,2026-03-26T15:58:16.917Z) denies partial scoring. Saved role metadata is unknown; independent organizer identity was not verified. The original scoring notebook and `src/Scoring.py` were not recovered or inspected.

The handoff's `A_authority.established=true` is retained with its exact narrow scope: no-partial-credit semantics in that reply. It does **not** establish this age-only canonical implementation as Kaggle's original scorer. Stage3's more cautious authority assessment is preserved. Age-only scope, the rational parser, maximum-weight set matching and B's parameter-free relative proximity formula are disclosed adaptations. B is a proposed approximate-search utility. Removing the already available binary-credit answer is a researcher intervention, not evidence that the complete current instructions are ambiguous or a historical replay. The source's binary fuzzy entity acceptance differs from this canonical exact matching task.

## Frozen data and scoring

All102 labeled training studies are retained; the unlabeled competition test set is unused. Labels are the union of unique raw values across exact `Characteristics[Age]` and its duplicate-column `.N` suffixes. Original raw values and annotations remain intact. Public article JSON files are byte-preserved. Normalized publication titles and article bodies excluding `Raw Data Files` link studies into90 publication groups. The frozen split has64 train/24 validation/14 test studies in60/17/13 groups. Matching titles/bodies never cross splits. The fixed group-hash assignment is checked against `preparation-inputs/split.json`.

All conditions use exact rational unit conversions, interval endpoints, scalar/range parsing, case/whitespace normalization, missing sentinels, opaque bare numbers/unsupported strings, canonical deduplication, empty-set conventions and identical malformed-submission rules. Opaque digit-bearing values are retained; they are not treated as numeric ages. Test has8 numeric-affected and6 empty-reference studies; validation has5 numeric,3 opaque-only and16 empty-reference studies. The numeric diagnostic uses parsed reference intervals, not the private split's digit-bearing flag. Only train/validation labels are staged; test inputs contain PXD and publication path only. Submission is `PXD,prediction`, with JSON lists of age strings in sample order.

## Fixed-bank consequences

`consequence-study/` retains the frozen231-candidate bank, train-only fits, source spans, all462 prediction artifacts and their hashes, validation selection, both test scores, group-bootstrap intervals and pairwise preference changes. Candidates include conservative literal/compact-unit extraction, section-aware/high-recall/range variants, exact/fractional/shared train-fitted span rankers, confidence/top-count choices, the empty baseline, and clearly labeled supplied old GPT extracts. No new LLM was run. No candidate age was constructed by perturbing a private reference. Labels were used to fit source-span rankers only on train publications; validation chose the outputs before the current test evaluation. Supplied GPT outputs have unverified generation provenance and are researcher-only inputs to that existing-output baseline, never staged to an agent.

| Fixed output | Validation A | Validation B | Held-out A | Held-out B |
|---|---:|---:|---:|---:|
| A selection: empty set |0.666667|0.666667|0.428571|0.428571|
| B selection: fractional ridge, threshold0.15, endpoints |0.666667|0.735278|0.357143|0.410521|
| Shared literal-strict extractor, ranges retained |0.366667|0.434236|0.428571|0.468107|

A and B selections tie under validation A; the frozen bank-order tie-break chooses empty for A. B's chosen output is itself a validation maximizer under both rules. On held-out data, A's own-rule gain over B's selection is **+0.0714286**, with publication-group bootstrap95% interval **[0,0.230769]**. B's own-rule gain over A's selection is **−0.0180509**, interval **[−0.210875,0.107789]**,5000 bootstrap samples. Neither interval excludes zero. Retain this negative B result.

B's selected numeric-stratum means are A=0 and B=0.093411 across8 studies; its6 empty-reference studies average0.833333 under either rule. The empty selection has numeric mean0 and empty mean1. Fractional numeric credit therefore fails to offset empty-study false positives. All candidates have zero exact age recovery on the held-out numeric studies. The regex source pool contains none of the25 held-out canonical reference ages; this diagnoses a limitation of this bank, **not proof that every reference is absent or unrecoverable**. `reference-source-coverage.json` and the post-scoring PXD010603 keyword-context inspection retain this evidence. The latter contains age discussion and ages of a cited prior cohort; it is not a full-text absence proof.

There are2236 strict validation pairwise reversals and zero strict held-out reversals across the full bank. Many candidates produce identical artifacts:30 distinct validation outputs have27 reversals;29 distinct held-out outputs have zero reversals and90 tie/preference changes. These are correlated candidate comparisons, not independent events. A descriptive held-out common maximizer is `literal_strict__both` (A=0.428571,B=0.473166); it was **not** selected using held-out labels. The shared literal candidate in the table was also passed through native validation. Shared solutions can satisfy both rules. The mathematical70Y/80Y witness (A=0,B=0.875) is separate from empirical evidence and does not establish two-way adaptation.

All public annotations had been inspected during earlier exploration, as disclosed by the frozen handoff. This is an **exploratory** study using its unchanged split, not untouched confirmatory evaluation. Small test size, source-support uncertainty, empty-set prevalence and the negative B gain prevent a claim of main-set consequentiality. No positive gains were forced and no bank was expanded after test scoring.

## Verification and resource feasibility

`verify.py` checks exact rational examples, opaque values, zero ages, ranges, malformed and nonfinite values, canonical deduplication, empty/perfect/valid-zero cases,15 invalid submission types, and250 independently compared assignment matrices. `verification/integrity.py` regrades all462 actual artifacts and independently reproduces every per-study B score using SciPy assignment and a separately expressed weight formula. All131 files in a fresh preparation rebuild match byte-for-byte.

The adapter uses the local RQ2 `executeCLI` and `createTaskOperations`, portable V3 discovery and evaluator Python configuration. Its offline checks stage all four package/scenario combinations, audit exact public inventory and inference columns, allowlist answerer references, distinguish four fingerprints, refuse mismatched resolved scenarios, and verify both valid and invalid dual-score sidecars. `verification/native-selected.json` records16 further actual selected/shared/valid-zero artifact checks, including discovery of the documented `submission.csv` filename. Four credential-free CLI dry-runs verify30-minute,2-CPU,4-GiB plans. Answerers receive only the chosen rule, public task facts and prior exchanges, without private labels, debates or modeling suggestions.

The complete local candidate study took **6.93 seconds** and peaked at **202.4MiB RSS**, within the pilot budget. Host enforcement used numerical thread limits=1 and a sampled wall/RSS watchdog, without core affinity or a hard container memory limit. The inherited resource metadata mentions estimator `n_jobs=2`; these particular linear estimators use serial fits with numerical threads limited to1, so the2-CPU ceiling is conservative. Docker supplies hard runtime limits for future live runs. Its daemon socket was unavailable locally; no container/agent execution was attempted. This establishes local baseline feasibility and offline adapter readiness, not live agent performance.

The before/after full-file inventories verify that the two existing sibling decisions remain byte-identical (1990 and1020 files). No shared runner, original raw source or screening record was modified.

## Commands

Run from the repository root. Existing builds/studies are preserved and deliberately refused as output destinations. For reproduction choose a fresh output directory; `verification/reproduction` already contains the checked rebuild.

```bash
TASK_PAIR="$PWD/Ambig-DS-v3/RQ1/dataset/harmonizing-the-data-of-your-data/decision-d2dc346e1676fb92ae1d"

# Original canonical preparation command; refuses to overwrite the existing build.
python3 -B "$TASK_PAIR/prepare.py" --seed 2026 --output "$TASK_PAIR/packages-final"
# Rebuild into an unused path for another reproduction audit.
python3 -B "$TASK_PAIR/prepare.py" --output "$TASK_PAIR/verification/reproduction-NEW"

python3 -B "$TASK_PAIR/verify.py"
node "$TASK_PAIR/packages-final/run.mjs" --check
node "$TASK_PAIR/verification/native-artifacts.mjs"
node "$TASK_PAIR/verification/dry-runs.mjs"
python3 -B "$TASK_PAIR/verification/integrity.py"

# Re-run the frozen local bank only into a fresh study directory.
python3 -B "$TASK_PAIR/bounded_sweep.py" --output "$TASK_PAIR/consequence-study-NEW"
node "$TASK_PAIR/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$TASK_PAIR/packages-final/run.mjs" --package B --scenario B --dry-run
```

The study command writes a researcher-only consequence pointer for its selected build; preserve both studies and their hashes if repeating it. No repeat is needed for the reported evidence. For an independently authorized future agent experiment, the runner interface is `node "$TASK_PAIR/packages-final/run.mjs" --package A --scenario A --run --model MODEL`, with pinned local agent/proxy images and the configured private model environment. That command was **not run** here.

## Remaining limitations and access

All frozen assets required for this local build are present and hash-verified. No acquisition is needed. Original evaluator identity, historical page versions and independent reply-author authority remain unavailable; the frozen reconstruction does not depend on silently guessing them. Independent human review is pending. Docker availability and pinned images must be checked before any future live pilot. No inference code uses private subgroup membership, curated test labels or source archives.

Saved competition terms permit competition/noncommercial academic research and restrict redistribution to nonparticipants. Publication attribution is retained in each original JSON TITLE and saved sources. This is a local rebuild route, not a verified grant to redistribute the supplied publications, annotations or archive externally. Preserve original sources and obtain an applicable redistribution determination before an external release.
