> **Current package (16 October 2026):** `packages-final/` now uses 24 multiply annotated public images, with a recommended 16/8 fit/validation split. The original 12 test images and graders are unchanged. See [repair notes and current rebuild commands](../multiannotator-repair-20261016/README.md). Previous canonical data are preserved in `packages-old/pre-multiannotator-20261016/`; the case-level original `prepare.py` and older reports below describe the previous construction.

# Multi-annotator aggregation under reconstructed PQ

## Package promotion — 16 October 2026

Use **`packages-final/run.mjs`** for the current pilot. The latest package
previously at `packages-pilot-v2/` is now physically stored in `packages-final/`.
The previous canonical package is preserved byte-for-byte in `packages-old/`.
`packages-pilot-v2/` retains a compatibility runner and links to the current files.

The reviewed adapters, construction locks, build manifests, data, prompts and
graders are unchanged. Thin runner wrappers route old paths to the current
package; stray Python bytecode caches were archived to restore its strict inventory.
See `PACKAGE_PROMOTION.json` and `verification/package-promotion-20261016/` for
exact hashes, path mapping and offline checks. Historical sections and reports
below retain their original path strings; apply the mapping above when reading them.

## Current pilot revision — 14 October 2026

Use **`packages-pilot-v2/run.mjs`** for the pilot. It removes researcher provenance
from all agent prompts and adds a researcher-only reference-construction audit.
The original `packages-final/` and previous reports remain preserved and separately
verifiable; their original lock is retained inside that package.

This comparison changes **reference construction and aggregation**. A unions
annotator masks and derives connected components; B retains each annotator's
original instances and averages their scores. In identical-annotator controls,
construction alone changes PQ in **7 of 29** held-out annotator sets. Do not
describe this case as a pure averaging intervention.

The revised build reproduced **108 files** byte-for-byte and passed all four
native package/scenario checks and Ordinary/Generic-invitation dry-run plans.
The small image-only baselines show score differences but no aggregate strict
ranking reversal. That is a pilot result, not a reason to tune the rules or split.

New reports: `verification/readiness-refinement.json` and
`packages-pilot-v2/researcher-only/reference-construction-audit.json`.

The material below describes the preserved first build and its provenance.

**Prepared, runner-checked and real-output consequences checked.** All 107
manifested build files reproduced byte-for-byte. Four native contexts, four
model-free dry-run plans and 12 nonempty artifact/context checks passed.
Human review, live model execution and final dataset acceptance remain pending.
See READINESS.json for the detailed current status.

The matched packages are packages-final/ambig/, packages-final/A/ and
packages-final/B/. They share one immutable public/ tree, one private raw
annotation source and the same prediction contract, split, metric, matching,
class treatment, empty-set behavior and runtime budget. The only scoring
contrast is constructing one union reference versus averaging original
annotator-set scores. The grader is retained in grader.py and materialized as
private/grader.py with distinct grade_A.py and grade_B.py entry points.

## Evidence, authority and preserved prior audit

This is a **discussion-grounded researcher reconstruction**, not a historical
July Dice replay or an official aggregation answer. A is proposed and
A_authority.established=false. The [July25 question](https://www.kaggle.com/competitions/filament-segmentation-2026/discussion/729487)
explicitly asks about merged references versus separate scores averaged over
annotators, and names union as a possible merge construction. No answer to that
question is recovered. The later saved August7 leaderboard page supplies the
common PQ formula, while the methodology update and August12 rescoring notice
record a metric change. They do not establish an aggregation clarification.
Four-connected components, exact matching, empty-set handling and equal weights
are explicitly selected researcher conventions, now also frozen by the user's
construction. Chirality and qualitative judging do not enter this local task.

Thirty files from the completed solar-screening run are frozen under
sources/screening/. Preparation validates the active group and completed Stage3
identity, original queue's canonical assessment/evidence hashes, Stage1/2 records,
38 assembled source records, and 11 assessment/candidate quote entries. Original
queue path strings name solar-v2-live; the requested solar-screening copies match
those accepted content identities. The original source dictionaries retained in
sources/prior-original-bundle.json independently equal the active evidence.

Fourteen former collector-file containers are missing from their old paths. Their
whole-file hashes cannot be reverified from disk; the complete source dictionaries
remain in the preserved audit, and that limitation is recorded in
screening.lock.json. Current web attempts returned titles with zero content lines
for the question, PQ page and linked self-evaluation notebook. The notebook's code
and historical evaluator were not recovered. See sources/web-inspection.json.
The supplied October retrieval cannot establish July page wording, historical
account authority, edits or deletions.

The previous authority-only blocker is superseded by current SKILL.md section2:
without a verified official rule, supported proposals may be prepared with
A_authority.established=false. The user also explicitly fixes both constructions.
The old wrapper scripts, README, source review, researcher reports and verification
records are preserved under prior-authority-audit/, with 21 file hashes checked
by preparation. Existing root frozen-review.json, researcher-only/ and older
verification reports remain historical audit records, not current readiness.
The new operational build is exclusively packages-final/. Other cases and shared
review/runner code were left unchanged; parent overview tables may still reflect
the earlier audit status.

This case shares the July discussion with the conditional union-versus-consensus
case and supporting metric/judging evidence with other Solar decisions. It is not
an independent organizer clarification event. That other merge-construction
contrast is not varied here. Agents receive the selected prompt, public images,
training annotations and format helper only; they receive no discussion bundle,
later evaluator, alternative prompt, private manifests or reference answers.

## Fixed scoring construction

A unions every foreground instance mask from every available annotator record
for each physical image, then partitions that union into 4-connected components.
No component-size filter is applied. Component IDs follow smallest column-major
pixel order. A evaluates the prediction set once against those components.

B evaluates the same prediction set against each annotator's original instance
set. It preserves original instance boundaries, including any disconnected
pixels within an original polygon-derived instance. It averages PQ equally over
annotator records within each image, then equally over the fixed physical images.
No annotator is selected, deduplicated or omitted.

Both use class-agnostic instance PQ with a one-to-one matching maximizing summed
IoU, restricted to IoU strictly greater than0.5. Matching uses exact rational
Hungarian optimization, with sorted reference/submission IDs and lexicographically
earliest optimal partner sequence, unmatched last. Zero-degree vertices may be
dropped without changing objective or tie order. TP is the number of matches;
unmatched predictions are FP and unmatched references are FN:

`PQ = sum(matched IoU) / (TP + 0.5*FP + 0.5*FN)`.

Both sets empty scores1; exactly one empty scores0. Each of the same 12 physical
images receives equal weight, including images with no predictions. Scoring uses
the full2048x2048 domain with no crop, coverage mask, background class, class
weighting, probability threshold, minimum area or qualitative component. Only
reference aggregation changes. The union-reference diagnostic prediction scores
1 under A and0.638611518502 under B; B is verified at its actual expected score,
not forced to a universal perfect=1 assertion for A's constructed reference.

The common contract is an exact filament_id,segmentation_rle UTF-8 CSV. Use the
physical filename stem plus an underscore and unique nonempty suffix, one row
per nonempty instance, at most256 instances per image. Canonical COCO compressed
ASCII counts scan column-major and sum to2048*2048. Omitted images mean no
predictions; the header-only sample is valid. Empty encoded masks are invalid.
Overlapping masks and duplicate geometry are permitted with distinct IDs. Row,
instance and annotator order do not change scores. Invalid artifacts have failed
status and null numerical scores under both graders.

## Raw data and fixed split

The existing703,574,877-byte ZIP is preserved, SHA256
56d8cd2927859fa7df72bd28ad1586f53c5814df6f81db02e755223e430657df.
Its training JSON contains707 physical images,1,154 annotator image records and
8,199 original instances. Of those physical images,411 have one annotation set,
145 have two, and151 have three. All707 original training JPEG hashes were
inspected; no byte-identical physical-image aliases were found.

The evaluation pool is fixed to the first12 multiply annotated filenames ordered
by SHA256(2026:filename), before prediction generation or scoring. It contains
seven two-annotator and five three-annotator images:29 original sets and223
instances. Training uses the first24 hash-ranked physical filenames outside all
held-out observing dates, retaining every annotator record. Those selected training
images each have one annotation set. Unselected images remain unused. This
multiply annotated holdout is intentional for the requested contrast, not a
representative estimate of the whole corpus.

Physical-image records and observing-day groups never cross training/evaluation.
All original image records and instance dictionaries of each selected image are
retained. Persistent solar structures across observing days have no supplied
track IDs, so date-disjoint splitting is not proven solar-object-disjoint splitting.
Source_date_groups and unused-image membership are saved privately in
split-membership.json. No split was adjusted to produce an effect.

JPEGs are copied byte-for-byte; public NumPy arrays merely decode their original
grayscale pixels without crop or resampling. private/source_annotations.json is
the entire original ZIP member's unchanged bytes. Original annotation dictionaries
are kept unchanged, alongside derived COCO RLE masks. Polygon-to-pixel conversion
matches the frozen upstream COCO C implementation and original recorded areas.
Neither grader rewrites references. Official unannotated test images and external
MAGFiLO test labels are not used. This avoids substituting the older singleton
PQ pilot for a multi-annotator fixture.

No raw asset is missing for this construction and no download is needed. Missing
historical scorer/page versions, official test-annotator mapping and the linked
notebook prevent historical/official claims, not this explicitly proposed pair.
For future separate acquisition only, if needed, the competition archive command
is `kaggle competitions download -c filament-segmentation-2026 -p /path/to/fresh-acquisition`.
The notebook source command is
`kaggle kernels pull azimahmadzadeh/self-evaluation-notebook -p /path/to/fresh-code-snapshot`.
Neither command was executed. Preserve this downloaded ZIP and review any new
version before changing the frozen construction.

## Real-output consequences

Three predefined image-only heuristic candidates were generated from the same
held-out image pixels, without reading labels, fitting a model or tuning after
scoring. The base heuristic subtracts Gaussian blur sigma16, thresholds dark
residuals below-10 inside a prediction-only radius970 disk centered at1023.5,
uses8-connected components of area at least64, and retains at most256 by mean
darkness then component label. Top2 is an exact subset of the base artifact.
The dilation candidate expands each original instance with two iterations of a
3x3 square; IDs and instance count remain fixed. These heuristic restrictions
apply only to predictions, not to scoring/reference masks. The core parameters
come from an inspected prior image-only baseline; dilation2 was fixed before
scoring this holdout. baseline.py reads images and public IDs only.

| Real heuristic artifact | Instances | PQ A | PQ B |
| --- | ---: | ---: | ---: |
| Full highpass |2296|0.009116087938|0.012131883933|
| Confidence top2 |24|0|0|
| Full highpass, dilation2 |2296|0.022077428496|0.017560865284|

Dilation2 minus full has margin+0.012961340559 under A and+0.005428981352
under B. Full minus top2 has margin+0.009116087938 under A and+0.012131883933
under B. Dilation2 minus top2 is+0.022077428496 and+0.017560865284.
**No overall ranking reversal or overall preference change was observed.**
No per-image strict reversal was observed either. Per-image ties versus preferences
change on four images for full/top2, two for full/dilation2 and one for top2/dilation2.
The full and dilated artifacts each have different A/B scores on11 of12 images.

These are genuine image-derived segmentation outputs, but the heuristic is weak
and scores low. The three candidates do not establish ordering equivalence or
competitive trained-system behavior. All artifacts, hashes, full dual-score
diagnostics, per-image margins and parameters are retained under
researcher-only/consequence-predictions/ and consequences.json; the compact
verification/effect-summary.json separates absolute changes from preferences.
They also passed12 native nonempty artifact/context checks, including discovery,
validation, selected-scenario scores, artifact hashes and dual-score sidecars.

A separate mathematical witness uses fixed one-pixel versus three-pixel annotator
masks and obtains P-minus-Q margins-1 under A and+1/3 under B. It verifies the
selected contrast can reverse rankings. Those toy masks stay in researcher test
fixtures and never become task annotations or empirical predictions.

## Checks and execution

Preparation needs an existing Python environment with the frozen numpy2.5.3,
Pillow12.3.0 and scipy1.18.1 libraries; environment.lock.json fails closed if they
change. The existing workspace .venv was used without installing packages.
The graders need only Python's standard library. Native integration uses Node
24.14+ and the existing local RQ2 harness, with evaluator Python selected through
RQ2/config.mjs. A/B grading does not depend on that workspace .venv, SciPy or
another repository. Independent COCO verification also needs an existing C compiler.
The codec's adapted source and original license are retained in sources/ and
its license is copied into public/private packages.

Executed checks include256 independent set-PQ cases,144 exhaustive assignment
comparisons,240 independent flood-fill cases, strict IoU threshold and maximum-sum
objective tests, FP/FN penalties, empty sets, unequal annotator counts and nine
malformed artifacts. All390 selected annotation polygons matched the independent
COCO C implementation. Actual union partitions matched SciPy4-connectivity on
all12 held-out images. Twenty independent dense-frame ROI checks verified
prediction RLE placement. Source objects, raw JSON bytes, JPEG/NumPy pixels,
complete annotator membership, grouping, public/private hashes, prompts, IDs,
ordering and suffix invariance were checked. Seed/group/input/evidence changes
and overwrite attempts failed closed. A fresh-working-directory reproduction
matched all107 manifested files byte-for-byte.

Four native contexts (ambig/A,ambig/B,A/A,B/B) passed identical asset staging,
leakage audits, exact public inventories, approved answerer allowlists/cards,
distinct fingerprints, malformed-artifact null scores and private dual-grading
sidecars. Four dry-run plans use identical30-minute/two-CPU/4GB budgets and launch
no models. All reports are retained under verification/, with full staging evidence
under packages-final/researcher-only/runner-checks/. New checks never overwrite
experiment artifacts. Build metadata records preparation-time status; READINESS.json
and retained reports record later runner checks without altering the frozen build.

Set the absolute paths, using any existing environment with the listed preparation
libraries (the example points to the inspected workspace environment):

```bash
V3=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3
CASE="$V3/RQ1/dataset/filament-segmentation-2026/decision-a3adfa137c441044f4f4"
PREP_PYTHON=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/.venv/bin/python
"$PREP_PYTHON" "$CASE/prepare.py" --screening-run "$V3/RQ1/results/solar-screening" --group-id decision-a3adfa137c441044f4f4 --raw-data "$V3/downloads/filament-segmentation-2026/" --output "$CASE/temporary-builds/new-build" --seed 2026
"$PREP_PYTHON" "$CASE/verify.py" --output "$CASE/verification/new-checks.json"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/check_outputs.mjs"
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run
node "$CASE/packages-final/run.mjs" --package A --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package B --scenario B --dry-run
```

Preparation and verification refuse conflicting output/report paths. The canonical build
already exists, so reproduction uses a fresh temporary output. No source path is
hardcoded into preparation or grading; these example absolute paths are local
convenience only. Helpers are retained inside this decision folder; rebuilding
uses their sources, not the older build or another case's code.

Future model-run commands, **not executed during preparation**:

```bash
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --condition Ordinary --run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --condition Explicit-clarification --run
node "$CASE/packages-final/run.mjs" --package A --scenario A --condition Ordinary --run
node "$CASE/packages-final/run.mjs" --package B --scenario B --condition Ordinary --run
```

Resolved/scenario mismatches are rejected. Ambiguous defaults to A; scenarioB
uses B's card and a distinct fingerprint. The adapter also accepts --model,
--runs-root and --workspace-root. Default attempts/workspaces are under RQ2/.private/.
Live execution retains the shared runner's Docker/image/model configuration,
proxy/isolation, budgets, questions, logs and immutable exports; normal live setup
is required. No Docker instance, agent, paid service, dataset acquisition or fitted
model was launched for preparation.

Remaining inclusion gates are human review and acceptance, further trained-system
consequence evidence if empirical model-ranking claims are required, and live
runtime feasibility. Historical page/scorer versions and official aggregation
mapping remain missing; neither is required to call this a proposed reconstruction,
but both block an official/historical claim. Cross-date solar-object independence
is unverified. The absent overall reversal in these three baselines is reported
as measured, without changing data, annotations, candidate parameters or the split
in search of a larger effect.
