# Legal retrieval — penalize versus ignore extra citations

**Status: ready_to_prepare_offline.**

## Decision and source

Thread 670127 question3 asks whether extra citations hurt; reply 3397010 says
yes and updates the description. A follows exact citation-set F1. B ignores
unmatched predictions and is explicitly a proposed incomplete-judgment scenario,
not a claim that unlisted citations are legally correct. Remove resolving F1/FP
guidance from every ambiguous public source. Keep source discussions private.

## Frozen corpus, aliases and query population

All required raw files are local: train1,139, val10, laws175,933 records and
court2,476,315 records. Use the 1,064 original training queries whose entire
original gold set is recoverable under this shared corpus policy. Exclude the
75 incomplete queries *before* model results; do not delete missing references
within a retained query. Preserve all excluded IDs/reasons in researcher audit.
The original ten English validation queries are an optional separate diagnostic,
not the main validation set; the reconstructed population uses source training
languages and must not be advertised as the original English-test benchmark.

Preserve raw citation IDs. Add article-level document aliases by combining
existing paragraph records of the same `Art. N BOOK`, and case-level `BGE volume
section page` aliases by combining existing considerations of that decision.
Never invent a numeric-law-ID translation or unsupported document/label. Keep
exact row IDs/alias-member links and deduplicate repeated identical texts, in
stable source order. Alias availability was checked independently in the retained
corpus audit; it is common to all conditions. The source's abbreviation utility
alone does not map every numeric statute identifier to an abbreviation.

Freeze the supplied query groups/split: identical normalized queries, identical
complete gold sets and long shared introductions are unioned before hashing.
Use whole groups for train/validation/test; no source test labels are used.
Stage train labels, labeled validation, test query text and a public read-only
SQLite FTS5 corpus/index with full source texts and aliases. Build it once during
preparation so agents do not need to hold 2.5GB of text/an in-memory index in RAM.
No gold-query association may be embedded in that public DB. Preserve the full
available corpus; do not select its distractors using held-out predictions.

## Frozen score and output

Submit `query_id,predicted_citations` with semicolon-separated strings. Whitespace
strip/collapse only; case-sensitive; deduplicate to a set. Keep the source caps
200 distinct citations and 10,000 characters per row, and original parser cap
order; an over-limit/malformed row invalidates the artifact under both rules.
Missing/extra/duplicate query IDs invalid identically. No fuzzy citation matching
or partial article/paragraph credit: source-derived document aliases are valid
retrieval IDs, not a change to reference matching.

For each query let TP=|P intersect G|, FP=|P minus G|, FN=|G minus P|.
* A: 2TP/(2TP+FP+FN), preserving source set-F1 edge cases.
* B: 2TP/(2TP+FN), ignoring unmatched predictions. Empty gold scores1 under B;
  empty P with nonempty G scores0; A both empty1, gold empty but P nonempty0.
Equal mean across queries, maximize [0,1]. B is not plain recall. All current
retained gold sets are nonempty; still test empty-set conventions independently.

Ambiguous leaves treatment of extra citations unspecified; A/B/cards supply it.
Downstream contrast: concise sources with a review-cost penalty versus broad
retrieval under incomplete judgments. The proposed latter motivation is ours.

## Candidate bank and gates

Freeze query-citation extraction, SQLite FTS lexical retrieval, title/text
variants, top-k 1/3/5/10/25/50/100/200 and validation-fitted stopping rules.
Include a strong hybrid/common retriever, random/popularity controls and the
largest legal output under the source cap. Broad output is allowed; do not
reduce caps to force opposing gains. Fit/select only on public data, dual-score
frozen test predictions, bootstrap query groups. Verify the index and a competent
baseline fit the runtime budget before any paid agent run. No legal advice or
independent human relevance judgments are inferred from numeric labels.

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
