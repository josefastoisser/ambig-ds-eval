# Metafood: stored vertices versus sampled surfaces

This is the researcher-designed P16 case for
`cvpr-metafood-3d-food-reconstruction-challenge`, decision
`decision-4096bca8c7bd8895dde9`. The original natural-ambiguity assessment remains
excluded: the discussion proposes replacing a known vertex policy. This package
must not be presented as a newly verified historical ambiguity.

The saved source contains the actual vertex evaluator and a participant proposal
for 500,000 surface samples. Both rules score the same unchanged candidate and
corrected reference meshes, with the same proper rigid transforms, using negative
symmetric unsquared Chamfer distance averaged equally over the 18 retained
objects. A uses all stored vertex entries, including duplicates. B uses the
frozen deterministic area-uniform 500,000-point sampler. Higher is better.

## Why the previous package was partial

Its sample CSV pointed to missing OBJ files, and full valid artifact grading had
not been exercised. Its runner also failed to export referenced OBJ and transform
files alongside the CSV. The public source provides metric depth and a physical
checkerboard, but does not provide camera-to-scanner pose mappings. The historical
challenge instead released reference meshes for participant alignment.

On 2026-10-22 the user authorized shared host-only rigid registration as a
researcher adaptation. `registration.py` fixes one metric-independent area-based
landmark/initialization/ICP procedure. The identical fitted matrix is reused by A
and B; scaling and reflections remain forbidden. The original reference bytes and
500,000-point reference clouds remain unchanged. This bounded search does not
promise globally optimal alignment or reproduce the full historical procedure.

## Construction and status

`prepare.py` rebuilds one shared public tree, matched ambig/A/B prompts, answerer
cards, private graders and native RQ2 integration. `READINESS.json` and
`verification/adapter-check.json` record completed checks; a build flag alone is
not a completed run. Prior incomplete sources/builds and failed logs are retained.

The public sample meshes are modest deterministic reconstructions from public
RGB/depth/mask inputs. They are not scanner references, historical submissions,
strong baselines, or scoring-switch witnesses. The five hard objects have no
source masks. `reconstruct_public.py` records its image segmentation, physical
scale and weak-perspective/depth assumptions. Public frozen source-derived arrays
allow NumPy/SciPy replay without requiring the macOS JPEG decoder inside Linux.
The immutable per-object provenance is `researcher-only/baseline-provenance.json`.

All conditions receive identical assets. Private reference meshes, sample clouds,
registration caches, discussions, answerer cards and grading code remain outside
the agent workspace. The native artifact recorder preserves every referenced
OBJ/matrix and binds their hashes in the dual-score sidecar.

## Commands

From the repository root, preparation into a fresh path:

```bash
python3 -B Ambig-DS-v3/RQ1/dataset/cvpr-metafood-3d-food-reconstruction-challenge/decision-4096bca8c7bd8895dde9/prepare.py --output /path/to/fresh-build
```

The current build is `packages-ready-20261022-v2/`, selected by
`CURRENT_BUILD.json`. `packages-final/` is the previous incomplete package,
preserved in place. Source-level verification and adapter defaults follow the
current pointer. Offline verification:

```bash
python3 -B Ambig-DS-v3/RQ1/dataset/cvpr-metafood-3d-food-reconstruction-challenge/decision-4096bca8c7bd8895dde9/verify.py
node Ambig-DS-v3/RQ1/dataset/cvpr-metafood-3d-food-reconstruction-challenge/decision-4096bca8c7bd8895dde9/packages-ready-20261022-v2/run.mjs --check
```

Use `--dry-run --package A --scenario A` to inspect the native live-run plan.
Use `--run --package ambig --scenario A`, `--run --package A --scenario A`, or
`--run --package B --scenario B` only when launching the intended model experiment.
The configured agent execution budget is 30 minutes, 2 CPUs and 4 GiB per attempt;
host-private grading has a separate 30-minute timeout per rule. Exact distance
queries use two workers. Source/data/matrix/version-bound per-object checkpoints
and completed-rule reports allow interrupted host scoring to resume. The first
full check hit the former 10-minute grader limit; its failure remains recorded. No live model experiment is
part of package preparation.

Host grading requires Python with NumPy/SciPy and Node 24.14 or later. Preparation
from JPEG requires already-installed Pillow or the implemented native macOS
ImageIO fallback; source-derived-array replay uses NumPy/SciPy. No automatic
third-party installation or model download is performed.

## Evidence and scientific limits

`case-card.json`, `construction.lock.json`, `sources/` and
`verification/coordinate-audit-20261022/` preserve source IDs, hashes and the exact
new adaptation. The complete corrected source cohort is 1–11,13,14,16–20; 12 and
15 were removed by the saved organizer correction. No labels or object cohort
were selected to obtain a crossover.

`consequence_validated` and `human_reviewed` remain false. A sample scored under
both rules establishes executable grading, not two-way model-selection gains.
A credible frozen candidate bank, public-validation selection, held-out gains and
uncertainty are still required for criterion 3. The saved source restrictions on
reuse/release remain recorded for human review; no data has been published.
