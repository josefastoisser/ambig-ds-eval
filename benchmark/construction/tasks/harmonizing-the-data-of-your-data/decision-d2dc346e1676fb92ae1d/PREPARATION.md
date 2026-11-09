# Proteomics — numeric partial credit

**Ready to prepare offline; not agent-ready or main-set accepted.**

## Decision and source

Use thread 683992, especially reply 3429317: the question asks whether a guessed
70Y receives partial credit against 80 years; the reply says no partial credit.
A preserves that binary-credit meaning. B is a discussion-inspired proposed
proximity rule, not an organizer policy. Restrict the prediction task to age
metadata extraction from the existing publications. This narrower field scope,
common parser and B formula are researcher adaptations.

## Frozen A/B and common conventions

For each PXD extract the unique age-value set from all exact
`Characteristics[Age]` columns (including duplicate-column suffixes). Submit
`PXD,prediction`, where prediction is a JSON list of age strings. Keep all 102
publicly labeled studies in the frozen split; do not cherry-pick only numeric
or easily extracted ages. Publication groups and membership are frozen in
`preparation-inputs/split.json`. Do not use the unlabeled competition test set.

Canonicalize whitespace/case. Empty/null/NaN, `Not Applicable`, `Not Available`
and `not provided` denote no age, not a numerical zero. Parse a full explicit
nonnegative age with Y/year(s), M/month(s), W/week(s), D/day(s), including compact
sums such as `30Y6M`, and ordered ranges such as `31Y-72Y`. Convert to years
using Y=1, M=1/12, W=7/365.25, D=1/365.25; a scalar is interval [x,x]. Parse
decimal numerals and conversion factors as exact rationals for equality and
deduplication; convert to float only when computing fractional weights. A range
must give a unit on each endpoint, or one shared unit after the entire range.
No fuzzy matching, unit guessing, averaging of a range, or interpreting tumor
stage/accession digits as age. Bare numbers and unsupported text remain opaque
normalized strings and can only match exactly under both rules. Reject negative,
nonfinite or reversed parsed ages. Deduplicate after canonicalization. Publish
this same parser and examples in all conditions.

* **A:** one-to-one binary exact matching of canonical ages/opaque strings.
* **B:** the same matching problem with fractional weights. For parsed intervals
  [l,u] and [v,w], weight is `(h(l,v)+h(u,w))/2`, where `h(x,y)=min(x,y)/max(x,y)`
  for max>0 and h(0,0)=1. Unequal opaque strings or parsed-versus-opaque pairs
  have weight 0. Exact matches have weight 1. Thus 70Y against 80Y gets 0 under
  A and 0.875 under B. This parameter-free relative-closeness choice avoids
  tuning a tolerance to the results; it is a proposed approximate-search utility.

Both use maximum-weight one-to-one matching mass M and per-study F1
`2*M/(n_pred+n_ref)`. Both empty=1; exactly one empty=0. Average equally over
studies, retaining empty-reference cases. Report numeric-affected studies as a
separate stratum. These are age-only canonical scores, not the exact original
multi-column fuzzy leaderboard score. Score range [0,1], larger is better.

## Omission, downstream meaning and consequence experiment

Shared task: recover age metadata and assess set F1; remove only whether near
numeric ages earn fractional credit. Full A/B and answerers state the respective
matching rule. Exact metadata recovery versus approximate cohort search is a
plausible downstream distinction; the latter is our motivation, not established
organizer intent. Do not tell the agent to invent ages in either condition.

Candidate bank: a conservative literal/compact-unit extractor; section-aware
and high-recall variants; deduplicated age/range parsers; confidence thresholds
and source-text-supported alternatives; any already supplied source extraction
baseline clearly labeled as such. Never perturb private reference ages to make
candidates. Include the strongest exact extractor/common solution. Fit only on
train publications, select on validation, evaluate once on test, bootstrap by
publication group. Report extraction uncertainty and missing source evidence;
reference metadata may not actually be recoverable from its supplied article.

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

## Training-context revision, 2026-10-18

Supply cell_line_context.json identically in all conditions, derived only from
the64 training SDRFs: cell-line/age associations and source training study IDs.
Never read validation/test SDRF rows to generate this file. It is supporting
training context, not a claim that an associated age applies to every new paper
or that a new study annotated that age. Keep source articles, references, split,
A/B graders and the missing numeric-credit decision unchanged. Old builds and
null outcomes remain preserved. This improves available factual context without
claiming two-way consequence validation or main-set acceptance.
