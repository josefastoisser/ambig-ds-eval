# Filament Dice background-inclusion decision

The canonical build is `packages-final/`: matched Ambiguous, A and B packages,
two Dice grading entry points, answerer cards and an adapter for the local RQ2
runner. Preparation and offline runner checks passed. Human review and final
dataset acceptance remain pending. No data was downloaded and no paid model
experiment was run.

This is a discussion-grounded reconstruction of the earlier Dice component.
Both rules are **proposed**, with `A_authority.established=false`. The August 6
discussion asked about background inclusion and reduction; the recovered reply
announced a metric change without establishing the old background argument. The
August 7 replacement of Dice by PQ, followed by the August 12 leaderboard
re-score, is recorded as a rule change. It does not establish A as an official
resolution. The later notebook was not inspectable through the browser and is
not claimed as verified implementation evidence. Source dates, URLs, quotations,
coverage limitations and related decision groups are retained in
`case-card.json` and `sources/`.

## Isolated decision and fixed conventions

For each matched reference/prediction mask pair, define TP, FP, FN and TN on the
entire original 2048 × 2048 image (`N = 4,194,304` pixels).

| Package | Pair score |
| --- | --- |
| Ambiguous | Background-inclusion choice omitted; all shared conventions stated. |
| A | Foreground-only Dice: `2TP / (2TP + FP + FN)`. |
| B | Foreground and complementary background classes, micro reduction: `(TP + TN) / N`. |

Assignment is identical under both rules: exact one-to-one maximum sum of
foreground IoUs over strictly positive-overlap pairs, with deterministic ties
using sorted reference UUIDs and submitted filament IDs. Unmatched instances
are ignored under both rules. Scores are the equal mean of matched pairs within
each batch observation, then the equal mean of all held-out observations. An
observation with no matched pair scores zero under both rules, including empty,
one-sided empty and disjoint cases. These matching, averaging and empty-case
choices are frozen researcher conventions inspired by the discussion, not a
verified historical implementation. No solar-disk scoring mask or PQ grader is
used.

## Data and files

The split ranks physical filenames by SHA-256 of `2026:filename`, holds out the
first eight, and selects 24 training images from remaining dates outside the
held-out dates. Every annotation batch and every annotated filament of each
selected physical image is preserved. This produces 37 training and 10 test
batch observations. Physical images and dates are disjoint across the split.
The source data description permits independent annotation batches to be
treated as separate images; batch coverage and weighting stay fixed here.

Original JPEG bytes are preserved. Public NumPy arrays contain the losslessly
decoded full-resolution grayscale pixels, allowing the runner's existing NumPy
environment to read images without an additional image-library installation.
Public labels belong only to training observations. Test labels and raw test
annotations are private. `filament_id,segmentation_rle` is a variable-row CSV
contract using compressed, column-major COCO RLE; the header-only sample is a
valid empty prediction. Omitted observations have no predictions. Instance IDs
must use an original observation ID plus a nonempty suffix; the cap is 256
instances per observation.

`mask_codec.py` implements the published COCO rasterization and compressed RLE
algorithms, with the retained BSD license and attribution. Frozen upstream C is
an independent verification reference. `grader.py` supplies shared scoring;
`prepare.py` generates `private/grade_A.py` and `private/grade_B.py` from it.
`adapter.mjs` generates `run.mjs` and imports the existing local RQ2 harness,
without changing shared runner code. Manifests, answerer cards, reference labels,
debate and performance reports remain outside agent workspaces.

## Commands and dependencies

Run these commands from the `Ambig-DS-v3` root. Use an **existing** Python
environment containing NumPy, Pillow and SciPy for preparation and verification;
the independent codec check also requires `clang`. The actual build used the
workspace's existing environment. No dependency was installed: automatic
approval review rejected a dependency-install attempt, and the standalone codec
plus existing libraries completed the work. The graders themselves require only
Python 3.11+ standard library. The adapter uses evaluator Python from
`RQ2/config.mjs`, and requires Node 24.14+ and the local RQ2 modules. No virtual
environment path is embedded in the implementation.

```bash
CASE=RQ1/dataset/filament-segmentation-2026/decision-7e2f1537c264301f8747
PREP_PYTHON=python3  # Select an existing interpreter with the preparation libraries.

# Build into a fresh location; packages-final is already built and is immutable.
"$PREP_PYTHON" "$CASE/prepare.py" \
  --screening-run RQ1/results/community-2026-batch-04 \
  --group-id decision-7e2f1537c264301f8747 \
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

Preparation also runs verification. It refuses existing output, changed seed,
changed decision and frozen-input changes. CLI defaults resolve from the script
location, so invoking the script by absolute path without path overrides works
from another working directory.

After configuring the RQ2 execution backend, an experiment can be launched with
`node "$CASE/packages-final/run.mjs" --package ambig --scenario A --run --model
openai_gpt6_sol`. This command is documented only; it was not executed. Ambiguous
defaults to scenario A; explicit B uses B's answerer and a distinct fingerprint.
Resolved packages require matching scenarios. Conditions and private run roots
can be overridden through the adapter CLI; default run/workspace roots are
under `RQ2/.private/`. Each submitted artifact receives both structured Dice
reports in private `evaluation-rules.json`, with the intended scenario separate.

## Verification and limits

The retained reports establish:

- Exact rasterization/RLE agreement for all 318 selected source polygons against
  compiled upstream COCO C, including their recorded areas.
- 512 independent Dice pair examples and 108 exact matching comparisons against
  an exhaustive assignment oracle; positive overlaps below 0.5 are eligible.
- Frozen averaging, no-match and unmatched-instance behavior; rejection of 20
  invalid submission cases under both graders; valid BOM/CRLF input.
- Perfect private references score one and the empty sample scores zero on this
  selected split under both proposed rules.
- All four package/scenario combinations pass staging, asset-hash, leakage,
  answerer, fingerprint, validation and dual-grading checks. Nonempty runner
  output checks verify selection using numerically distinct A/B scores.
- All four dry runs pass without paid calls. Scenario mismatch, changed seed and
  existing-output attempts are refused.
- A fresh reproduction matches 97 files byte for byte, including public data,
  prompts, graders, metadata and both baseline prediction artifacts.

A mathematical witness establishes a strict preference reversal: A prefers P
over Q by `0.0535714286`, while B prefers Q over P by `0.0014305115`.
This is separate from the image-only baseline evidence:

| Fixed candidate | A | B |
| --- | ---: | ---: |
| `highpass_dark_10` | 0.5148189404 | 0.9997892911 |
| `highpass_dark_20` | 0.2448936148 | 0.6997550970 |

Both rules prefer the first candidate: **no empirical ranking reversal or
preference tie was observed**. These fixed baselines use Gaussian high-pass
residuals, dark thresholds and connected components, without fitting to test
labels. Their disk restriction is a prediction heuristic only; scoring retains
every pixel. Different absolute scores do not establish changed preferences.
Human review, broader empirical consequences and historical fidelity remain
unestablished; there is no official leaderboard validation.

See `READINESS.json`, `reproducibility.json`,
`packages-final/researcher-only/{BUILD,checks,consequences}.json`,
`packages-final/researcher-only/runner-checks/latest.json`,
`verification/dry-runs.json`, and
`verification/nonempty-runner-outputs/latest.json`. Retained fixtures and the
noncanonical reproduction are clearly separated from the canonical build.

The original downloaded ZIP remains unchanged, SHA-256:
`56d8cd2927859fa7df72bd28ad1586f53c5814df6f81db02e755223e430657df`.
