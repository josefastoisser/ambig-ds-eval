# Matched-only versus missed-reference-zero Dice

`packages-final/` contains the canonical Ambiguous/A/B build, corresponding Dice
graders, answerer cards and local RQ2 adapter. The case is prepared and
runner-checked. Mathematical consequences are validated and fixed image-output
consequences are measured. Human review and final dataset acceptance are pending.
No data was downloaded and no paid model experiment was launched.

The original matched-only behavior remains an **unverified participant
hypothesis**. A is a proposed researcher specification; `A_authority.established`
is false. B is a proposed Dice implementation of the discussion's missed-instance
penalty family, assigning one zero to each missed reference. Neither is a claim
about the original official evaluator or the later official PQ rule.

## Evidence and authority

The active screening group includes the July 23 unmatched-instance request and
the July 26 conditional matched-only explanation and controlled submission
measurements. Their underlying submissions and independently verifiable scoring
records are unavailable. A same-file score change in August does not establish a
ranking reversal or isolate missed-reference handling.

The search-rendered [July 26 discussion](https://www.kaggle.com/competitions/filament-segmentation-2026/discussion/729809)
displays a Competition Host badge on the later redirecting reply. This improves
account-role evidence beyond a matching organizer name, but establishes only the
currently displayed role. The reply does not confirm the old Dice wrapper.
The [updated task](https://www.kaggle.com/competitions/filament-segmentation-2026/overview/leaderboard-ranking)
records Dice's replacement by PQ on August 7 and leaderboard rescoring on
August 12. Those events are a rule change, with uncertain earlier history and a
reported bug. Direct browser opens returned no inspectable bodies; the linked
notebook was not inspected. Browser records, active Stage 1/2/3 records, raw
sources, quote checks and limitations are frozen in `sources/`. Related groups
share questions and threads and are not independent clarification events. The
compound question's final-rubric component is outside this case.

## Isolated rules

For an observation, let `R` be its number of nonempty reference instances,
`M` the number of matched pairs, and `T` the sum of their foreground Dice values.

| Package | Per-observation score when references exist |
| --- | --- |
| Ambiguous | States instance Dice and all shared conventions; omits whether misses enter the denominator. |
| A | `T/M` when `M>0`; zero otherwise. Missed references are omitted. |
| B | `T/R`. Every unmatched reference contributes a zero entry. |

Both rules use exactly the same one-to-one assignment maximizing the sum of
foreground Dice over strictly positive-overlap pairs. Dice is
`2*intersection/(reference_area+prediction_area)` on the full 2048 × 2048 domain;
background is excluded. Exact rational optimization and lexicographic refinement
use sorted reference UUIDs, then submitted IDs, with unmatched ordered last. The
assignment is computed once and reused for both scores. It is the active group's
frozen maximum-total-Dice convention, rather than the IoU matching used for the
separate background-inclusion case.

Zero-area prediction rows are absent for scoring. Unmatched predictions do not
directly affect reference-containing observations under either rule. Such an
observation with no matches scores zero in both rules. An observation without
references scores one if no nonempty prediction exists and zero otherwise.
The final score is the equal mean across the entire fixed observation list.
All these are explicit shared researcher conventions. The reported historical
high empty-mask scores are not reproduced or treated as proof of their cause.

## Data and output contract

The unchanged downloaded ZIP supplies a deterministic local holdout of its
labeled training data. Physical images are ranked by SHA-256 of `2026:filename`:
the first eight are held out; the first 24 remaining images outside their
observing dates are training inputs. All annotation batches and every filament
of every selected physical image remain intact. This produces 37 training and
10 held-out batch observations, with physical images and dates disjoint.
Each original annotation-batch image ID is an equally weighted observation,
consistent with the source data description; labels are never pooled or switched
between scoring rules.

The public tree contains unchanged original grayscale JPEGs and full-resolution
decoded uint8 NumPy arrays, training annotations, CSV indexes and format helpers.
There is no crop, resize or scoring coverage mask. Test references and original
test annotations remain private. The submission is a variable-row CSV with the
exact header `filament_id,segmentation_rle`, original batch observation IDs plus
nonempty unique suffixes, and canonical compressed column-major COCO RLE counts.
At most 256 rows per observation are accepted; validation and the cap also apply
to empty-mask rows. Omitted observations have no predictions; the header-only
sample is a valid empty template. Unknown/duplicate IDs and malformed masks fail
validation separately from numerical score.

`mask_codec.py` is a standalone port of the published COCO polygon/RLE algorithms
with the retained BSD license. Frozen upstream C supplies an independent check.
`grader.py` generates the shared implementation and distinct `grade_A.py` and
`grade_B.py` entry points. The preparation, adapter and codec were adapted from
the preceding background case and copied into this folder; their derivation
hashes are recorded. This case rebuilds without importing that case or any other
checkout. The only shared runtime modules are the local RQ2 harness.

## Preparation, verification and execution

From the `Ambig-DS-v3` root, choose an existing Python 3.11+ environment containing
NumPy, Pillow and SciPy; `clang` is required for independent C verification.
Preparation runs verification, including the image-only baseline. The actual
build used already-installed libraries; no dependency installation occurred.
The graders require only Python standard library. The runner requires Node
24.14+ and uses evaluator Python from `RQ2/config.mjs`. No environment or
machine-specific absolute path is embedded in the implementation.

```bash
CASE=RQ1/dataset/filament-segmentation-2026/decision-10cd430272ebb855a251
PREP_PYTHON=python3  # Select an existing interpreter with the preparation libraries.

# The canonical build already exists; rebuild into a fresh location.
"$PREP_PYTHON" "$CASE/prepare.py" \
  --screening-run RQ1/results/community-2026-batch-04 \
  --group-id decision-10cd430272ebb855a251 \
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

Preparation refuses existing output and changes to frozen inputs, decision or
seed. Defaults resolve from the preparation script, so an absolute invocation
without path overrides works from another working directory. The original
ZIP stays in its existing downloads location; no network access is used during
preparation.

After configuring the RQ2 execution backend, launch an experiment with
`node "$CASE/packages-final/run.mjs" --package ambig --scenario A --run --model openai_gpt6_sol`.
This command is documented only and was not run. Ambiguous defaults to A;
explicit B selects B's card and fingerprint. Resolved packages require matching
scenarios. The adapter supports native instruction conditions and private root
overrides, with default attempt/workspace roots under `RQ2/.private/`.
Every artifact is scored with both graders in private `evaluation-rules.json`,
with its hash, package and intended scenario recorded separately. Agent inputs
exclude private labels, graders, cards, manifests, alternate prompts, debate and
performance results. Answerer context uses only the selected card and public
facts through the native RQ2 context builder.

## Verification and consequences

All verification passed:

- All 318 selected polygons agree exactly with compiled upstream COCO C and
  their recorded source areas; COCO RLE round trips pass.
- 512 independent pair-score examples, 108 exhaustive assignment-oracle examples
  and 192 mask-level assignment/denominator examples validate formulas, matching,
  ties, reference-empty behavior, ignored empty rows and unequal coverage.
- Both graders reject 20 invalid artifact cases. BOM/CRLF and suffixes containing
  underscores are accepted. Extra checks confirm real-output row-order and
  empty-row invariance, plus identical spurious-prediction treatment.
- The selected private perfect submission scores one and the empty sample scores
  zero under both rules. These are computed expectations for this split.
- All four package/scenario combinations pass public staging, hashes, leakage,
  answerer allowlists, distinct fingerprints, native submission validation and
  dual grading. A nonempty artifact with different A/B scores verifies intended
  scenario selection. Four dry runs from another working directory make no calls.
- Scenario mismatch, changed seed, changed screening and overwrite attempts are
  rejected. A fresh reproduction matches 97 files byte for byte, including
  public data, prompts, graders, metadata and both prediction artifacts.

The encoded mathematical witness has two ten-pixel references. P detects one
perfectly; Q detects six pixels of each. A scores P=1 and Q=0.75, while B scores
P=0.5 and Q=0.75: the signed preference margins are +0.25 and −0.25.

The empirical check uses a fixed image-only high-pass/component baseline and an
exact top-two subset selected by mean negative high-pass residual. Masks and IDs
of retained predictions are identical. Parameters and confidence ranking were
fixed before scoring, with no test-label fitting or result-driven selection.
The prediction heuristic restricts output to a radius-970 disk; scoring still
uses the entire image. Darkness is a heuristic confidence, not a calibrated
probability.

| Fixed candidate | A | B | Matched references | Missed references |
| --- | ---: | ---: | ---: | ---: |
| Full output | 0.5111375678 | 0.5111375678 | 59 | 0 |
| Top-two subset | 0.0569646570 | 0.0063294063 | 1 | 58 |

Across the full holdout, both rules prefer the full output: **no aggregate
empirical reversal or preference tie was observed**. One observation reverses
preference: the pruned-minus-full margins are +0.1358541096 under A and
−0.3704983968 under B. All observations and per-observation contributions are
retained; that single observation is not promoted to an aggregate result or
used to change the holdout. The mathematical witness, local empirical effects,
and unavailable historical leaderboard behavior remain separate claims.

Reports are `READINESS.json`, `reproducibility.json`,
`packages-final/researcher-only/{BUILD,checks,consequences}.json`,
`packages-final/researcher-only/runner-checks/latest.json`, and
`verification/{dry-runs,refusals,invariance}.json` plus
`verification/nonempty-runner-outputs/latest.json`. Fixtures and the
noncanonical reproduction are retained in clearly marked directories.

The downloaded ZIP is unchanged, SHA-256:
`56d8cd2927859fa7df72bd28ad1586f53c5814df6f81db02e755223e430657df`.
Remaining limitations are missing original evaluator/history/submission records,
small local consequence evidence, and pending human review. No historical replay,
live Docker/API experiment or official leaderboard validation is claimed.
