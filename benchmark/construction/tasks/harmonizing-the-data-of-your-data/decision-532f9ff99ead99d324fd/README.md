# Ontology name versus accession matching

One matched case is prepared under `decision-532f9ff99ead99d324fd`, merging
supporting evidence from `decision-7bd8550610459e847815`. No second case folder
was created. The canonical build is [packages-final](packages-final/):

- [Ambiguous](packages-final/ambig/) leaves the accession matching requirement unspecified.
- [Resolved A](packages-final/A/) accepts matching names without a matching AC.
- [Resolved B](packages-final/B/) additionally requires exact AC for a reference with a well-formed accession.

Publications, raw annotations, split, output contract, name harmonization,
reference coverage mask, aggregation and runtime budget are fixed across all
conditions. Only the matching requirement and its consequent entity identity
differ: A deduplicates by harmonized name; B by `(name,AC)` with maximum
one-to-one matching. Plain-text references require only names under both rules.

## Reconstruction and sources

This is a **researcher intervention informed by the discussions**, not a verified
historical omission. The agent-facing task deliberately omits the inspected
scorer and explicit acceptance replies. It represents only automatic scoring;
final expert review, adaptive April thresholds and adjudicated ranks are outside
scope. The original assessments and bundles remain intact in
[sources/screening](sources/screening/). [Merged evidence](sources/merged-evidence.json)
deduplicates shared source IDs while retaining both groups and their chronology.

The March 11 and March 26 replies describe NT sufficiency, but the recovered
author roles are unknown. A remains a proposed local specification with linked
code support, not a verified authoritative historical resolution. The March 23
request occurred after the March 11 reply; repeated confusion is not evidence
that the rule was still unresolved. The supporting final-ranking decision
contributes context, not another independent ambiguity case.

The [linked repository scorer](https://github.com/NCEMS/Kaggle-Harmonizing-the-data-of-your-data/blob/main/src/Scoring.py)
was inspected in a readable web-indexed snapshot. It extracts NT without
comparing AC. Revision and deployment were not verified: raw retrieval returned
404, API/history access failed, and the Kaggle notebook exposed no body. Its
matcher, F1 calculation and coverage differ from the selected local proposal.
See [scorer inspection](sources/scorer-inspection.json); no exact historical
scorer fidelity is claimed.

The construction follows the completed primary assessment's frozen
Levenshtein/connected-components/entity-set proposal. The supporting assessment's
open scientific choices are resolved by those conventions: automatic scoring
only; well-formed ontology parsing; fixed handling of plain/malformed references;
and fixed reference-based coverage. The April review/threshold changes are not
treated as clarifications of the earlier automatic rule.

## Data and matching conventions

The existing ZIP passes CRC checks and contains 102 paired publication/SDRF
studies, GPT extraction outputs, the baseline prompt and submission template.
No public file needed by this build is missing, and nothing was downloaded.
Private official test annotations are unavailable, so the package uses a
holdout from the public labeled training data.

Studies sharing normalized publication titles or full bodies, excluding their
raw-file lists, are linked before splitting. This finds 90 independent groups
within 102 PXDs, including six groups with repeated publication text. The entire
group is held out when `SHA256("2026:" + minimum_PXD)` interpreted as an integer
is divisible by five. The result is 88 training PXDs and 14 held-out PXDs.
There is no seed search, outcome-based selection or prediction-based filtering.

The transport is one CSV row per PXD: `PXD,prediction`, where prediction is a
JSON object mapping exact metadata headers to lists of strings. This replaces
sample alignment with the source task's unique-entity representation. Original
held-out SDRF bytes are preserved privately; no reference values are rewritten
or synthesized. Public training profiles aggregate original cell values, and
publication JSON files are copied byte for byte. Duplicate suffix headers remain
separate fields. The agent does not receive held-out gold or GPT outputs.

Names are trimmed and case-folded. A well-formed semicolon encoding has one
nonempty uppercase `NT` and at most one nonempty uppercase `AC`; identifiers
retain case. Malformed encodings and values without NT are literal names.
Use normalized Levenshtein similarity at least 0.80, inclusive, and connected
components on reference/prediction names separately for each evaluated pair.

The mask comes only from the original reference: exclude ID/PXD/raw-file/Usage
columns and pairs with only Not Applicable. Empty strings and literal nan are
null. Prediction omissions cannot remove a pair. F1 is
`2*matches/(reference_entities+predicted_entities)`; both empty is one. Average
equally across the same fixed pairs. The holdout contains 291 evaluated pairs,
including 99 pairs with 105 parsed accession-bearing reference entities.

## Verification and consequences

[Final Python checks](verification/checks-final.json) passed:

- 34 frozen completed screening files and 17 quotation entries, comprising 12 distinct quotes.
- Byte-identical reproduction of 144 generated files from a fresh working directory.
- Disjoint publication groups, unchanged original annotation/document bytes and matched prompts.
- Independent parser, fuzzy-boundary, maximum-matching, mask, F1 and invalid-artifact examples.
- Guards against changed evidence, group, seed, ZIP, missing ZIP and existing build destinations.

[Native runner checks](verification/native-check-final.json) passed for Ambiguous/A,
Ambiguous/B, Resolved A/A and Resolved B/B: exact shared public assets, workspace
isolation, approved answerer contexts, distinct fingerprints, native submission
validation and private dual grading. Invalid outputs receive null scores and
both complete rule results are recorded in private `evaluation-rules.json`.
Four offline dry-run plans passed. No model, Docker agent or screening process
was launched. Current status is in [READINESS.json](READINESS.json); immutable
BUILD metadata records prepare-time status.

[Consequences](packages-final/researcher-only/consequences.json) distinguish two
forms of evidence. Gold-derived full versus NT-only renderings tie at 1 under A;
under B their scores are 1 and 0.66323024, a margin of +0.33676976 for the full
rendering. This checks the mechanism on real annotations, not extraction-system
performance or synthetic target construction.

The downloaded GPT extraction outputs are also evaluated, with a fixed
documented conversion from their tags to unsuffixed SDRF headers. A second
output adds exact-name, unique-accession lookup using **training profiles only**.
Both score 0.06576938 under A. Under B they score 0.03025964 and 0.03255059,
so the existing-minus-augmented margin changes from zero to -0.00229095.
This is a measured tie-to-preference change on fixed existing outputs; no
strict reversal was found in the tested pool. These are local adapted scores,
not Kaggle scores, new model runs or generalization measurements.

One canonical build is retained. Reproduction copies are clearly marked under
`temporary-builds/`. Preliminary metadata/checks are retained under
`verification/before-route-label/`; [route-label-update.json](verification/route-label-update.json)
records the honest intervention labeling. Package data, prompts, graders,
candidate outputs and scores were unchanged; final checks were rerun.

## Commands and remaining gates

Commands work from any directory. Grading/preparation use Python's standard
library; the adapter uses the local RQ2 harness and evaluator selection. Build
destinations and Python verification reports must be fresh.

```sh
CASE=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/harmonizing-the-data-of-your-data/decision-532f9ff99ead99d324fd
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/prepare.py" --seed 2026 --output "$CASE/temporary-builds/manual-rebuild-01"
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/verify.py" --output "$CASE/verification/recheck-01.json"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run
node "$CASE/packages-final/run.mjs" --package A --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package B --scenario B --dry-run
```

For a later authorized experiment, replace `--dry-run` with `--run --model MODEL`
and optionally add `--condition Ordinary|Generic-invitation|Explicit-clarification`.
Ambiguous defaults to scenario A; resolved packages require their matching
scenario. Runs/workspaces default to private RQ2 directories. Digest-pinned
images and private model configuration are prerequisites; see
[RQ2/README.md](../../../../RQ2/README.md). No live command was executed.

Remaining inclusion gates: human scientific/source review; historical document
and deployed-code recovery; authority verification; original-scorer fidelity;
annotation/grouping review; any external redistribution review; and live runtime
feasibility. Expert-adjudicated final ranking is outside this case, with no
operational policy invented. Prepared, runner-checked and consequence-checked
do not imply human review or final inclusion.

The requested acquisition command is below, **not executed**. All required
public assets already exist locally. The command cannot recover private truth,
historical versions or an expert-review rule. Preserve the existing ZIP and use
a fresh directory for any later reacquisition.

```sh
kaggle competitions download -c harmonizing-the-data-of-your-data -p Ambig-DS-v3/downloads/harmonizing-the-data-of-your-data
```

[missing-assets.json](missing-assets.json) records present and unavailable assets.
