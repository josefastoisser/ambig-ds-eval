# Pig posture — T1 versus T2 priority

**Status: ready_to_start_diagnostic_preparation.** Raw images and annotations
arrived on 2026-10-18; split, baseline and consequence checks remain pending.

The source wording conflict supports A: T2 macro-F1 primary, T1 tie-break;
B: T1 primary, T2 tie-break. Same test images, labels, two prediction heads and
training resources in every condition. Both heads predict one posture class per
instance under the same fixed label set; no changing localization/granularity.
Exact data output schema and localization convention must follow the actual
annotation inventory when downloaded, rather than be guessed from a notebook.

Raw inputs are now under `downloads/multi-view-pig-posture-recognition/raw/`,
with the unchanged source ZIP alongside and `RAW_DATA_MANIFEST.json` recording
per-file hashes and archive/extracted agreement. T1 has 3,090 images / 22,934
instances; T2 has 3,150 / 23,450, including identical T1 rows plus 516 instances
in 60 additional images. Test has 1,350 images / 11,708 unlabeled instances.
All referenced images exist. The native CSV schema is `row_id,image_id,width,
height,bbox,class_id` for training, no `class_id` for test; bounding boxes are
absolute `[xmin,ymin,width,height]`. The source submission is `row_id,class_id`,
with classes 0–4 in `pig_posture_classes.txt`. Preserve that schema in each
of the paired T1/T2 prediction files and document their shared container/paths.
These are instance classification inputs; do not turn this into box detection.

Retain camera/pig-batch groups and T2's extra target-camera context
without target-animal overlap. Define fixed chronological/camera/batch holdouts;
do not invent subject IDs when only camera/file timestamps are available.
Keep all instances of a frame together and audit neighboring frames and images
duplicated between T1/T2. Hide held-out labels from both training variants.
Fit T1 predictions using only the allowed T1 fitting partition and T2 predictions
using only its allowed T2 partition; archive/workspace isolation must support
that distinction. No official hidden-test labels are supplied, so reconstruct
common labeled validation/test partitions from training and disclose the
resulting limits on reproducing the original camera/batch shift.

For the local comparison freeze macro-F1 absent-class behavior and tie precision
identically. Recommended declared tie convention: round each component to six
decimals with half-even rounding and compare the integer pair lexicographically.
Retain the pair; do not use an arbitrary floating epsilon as a replacement for
true lexicographic order. If a scalar is required for frozen p,s in0..1,000,000,
use (p*1,000,001+s)/(1,000,000*1,000,002), marking p as the primary component.
This is a shared researcher convention, not recovered Kaggle tie precision.

The candidate bank must include every legal combination of best T1 and best T2
heads. With independent heads a shared winner may remove the trade-off. Do not
forbid hybrids or invent a shared-model restriction to force positive gains.
Treat as a priority/contract diagnostic unless substantive model-selection
consequences survive those controls. Raw data readiness does not establish
two-way gains or runnable package readiness.

## Common construction requirements

Use `RQ1/dataset_creation_skill/SKILL.md`, `RQ1/dataset_quality_criteria.md` and
the RQ2 package contract. Follow the evidence path/hash in `preparation_spec.json`.
Preserve raw inputs and earlier sibling cases. Produce one deterministic
`prepare.py`, matched `packages-final/{ambig,A,B}`, private A/B graders/cards,
and the minimal existing-runner adapter. Ordinary prompts do not announce
ambiguity or remind the agent to ask. All data, labels, budgets, tools, nuisance
conventions and submission schema are common; remove only the tested decision
from every ambiguous public source. Discussions, alternate prompts, source
archives containing labels and these handoffs stay host-only.

Answerer A/B supplies its selected rule and relevant public facts when asked;
no labels, source debate or modeling advice. Default ambiguous scenario A;
fingerprint an explicitly requested B separately. Final graders accept the same
artifact, preserve both raw scores/directions and report invalid outputs
separately. Initial budget: 30 min, 2 CPUs, 4 GiB; demonstrate a competent cheap
baseline fits before marking agent-ready. No downloaded model weights required.

Freeze a credible candidate bank and public-validation selections before scoring
test predictions. Include strong common/hybrid solutions and retain nulls.
Dual-score independently selected A/B solutions on the same held-out references;
report both gains and grouped uncertainty. An arithmetic witness, differing score
units or a permission penalty is not evidence of two-way held-out gains. Agent
R/G are outcomes, not admission filters. These are exploratory reconstructions
from already public/inspected labels; do not claim untouched confirmatory data.

Keep release/access terms and researcher adaptations in researcher documentation.
Ready to prepare does not mean packages exist, empirical consequences pass,
runtime checks pass, or independent human review has occurred. Cases with
unresolved blockers below must not be marked ready or receive fabricated labels.
