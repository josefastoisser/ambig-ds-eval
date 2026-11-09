# BioReasoning — aligned versus mixed evaluation cohorts

**Status: ready_to_prepare_offline.**

## Decision and reconstruction boundary

Thread 727502 asks whether public/private scoring follows predefined biological
splits or mixes their rows. Reply 3500846 describes disjoint perturbation/gene
axes but does not recover private row masks. Thread 728199 confirms the submitted
file mixes public/private questions, which does not by itself resolve the
biological composition of either scoring subset. Exact A/B masks below are
researcher proposals, not the original competition masks or a verified official A.

Use original labeled train.csv (7,705 rows), with pert/gene IDs and up/down/none
labels. Original test.csv is unlabeled and unnecessary. Build five disjoint
gene-and-perturbation cohorts using the frozen hash algorithm/membership. Only
rows whose two axes belong to the same cohort are retained; cross-cohort rows
remain host-only unused. This deliberately smaller reconstruction preserves
both-axis isolation. Do not tune membership to class counts or results. All five
cohorts currently contain all three labels; see checks.json.

Fit on train. Public validation contains V1+V2 labels. Test features contain
T1+T2 with no labels. No gene or perturbation identity crosses these five
cohorts. Publish neutral cohort IDs for every retained row under every condition.
Do not stage the source ZIP or full original train.csv. State the shared task
as predicting observed expression-response labels after a perturbation; do not
silently adjudicate the unrelated CRISPRi-versus-knockout wording conflict.

## Frozen coverage and common score

Submit `id,prediction_up,prediction_down`, one row per T1/T2 pair. Probabilities
finite, nonnegative, <=1, sum<=1. Missing/extra/duplicate IDs invalid identically.
Common score is (DE AUROC + DIR AUROC)/2:
DE uses label!=none and score p_up+p_down; DIR uses label==up among non-none rows
and p_up/(p_up+p_down), with a zero denominator replaced by 1 as in the retained
source implementation. Preserve this corner convention, not a new .5 fallback.
Report both components; maximize [0,1]. Undefined reference-class support is a
construction failure. Do not add original fine-tuning/token-metadata requirements
to this local CPU prediction task; disclose that adaptation.

* A: test score on T2 only (one aligned biological cohort); validation on V2.
* B: pooled test score over T1+T2 (mixed cohorts); validation over V1+V2.
  Pool rows before AUROC, not a mean of cohort AUROCs. Full output required under
  both rules; all reference labels/data remain identical. Per-cohort scores are
  always diagnostic outputs. Ambiguous omits which cohort population is scored.

This studies reliability on one specified future biological cohort versus an
evaluation mixing cohorts. Random hash cohorts are not demonstrated functional
cell types or meaningful biological difficulty levels. Do not claim that random
partitioning guarantees different deployment needs or positive two-way gains.

## Candidate bank and gates

Freeze cheap gene-symbol/perturbation-symbol character features, pair/interactions,
regularized multiclass models and supported mechanistic predictions that require
no downloaded weights. Include constant-prior and common models. Hyperparameters
selected on V cohorts; no external annotation fabrication. Repeat the prescribed
selection on the same fixed bank, dual-score on T cohorts and report two-axis
cluster uncertainty/individual cohorts. There are only two test cohorts: this is
a bounded diagnostic of scoring coverage until meaningful consequences and a
credible biological baseline are demonstrated, not proof of broad generalization.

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
