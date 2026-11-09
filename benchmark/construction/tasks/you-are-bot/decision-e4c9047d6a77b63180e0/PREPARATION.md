# You Are Bot — LogLoss versus ROC AUC

**Status: ready_to_prepare_offline.**

## Decision, data and omission

Thread 572987: question 3183917 asks why higher-ranked entries have lower ROC AUC;
reply 3184230 says the board actually shows LogLoss and the description was
corrected. A is that documented resolution; B is the originally named AUC rule.
The available description already resolves it: omit that sentence/evaluator
guidance in Ambiguous and label the intervention, rather than claim current
Kaggle instructions are unresolved.

Use only the 786 labeled training dialogues, never `ytest.csv` as labels. Freeze
the supplied transcript-group split: complete transcripts, including speaker-swap
duplicates, stay together. Stage train labels and labeled validation; hold out
both participants' test labels. IDs are `dialog_id_participant_index` and should
not become model features. Preserve original message text/order. Public data can
give the entire dialogue for each prediction. There are 247 both-human dialogues;
do not impose an exactly-one-bot constraint. Audit near-duplicates at build time
and enforce the documented QC revision: remove training members of text-only
near-duplicate connected components touching validation/test. Preserve all
validation/test IDs and labels. Source records remain intact; removed fitting
rows stay researcher-only. Group training calibration folds by these components.
The original unpurged build and reports are archived; this is an explicit
construction repair, not test-score-driven task selection.

## Frozen output and rules

One `ID,is_bot` row per held-out participant; finite p in [0,1], larger=more likely
bot. Missing/extra/duplicate IDs invalid under both rules. No forced pairing,
thresholding, class weights or per-dialogue averaging in grading.
* A: mean binary LogLoss over participant rows, natural logarithms, clip p to
  [1e-15,1-1e-15] for scoring only, minimize. Optional utility exp(-LogLoss),
  fixed before agent results. Report raw loss too.
* B: pooled binary ROC AUC, bot=1, average ties (half credit), maximize [0,1].
  Constant predictions yield .5. Each frozen validation/test partition contains
  both classes; missing reference class is a construction failure, not score zero.

Ambiguous retains the bot-probability task but omits LogLoss-versus-AUC; A/B
prompts and answerers name their rule. Calibrated probabilities for downstream
decisions versus ranking participants for review is our proposed use distinction.

## Candidate bank and gates

Fit char/word TF-IDF logistic models (C=.1,1,10), class-weighted variants and
simple dialogue/length features; include probability calibration fitted within
training folds and a strong calibrated common solution. Validation selects A/B;
test scores are evaluated once and bootstrap units are transcript groups.
AUC is invariant to monotone calibration, so rule differences need not yield
opposing gains. Do not prohibit calibration/common solutions to force criterion 3.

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
