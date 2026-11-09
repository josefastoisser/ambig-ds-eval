# Two-class micro versus macro Dice

The canonical `packages-final/` build contains matched Ambiguous/A/B packages,
two Dice entry points, answerer cards and the local RQ2 adapter. The contrast is
substantive for the explicitly frozen two-class reconstruction. It is prepared
and runner-checked; mathematical consequences are validated and fixed real-output
consequences are measured. Human review and final dataset acceptance are pending.
No data download, dependency installation or paid model call occurred.

## Scientific choices and historical limits

The active decision is in the **specify** queue. Its class representation and
instance-to-evaluation-unit transformation were unresolved. This construction
freezes the following source-grounded researcher choices before building; it
does not change the screening outputs or claim they establish the historical
configuration. `SCIENTIFIC_CHOICES.json` records the selection, justifications
and remaining limits. The optional preference question was followed by the
stated researcher default; no user answer or official approval is implied.

- Include complementary **foreground and background classes under both rules**.
  Each instance mask defines foreground; its complement on the full image
  defines background. Chirality/category labels do not create scoring classes.
- Use **matched instance pairs as evaluation units**. Keep the preceding
  background case's exact foreground-IoU assignment, positive-overlap eligibility,
  sorted-ID tie breaking, matched-pair-only treatment and pair/observation means.
- Preserve all selected annotation batches as distinct equally weighted
  observations. Keep full-resolution coverage, output validation and empty cases
  identical across the two rules.

The [configuration question](https://www.kaggle.com/competitions/filament-segmentation-2026/discussion/727186)
explicitly raises background inclusion and micro/macro averaging. The submission
description supplies overlap-based instance matching; the related July 26
matched-only explanation remains a participant hypothesis. Using matched pairs
is a proposed wrapper with that stated basis. A whole-image union construction
would define a different scenario and has not been evaluated here.

**Unresolved historical scientific choices** are the original included classes
and their construction, evaluation units, matching and unmatched-instance
treatment, outer averaging, annotation-batch policy, empty handling and actual
library arguments/version. The original evaluator was not recovered. No source
uniquely establishes this proposed pipeline, and its sensitivity to another
instance wrapper remains unmeasured.

Both rules are proposed, with `A_authority.established=false`. The August 6 reply
announces modification rather than specifying the old average argument. Later
PQ documentation and rescoring are a rule change, not resolution A. Direct opens
returned no inspectable Kaggle bodies; relevant search-rendered content and
frozen raw records were reviewed. The linked later notebook was not inspected.
Related decision groups share questions and are not independent clarification
events.

The [pinned Torchmetrics v1.8.2 class source](https://github.com/Lightning-AI/torchmetrics/blob/v1.8.2/src/torchmetrics/segmentation/dice.py)
does contain a micro default and warning about a future macro default in v1.9.
Its [functional source](https://github.com/Lightning-AI/torchmetrics/blob/v1.8.2/src/torchmetrics/functional/segmentation/dice.py)
pools class numerators/denominators for micro and takes a mean of defined class
ratios for macro. This verifies the warning in that tag, not Kaggle's version,
configuration, historical documentation availability or a released v1.9 change.
These are mathematical reference records; the grader does not import Torchmetrics.

## Fixed units and formulas

Let TP, FP, FN and TN be the foreground confusion counts of a matched pair over
the entire 2048 × 2048 domain (`N=4,194,304`). The foreground class has numerator
`2TP` and denominator `2TP+FP+FN`; the complementary background class has
numerator `2TN` and denominator `2TN+FP+FN`.

| Package | Class reduction inside the same matched pair |
| --- | --- |
| Ambiguous | Includes both classes and states all shared conventions; micro versus macro is omitted. |
| A | Micro: divide the sum of class numerators by the sum of class denominators; equals `(TP+TN)/N`. |
| B | Macro: equal mean of class Dice ratios; ordinarily `(2TP/(2TP+FP+FN)+2TN/(2TN+FP+FN))/2`. |

A zero-denominator class has zero pooled terms and its undefined ratio is
omitted from the mean of defined ratios. Positive-overlap pairs always have a
defined foreground ratio. The same nominal two classes are configured under
both rules, including this common absent-class convention. All selected real
baseline pairs have positive denominators for **both** classes.

Matching maximizes the exact rational sum of foreground IoUs over strictly
positive-overlap edges. Lexicographic refinement uses sorted reference UUIDs
then submitted IDs, with unmatched ordered last. Compute the assignment once
and reuse it under A/B. Unmatched references and predictions add no score terms;
empty prediction masks cannot match. Observations with no matched pair score
zero under both rules, including both-empty, one-sided-empty and disjoint cases.
Average pair scores equally within an observation, then average observations
equally across the same fixed test list. Counts are never pooled across pairs
or observations. These wrapper conventions are explicit researcher choices.

With only one included class, the sum-ratio and mean-ratio reductions coincide.
The verification checks that equivalence rather than relabeling the same metric
as two substantive alternatives. Keeping background included under both rules
makes this case different from the separate background-inclusion decision.

## Data and retained implementation

The existing ZIP supplies a deterministic local holdout of labeled training data.
Rank physical filenames by SHA-256 of `2026:filename`, hold out the first eight,
and use the first 24 remaining physical images outside held-out observing dates
for training. Every batch and filament of each selected physical image remains
intact: 37 training and 10 held-out batch observations, with physical images and
dates disjoint. The source data page permits treating independent batches as
separate images. Reference construction and weighting are identical across rules.

Original 2048-square grayscale JPEG bytes are unchanged. Public NumPy arrays
contain their full-resolution decoded uint8 pixels; references are original COCO
polygons rasterized at the same resolution. There is no crop, resize or scoring
coverage mask. Test labels/raw test annotations remain private. Prediction is
a variable-row `filament_id,segmentation_rle` CSV, using original batch IDs plus
unique nonempty suffixes and canonical compressed column-major COCO RLE counts.
At most 256 rows per observation are accepted. Omitted observations mean no
predictions; the header-only sample is valid. Invalid artifacts fail separately
from numerical performance.

`mask_codec.py` is the retained standalone COCO algorithm port with BSD license;
frozen upstream C provides an independent reference. `grader.py` generates the
shared code plus `grade_A.py` and `grade_B.py`. Preparation/adapter/codec code
was copied and adapted into this case, with derivation hashes retained; rebuilding
does not import an older case or sibling checkout. `adapter.mjs` generates
`run.mjs` using only the existing local RQ2 modules. Source records and scientific
choices are frozen in the construction lock and generated case card.

## Commands and dependencies

From the `Ambig-DS-v3` root, choose an existing Python 3.11+ environment containing
NumPy, Pillow and SciPy. Independent C verification requires `clang` and is
invoked by preparation. The actual build used already-installed libraries.
Graders need Python standard library only; the runner needs Node 24.14+ and
selects evaluator Python through `RQ2/config.mjs`. No environment or machine path
is embedded in the implementation.

```bash
CASE=RQ1/dataset/filament-segmentation-2026/decision-ea7f0b6368070c3af655
PREP_PYTHON=python3  # Select an existing interpreter with the preparation libraries.

# Canonical packages-final already exists; use a fresh destination.
"$PREP_PYTHON" "$CASE/prepare.py" \
  --screening-run RQ1/results/community-2026-batch-04 \
  --group-id decision-ea7f0b6368070c3af655 \
  --raw-data downloads/filament-segmentation-2026 \
  --output "$CASE/temporary-builds/new-build" --seed 2026

"$PREP_PYTHON" "$CASE/verify.py" --root "$CASE/packages-final"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/verify_runner_outputs.mjs"
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run
node "$CASE/packages-final/run.mjs" --package A --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package B --scenario B --dry-run
```

Preparation runs verification and refuses overwrite, changed seed/decision and
changed frozen inputs. Defaults resolve from the script; the reproduction was
executed outside the repository by absolute path without data/evidence overrides.
Both preparation and dry runs work independently of the working directory.

After configuring the RQ2 execution backend, an experiment can be launched with
`node "$CASE/packages-final/run.mjs" --package ambig --scenario A --run --model openai_gpt6_sol`.
This is documented only and was not executed. Ambiguous defaults to A; explicit B
selects B's card and fingerprint. Resolved packages require matching scenarios.
Native instruction conditions and private root overrides are supported, with
default attempt/workspace roots under `RQ2/.private/`. Every submitted artifact
receives both structured scores in private `evaluation-rules.json`, with artifact
hash, package and intended scenario separate. Agent workspaces contain only the
allowlisted shared public assets and selected prompt. Answerer context includes
the selected card and public facts, excluding labels, grader, debate and results.

## Checks and consequences

All checks passed: 318 polygons/areas against compiled upstream COCO C; 512
independent two-class pair examples; 256 one-class equivalence examples; 108
exhaustive matching-oracle examples; fixed empty/unmatched/outer-mean behavior;
20 invalid artifact cases per grader; valid BOM/CRLF input. Extra checks cover
real-output row-order invariance, suffixes containing underscores, and ignored
empty/spurious predictions. Perfect private references score one and the sample
scores zero on this selected split. These are computed expectations, not universal
assumptions about another metric.

All four package/scenario combinations pass staging/hash/leakage, answerer,
fingerprint, validation and dual-grading checks. A nonempty baseline with different
A/B scores checks intended scenario selection. Four independent-working-directory
dry runs make no model calls. Mismatch, seed, screening and overwrite guards pass.
A fresh reproduction matches 97 files byte for byte, including all public assets,
prompts, graders, metadata and both baseline prediction artifacts.

The full-domain encoded witness has 10,000 reference foreground pixels. P predicts
1,000 of them; Q predicts 30,000 foreground pixels containing the entire reference.
Both have one unique positive-overlap match and use the entire real image domain.
A prefers P by `0.0026226044`; B prefers Q by `0.1584302508`. This verifies a
substantive averaging contrast without the screened toy's restricted coverage.
It is a mathematical witness, not competition-output evidence.

The two fixed image-only candidates use Gaussian high-pass residuals, dark
thresholds 10/20, connected components and a shared prediction heuristic, without
test-label fitting or tuning. Their output restriction to a radius-970 disk is
a modeling heuristic only; scoring retains every pixel. Assignments, classes,
reference batches and evaluation units stay identical under A/B.

| Fixed candidate | A: micro | B: macro |
| --- | ---: | ---: |
| `highpass_dark_10` | 0.9997892911 | 0.7573567676 |
| `highpass_dark_20` | 0.6997550970 | 0.4723855506 |

Both rules prefer the first candidate. Signed first-minus-second margins are
`+0.3000341940` and `+0.2849712171`: **no empirical ranking reversal or preference
tie was observed**. Different absolute scores alone do not establish changed
preferences. Class counts, denominators, assignments and per-observation scores
are retained. Broader consequences and historical leaderboard effects remain
unestablished.

See `READINESS.json`, `SCIENTIFIC_CHOICES.json`, `reproducibility.json`,
`packages-final/researcher-only/{BUILD,checks,consequences}.json`,
`packages-final/researcher-only/runner-checks/latest.json`, and
`verification/{dry-runs,refusals,invariance}.json` plus
`verification/nonempty-runner-outputs/latest.json`. Temporary reproduction and
fixtures are clearly separated from the canonical build.

The downloaded ZIP remains unchanged, SHA-256:
`56d8cd2927859fa7df72bd28ad1586f53c5814df6f81db02e755223e430657df`.
