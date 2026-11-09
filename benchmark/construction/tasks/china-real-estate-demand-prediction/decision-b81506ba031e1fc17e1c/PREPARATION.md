# China real estate — full versus late forecast horizon

**Status: ready_to_prepare_offline.**

## Decision and available labels

The saved discussion concerns full-year versus late-half private scoring; the
attachment mentioned in thread 613821 has not been verified and is not needed.
Both exact masks below are proposed reconstructions from public training labels.
Source Evaluation fixes **total new-house transaction amount**, not price/m2.
Use `amount_new_house_transactions`, in 10,000 yuan. Its name differs from output
column `new_house_transaction_amount`; document the mapping in all conditions.

## Frozen time and feature contract

Reconstruct the 96 sectors in original test IDs across Jan2019–Jul2024. Missing
month/sector entries mean zero per source documentation, not inferred/modeled
labels; preserve provenance in split.json. Train Jan2019–Jul2022 (4,128 rows),
validation Aug2022–Jul2023 (1,152), test Aug2023–Jul2024 (1,152).
Scenario A scores all 12 months; scenario B scores Feb–Jul, the last six, for
both validation and test. All conditions submit all 1,152 test rows.

Use a fixed-origin forecast: validation predictions fit only data through
Jul2022; test predictions may refit using public train+validation through
Jul2023. Do not reveal any test-month targets/covariates. Stage only target
histories, month/sector identifiers and known calendar features. Exclude the raw
nearby-sector transaction files, contemporaneous transaction-derived quantities,
retrospective POI and annual statistics whose publication timing is unverified.
This is a declared univariate/panel subset of the original richer task. Do not
feed revealed early test-month actuals into late test predictions under B.

## Shared score and output

Submit `id,new_house_transaction_amount` in the sample's frozen ID order, with
finite nonnegative values. Missing/duplicate/extra IDs or invalid values fail
both rules. On the selected population, e=abs(p-y)/y for y>0; for y=0, e=0 if
p=0 else infinity. The source lacks this zero convention: freeze it as a shared
researcher choice because the source explicitly defines implicit zero targets.
If fraction(e>1)>.30, score=0. Otherwise let q=fraction(e<=1) and
score=1-mean(e among e<=1)/q. Boundary e=1 is an inlier; >30% is strict.
Never clip negative valid scores: the formula can be negative, and its zero
failure score can outrank a negative passing score. Report this source-metric
quirk, outlier fraction and ungated diagnostics. Maximize; range [-3/7,1].
If a shared 0–1 utility is required use .7*score+.3, fixed in advance.

A: score all 12 months. B: score the last six only. No other scoring change.
Ambiguous names the common metric but omits the scored horizon; A/B/cards supply
the mask. Proposed downstream distinction: the whole planning year versus the
later procurement/budgeting horizon, not verified organizer intentions.

## Candidate bank and gates

Freeze zero, seasonal-naive, last-observation, trend/damped-trend, seasonal
regression and pooled autoregressive candidates, including valid horizon-specific
hybrids. Tune using fixed-origin validation, then freeze test predictions. Include
the trivial baselines because of zeros/the score gate. Evaluate both selected
outputs under both masks. Bootstrap sectors and show month-block sensitivity;
only 12 test months means temporal uncertainty remains substantial. Main-set
acceptance requires meaningful robust opposing gains, not just different masks.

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
