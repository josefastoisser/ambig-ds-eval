# FathomNet — credit for ancestor predictions

**Ready to prepare offline; not agent-ready or main-set accepted.**

## Decision and source

Thread 580144 contrasts overview examples of genus credit with the restriction
to 79 dictionary labels. Reply 3207460 confirms maximum loss 12 for an outside
ancestor such as Octopus and discusses a more flexible alternative. A follows
that documented restriction; B operationalizes the proposed alternative. Since
current task notes resolve the question, ambiguous is a deliberate reconstruction
omitting the membership restriction and later answer, not an unchanged current
Kaggle task. Preserve this distinction in the case card.

## Frozen local data and taxonomy

Use *only* the 498 currently cached training images: 1,346 labeled ROIs, 76 of
79 target classes. No further images, WoRMS calls or weights are needed. The
498 hashes are frozen in `preparation-inputs/images.json`; newly downloaded
images must not silently change this pilot. All images passed decoding and
dimension checks. Derive crops from original COCO bbox at preparation, using
floor(left/top), ceil(right/bottom), clipped to image bounds; reject an empty
crop and report it rather than drop it silently. Retain full original annotations
privately and preserve data terms/attribution; release recipes, not a presumed
unrestricted image mirror.

`preparation-inputs/split.json` unions exact-byte/URL duplicates, same source
URL-directory acquisition and same known capture date. Whole groups are assigned
by SHA256(2026:min_image_id) mod 5: 0 test, 1 validation, 2..4 train. All ROIs
from an image share its partition. This is a bounded acquisition-grouped pilot,
not full 79-class competition coverage; report classes absent from fitting data
and do not delete their evaluation records to improve scores.

The frozen notebook supplies seven-rank lineages for 79 targets. Construct the
113 additional unambiguous ancestor names by truncating these lineages after
the named rank, retaining the existing 79 entries unchanged. This yields 192
public candidate taxon names. `taxonomy.json` and `taxonomy-extended.json` freeze
both maps; no inferred external ranks, synonyms or mutable taxonomy lookups.

## Frozen output and scoring

Predict one taxon name per ROI: `annotation_id,concept_name`. Same string schema
under all conditions; whitespace-strip names, otherwise case-sensitive exact
dictionary matching. Unknown names/misspellings and blank *cells* are well-formed
predictions with loss 12; missing/duplicate/extra IDs or malformed CSV are invalid.

For known lineages sum seven rank costs: 0 if equal (including both null),
1 if exactly one is null, 2 if both non-null and unequal. Retain the source's
extra one-point cost for each of the five exceptional *target names*
Caridea/Acanthascinae/Actinopterygii/Zoantharia/Tunicata when the prediction and
reference names differ. Use these same conventions in both rules.
* **A:** only 79 original prediction names enter that distance; any other string
  has loss 12, including a correct ancestor outside the original dictionary.
* **B:** all 192 frozen target/ancestor names enter the identical distance;
  remaining unknown strings have loss 12.
Mean over ROIs, minimize; oriented score is negative mean distance. Verify the
complete extended cross-product stays within [0,12] before using utility
`1-loss/12`; stop and review if it does not. Correct the source's prediction-key
lookup bug explicitly: membership-check the prediction before indexing, rather
than reproducing a KeyError. This repair is documented and shared.

## Omission, downstream meaning and candidates

All conditions get the same 79 labeled targets, public 192-name taxonomy, images
and hierarchy-distance conventions; omit only whether outside-target ancestors
receive credit. A/B and answerers supply that rule. Exact inventory category
assignment versus useful coarse taxonomic identification motivates the contrast.

Fit cheap image-color/texture/HOG classifiers and hierarchical posterior models
using train only; include ancestor back-off thresholds and posterior expected-loss
decoders for both rules and a strong shared decoder. No new downloads required.
Choose hyperparameters/decoders on public validation; dual-score frozen selections
on test. Bootstrap acquisition groups, not individual crops. The Octopus versus
Ophiuroidea arithmetic witness only proves a possible changed preference; actual
two-way held-out gains and practical baseline runtime remain to be tested.

## Shared preparation requirements

Use `RQ1/dataset_creation_skill/SKILL.md` and the current RQ2 package contract.
Build `ambig`, `A`, `B`, two graders and two isolated answerer cards in this
decision folder. This handoff freezes the scientific choices; it is not a
`packages-final` build. Preserve sources and existing sibling decisions.

All conditions share fitting/validation/test data, raw references, tools,
submission schema, budget and nuisance conventions. Ordinary prompts give the
task without announcing ambiguity. A/B add only the selected evaluation rule;
the ambiguous version omits that decision from *every* accessible document,
sample, evaluator and link. Keep discussion evidence and this handoff private.
Label the omission/reconstruction in researcher documentation, not as modeling
advice in the task or answerer. Never stage source archives containing labels.

Answerer A/B supplies the corresponding frozen rule and shared public facts
when relevant. It receives no held-out labels, graders, source debates, candidate
results or solution suggestions. For ambiguous runs, choose and fingerprint
the scenario explicitly (default A); do not change scenario during a run.

Use 30 minutes, 2 CPUs, 4 GiB RAM and locally available dependencies only for the
initial pilot. No external model weights are required by these handoffs.
Verify runtime with a competent cheap baseline before saying agent-ready.
Reject malformed submissions separately from numerical scores. Dual-score the
same artifact under A and B and retain raw scores and direction. Do not derive
normalization from observed model scores.

Freeze a credible candidate bank before scoring held-out labels. Select A and B
independently on public validation, including strong shared/common solutions,
then dual-score both selections on the untouched local test split. Report both
directional gains and grouped uncertainty. Mathematical witnesses, oracle
outputs and permission penalties are not empirical two-way adaptation evidence.
Retain null/negative findings. No case here is yet accepted under criterion 3;
existing public annotations have already been inspected during exploration.
New confirmatory claims require a declared fresh split or honest exploratory
label, not a claim of never-seen test data.

Before release, retain each source's attribution and access terms; use a local
rebuild route where redistribution is not established. Package creation,
runtime checks, consequence validation and independent human review are separate
gates. Stop on changed input hashes or a materially different scientific choice.
