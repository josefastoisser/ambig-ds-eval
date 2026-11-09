# House-price intervals — temporal coverage

**Ready to prepare offline; not agent-ready or main-set accepted.**

## Decision and source

Thread 588017 asks whether newer-than-training sales affect the score; reply
3241298 does not establish the actual public/private split. Neither exact mask
is verified historical policy. A/B below are proposed coverage scenarios.
The original feature-only test has 2,833/200,000 newer rows (1.4165%). Preserve
that small share rather than increasing it to obtain a result.

## Frozen data and prediction contract

Use labeled `dataset.csv`, never fabricate or retrieve original hidden test
prices. Membership is frozen in `preparation-inputs/split.json`: train uses
sales through 2022 from training property groups; validation contains 9,858
historical and 142 sales from 2023; test contains 9,858 historical and 142 sales
from 2024 onward. Group by rounded 4-decimal coordinates; use the documented
physical fingerprint only for missing coordinates. Assign whole groups by
SHA256(2026:group) mod 5; no group occurs in more than one partition. Select
the fixed stratum sizes by SHA256(2026:partition:id), independent of prices.
Unused later rows remain unused and never enter fitting data.

Stage train and labeled validation, full test features, and a matching sample
submission `id,pi_lower,pi_upper` for *all* 10,000 test IDs. Every condition has
the same masks derivable from dates; only which population is scored differs.
Keep private test sale prices out of public files. Shared feature exclusions:
remove `land_val,imp_val,join_status,join_year,sale_nbr,sale_warning`, which can
reflect retrospective valuation/join/sale processing. Reject direct target
copies and check duplicate feature rows across partitions before packaging.
These are cleaned retrospective data, not verified as-of historical snapshots;
do not claim a deployment-realistic future forecasting test. Sale year/date
and physical metadata remain available identically in all conditions.

## Frozen scoring rules

90%-nominal interval loss for a sale price y is
`(upper-lower) + 20*max(lower-y,0) + 20*max(y-upper,0)` in original currency.
* **A:** mean loss over all 10,000 test sales (historical and newer).
* **B:** the same mean over the 9,858 historical test sales only.
Report raw mean loss, minimize; oriented score is its negative. Both use the
same reference annotations and submitted intervals. No empirical-coverage gate,
regional weights, per-stratum averaging, clipping or rounded currency. Require
finite ordered bounds and exactly one row per test ID. A missing prediction is
invalid under both, including a newer row not scored by B. Always report each
stratum's count, loss and empirical coverage as diagnostics under both rules.

## Omission, meaning and candidate bank

Ambiguous specifies Winkler loss and the fixed data, omitting the scored
time population. A/B/answerer explicitly give their coverage masks. Historical
portfolio coverage versus a portfolio also including later market transactions
is the proposed downstream distinction. Common scoring population size differs
by design, not data availability; the newer fraction is tiny, so a null is likely.

Freeze quantile regressors, tree residual intervals, conformal and time-aware
calibration/window variants and a strong shared model. Fit on train, select on
validation under its corresponding all/historical rules, freeze predictions,
dual-score on test. Include a common hybrid using any legitimate date-conditioned
calibration; do not prohibit it to manufacture a trade-off. Bootstrap property
groups and report uncertainty by date block as a sensitivity analysis. Newer
rows and effective date clusters are few; require a meaningful robust effect
before main-set admission. Do not retune the newer weight after seeing results.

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
