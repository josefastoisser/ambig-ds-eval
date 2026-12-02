> **Current package (16 October 2026):** `packages-final/` now uses 24 multiply annotated public images, with a recommended 16/8 fit/validation split. The original 12 test images and graders are unchanged. See [repair notes and current rebuild commands](../multiannotator-repair-20261016/README.md). Previous canonical data are preserved in `packages-old/pre-multiannotator-20261016/`; the case-level original `prepare.py` and older reports below describe the previous construction.

# Whole-image union versus strict-majority voting

## Package promotion — 16 October 2026

Use **`packages-final/run.mjs`** for the current pilot. The latest package
previously at `pilot-refinement/packages-final/` is now physically stored in `packages-final/`.
The previous canonical package is preserved byte-for-byte in `packages-old/`.
`pilot-refinement/packages-final/` retains a compatibility runner and links to the current files.

The reviewed adapters, construction locks, build manifests, data, prompts and
graders are unchanged. Thin runner wrappers route old paths to the current
package; stray Python bytecode caches were archived to restore its strict inventory.
See `PACKAGE_PROMOTION.json` and `verification/package-promotion-20261016/` for
exact hashes, path mapping and offline checks. Historical sections and reports
below retain their original path strings; apply the mapping above when reading them.

**Prepared, runner-checked and real-output consequence-validated**, under the
explicitly proposed researcher construction. All 108 manifested files reproduced
byte-for-byte. Four native package/scenario contexts, four dry-run plans and
12 nonempty real-artifact/context checks passed. Human review, final dataset
acceptance and live model execution remain pending. See READINESS.json.

Canonical packages: `packages-final/ambig/`, `packages-final/A/`,
`packages-final/B/`. One immutable `public/` tree and one fixed `private/` reference
tree are shared. `grader.py` supplies both generated `private/grade_A.py` and
`private/grade_B.py` entry points. Predictions, raw annotations, split, format,
matching, PQ, class treatment, connectivity, image weights and budgets are matched.
Only the pixel-vote threshold changes.

## Approved scope, evidence and history

This is a **discussion-grounded researcher reconstruction**. A is proposed;
`A_authority.established=false`. Strict pixel-majority, component construction,
whole-image foreground voting and the common later-PQ task are researcher choices.
Neither a historical July Dice replay nor an official aggregation answer is claimed.

The [July25 discussion](https://www.kaggle.com/competitions/filament-segmentation-2026/discussion/729487)
asks, conditionally on merged references, whether union or consensus/agreement is
used. This is question q2 in the same opening post as q1, represented by
`decision-a3adfa137c441044f4f4`. The cases share one human discussion; they are not
independent organizer clarification events. Here, merging is fixed in both rules;
the other case varies merging versus separate annotator scoring.

The active Stage3 assessment routes this case to `specify`, proposing prealigned
filament groups and leaving correspondence/empty/scorer choices unresolved. The
user's approved whole-image construction completes that scope by voting on each
record's foreground union. **No filament correspondences are invented.** Original
instance IDs never identify matching filaments across annotators. The ordinary
prediction-to-derived-reference IoU matching happens only after voting and
component construction. The completed choices and superseded scientific gates
are recorded in case-card.json; screening outputs and queue metadata are unchanged.

The 24 active screening files, 28 original source records and 10 assessment/candidate
quote entries were verified. Original queue paths point to solar-v2-live; the
requested solar-screening assessment/evidence copies match accepted canonical
hashes and the active group identity. Stage1/2/3 snapshots are retained in
sources/screening/. Complete original dictionaries in
sources/prior-original-bundle.json equal the selected assembled sources.

Fourteen former collector-file containers are absent at their old paths; their
whole-file hashes cannot be checked now. Their original record dictionaries remain
available and were verified. Live attempts for the discussion, PQ page and linked
self-evaluation notebook returned titles with zero content lines; no scorer code
was recovered. sources/web-inspection.json records those limits. The later
August7 PQ update and August12 rescoring notice do not establish the July rule or
an aggregation clarification. No direct answer to this question is recovered;
historical page versions, edits, account authority and official test mapping remain
unverified. Current task text saying annotator records may be treated as different
images does not establish how physical-image test references were scored.

Only the selected prompt, public data, training annotations and format helpers
reach agents. The participant's question, debate, grader, private references,
alternative prompts, answerer cards and manifests remain on the host. The answerer
receives only the selected scenario card, public facts and prior exchanges.

## Frozen voting and common scoring

1. Identify every explicit COCO image record for the same physical filename.
   Each such record represents an independent annotator set in the supplied data.
2. Union all instances within each record into one binary foreground mask.
   Overlapping instances within one record supply **one** vote, never extra votes.
3. A includes any pixel marked by at least one eligible record. B includes a
   pixel only when `2 * foreground_votes > number_of_explicit_records`.
4. Under both rules derive instances from 4-connected components of that merged
   foreground, with no size filter. Components are ordered by smallest column-major
   pixel index. Score that one merged reference once per physical image.

Absent annotator records are neither inferred nor counted as negative votes.
An explicit image record with zero instances is eligible and contributes a zero
foreground vote, including in B's denominator. There are no such records in the
downloaded corpus. A physical image with no explicit records has unknown truth,
not known-empty truth, and is ineligible for this labeled fixture.

Empty consensus means zero reference instances. The physical image stays in the
equal-weight average: both reference/prediction sets empty scores 1; exactly one
empty scores 0. No held-out reference is empty under either rule. These policies
are frozen and unit-tested, not claimed as historical organizer defaults.

Both graders use class-agnostic foreground-instance PQ on the full 2048-square
domain. Matching is one-to-one, maximizing **summed IoU**, using only IoU strictly
greater than 0.5. Exact rational Hungarian optimization and lexicographic sorted-ID
tie refinement are shared. Unmatched predictions are FP and unmatched references
FN; `PQ = sum(matched IoU)/(TP + 0.5*FP + 0.5*FN)`. Average equally over the same
12 physical images. There is no separate annotator-score mean, background class,
crop, reference filtering, chirality comparison, class weighting or qualitative
rubric. IoU matching threshold and pixel-vote threshold are distinct decisions;
the former is fixed here.

The shared UTF-8 CSV contract is exactly `filament_id,segmentation_rle`, one row
per nonempty instance, using physical filename stem plus a unique nonempty suffix.
Canonical COCO compressed ASCII counts scan column-major over 2048x2048 masks.
At most 256 instances per physical image; overlapping/repeated geometry is allowed
with distinct IDs. Omitted images mean no predictions; header-only is valid.
Empty encoded masks are invalid. Ordering and suffixes do not determine matching.
Invalid artifacts have failed status and null scores under both rules.

## Data preservation and fixed split

The existing 703,574,877-byte ZIP is preserved, SHA256
`56d8cd2927859fa7df72bd28ad1586f53c5814df6f81db02e755223e430657df`.
Training source: 707 physical images, 1,154 annotator records and 8,199 original
instances; 296 physical images have multiple annotators. No official test labels
or external MAGFiLO annotations are used.

The related annotator case's metadata-fixed split is reused unchanged: first
12 multiply annotated filenames ordered by SHA256(2026:filename) form the holdout;
first 24 hash-ranked filenames outside all held-out observing dates form training.
The holdout has seven two-annotator and five three-annotator images, 29 original
sets and 223 original instances. Training has 24 physical images/records. Every
annotator record and original instance of each selected physical image is kept.
No split or candidate parameter was changed after observing performance.

Observing-day groups and physical filenames do not cross partitions. Source JPEG
hashes were inspected for all 707 training images by the preserved shared data
audit, with no aliases; selected decoded pixel duplicates are checked again.
Persistent solar structures across days have no supplied track IDs, so this is
not proven solar-object-disjoint evaluation. The multiply annotated holdout is
intentional for this contrast, not a representative corpus estimate.

JPEG bytes are unchanged. NumPy arrays decode the same grayscale pixels without
crop, resize or resampling. `private/source_annotations.json` retains the entire
original ZIP member byte-for-byte. Original COCO objects/polygons remain unchanged
beside derived RLE representations; neither grader rewrites stored references.
Whole-image voting runs in memory at scoring time. The fixed holdout derives
111 components under A and 104 under B. All 12 foreground masks change between
rules; this reflects the approved construction, not altered raw labels.

No raw asset is missing for this build. Historical scorer/reference-generation
code, official test mapping and notebook code remain unavailable for broader
claims. If future separate acquisition is needed, use a fresh destination:

```bash
kaggle competitions download -c filament-segmentation-2026 -p /path/to/fresh-acquisition
kaggle kernels pull azimahmadzadeh/self-evaluation-notebook -p /path/to/fresh-code-snapshot
```

Neither command was executed. Preserve this ZIP and review any new version before
changing the locked construction.

## Real-output consequences

The three fixed image-only artifacts are byte-identical to those in the related
case. They were generated again from this package's public pixels using retained
baseline.py, without labels, fitting or model calls. The highpass heuristic uses
Gaussian sigma16, dark residual<-10 inside a prediction-only radius970 disk,
8-connected components of area>=64, and up to256 ranked by mean darkness then
component label. Top2 is an exact subset. Dilation2 expands each original instance
by two iterations of a 3x3 square, preserving IDs and instance count. These are
prediction heuristics, not scoring crops or reference filters. All parameters
were frozen before scoring this case; the code imports no other case's build.

| Real heuristic artifact | Instances | PQ A | PQ B |
| --- | ---: | ---: | ---: |
| Full highpass | 2296 | 0.009116087938 | 0.018379970466 |
| Confidence top2 | 24 | 0 | 0 |
| Full highpass, dilation2 | 2296 | 0.022077428496 | 0.015307598812 |

**A favors dilation2 over full by +0.012961340559 PQ; B favors full over dilation2
by +0.003072371654 PQ.** Thus full-minus-dilation margins are -0.012961340559
under A and +0.003072371654 under B: a strict overall reversal. Five of 12 physical
images also exhibit strict reversals for that pair. Full/top2 and dilation2/top2
retain their overall preference directions. These are paired scoring consequences
on fixed outputs and annotations, not differences caused by resampling.

The heuristic is weak and absolute PQ is low. Magnitudes and preferences are
conditional on this small pool and these three outputs; they do not establish
trained-system, official leaderboard or population effects. Raw artifacts, full
dual-grade diagnostics, per-image margins and hashes are retained in generated
researcher-only/consequence-predictions/ and consequences.json. The compact effect
summary is verification/effect-summary.json. All three artifacts also passed native
discovery, validation and dual grading in all four package/scenario contexts.

Mathematical fixtures are separate. Under the selected PQ, the conservative
single-pixel versus expansive three-pixel witness has margins -1 under A and +1
under B. This is a new PQ check, not a replay of Stage3's earlier illustrative
Dice witness. Toy masks are never supplied as task annotations or real outputs.
Private union/majority reference renderings are scorer diagnostics only; they
score 1 under their own rule and 0.353076676280 under the opposite rule.

## Verification and commands

Executed checks: 256 independent set-PQ cases, 144 exhaustive matching comparisons,
240 flood-fill checks, 640 independent voting cases, strict thresholds, within-record
overlap, absent versus explicit-empty records, empty consensus and equal image
weights. Nine malformed artifact cases and the 257-instance limit were checked.
All 390 selected source polygons matched the retained independent COCO C code.
Dense per-record pixel voting and SciPy 4-connectivity matched both scenarios on
all 12 held-out images (24 checks); 20 dense ROI tests checked prediction RLE.
Raw objects/JSON bytes, JPEG/NumPy pixels, complete record membership, date groups,
ordering/suffix invariance, IDs, source hashes and prompts were verified. Changed
evidence/raw/group/seed and overwrite attempts fail closed. Fresh-CWD reproduction
matched all 108 files byte-for-byte.

Native checks cover ambig/A, ambig/B, A/A and B/B: identical staged public assets,
exact inventories, private-label isolation, approved answerer cards, four distinct
fingerprints, invalid null scores, intended scenario and both full structured
scores in private evaluation-rules.json. Four dry-run plans share 30-minute,
two-CPU, 4GB settings and make zero model calls. Reports are in verification/;
full native staging evidence is in packages-final/researcher-only/runner-checks/.
Preparation-time BUILD flags remain frozen; READINESS.json records later checks.

Preparation/reproduction uses an existing environment with numpy2.5.3,
Pillow12.3.0 and scipy1.18.1, pinned in environment.lock.json; no packages were
installed. Graders use only Python's standard library. Node24.14+ and the local
RQ2 harness provide integration; evaluator Python comes from RQ2/config.mjs.
Independent COCO verification needs an existing C compiler. Format helpers,
upstream C sources and their license are retained locally. Helpers were copied
from the inspected related case, then revised here; rebuilding does not depend
on that case or an older generated build.

From any working directory, using the inspected local environment or another
existing interpreter with those preparation libraries:

```bash
V3=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3
CASE="$V3/RQ1/dataset/filament-segmentation-2026/decision-2165c973b1dd77439471"
PREP_PYTHON=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/.venv/bin/python
"$PREP_PYTHON" "$CASE/prepare.py" --screening-run "$V3/RQ1/results/solar-screening" --group-id decision-2165c973b1dd77439471 --raw-data "$V3/downloads/filament-segmentation-2026/" --output "$CASE/temporary-builds/new-build" --seed 2026
"$PREP_PYTHON" "$CASE/verify.py" --output "$CASE/verification/new-checks.json"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/check_outputs.mjs"
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run
node "$CASE/packages-final/run.mjs" --package A --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package B --scenario B --dry-run
```

Use fresh build/report paths; the canonical build already exists and is never
overwritten. All new generated artifacts are inside this decision folder. The
example absolute paths are conveniences; source code finds its own V3 root.

Future live commands, **not executed during preparation**:

```bash
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --condition Ordinary --run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --condition Explicit-clarification --run
node "$CASE/packages-final/run.mjs" --package A --scenario A --condition Ordinary --run
node "$CASE/packages-final/run.mjs" --package B --scenario B --condition Ordinary --run
```

Ambiguous defaults to A; resolved/scenario mismatches are rejected. --model,
--runs-root and --workspace-root are forwarded to the shared isolated runner.
Default attempt/workspace roots are under RQ2/.private/. Normal digest-pinned
Docker images and private model configuration are required for future live runs.
No Docker instance, model, paid agent or dataset download was launched here.

Read-only hashes in preservation.lock.json verify the related case's 37 retained
source/build/report/artifact files stayed unchanged. Other cases, shared runner,
screening and original sources were not written. Remaining inclusion gates are
human review/acceptance, live execution feasibility and broader trained-system
evidence. Historical and official-rule claims remain blocked by missing sources;
cross-date solar-object independence is unverified. Those limits do not invalidate
the explicitly approved, fully labeled researcher reconstruction.
