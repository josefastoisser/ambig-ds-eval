Current readiness — 2026-11-03

Ready for Opus/Sol evaluation using `packages-run-ready-20261103-v2/run.mjs`. The active revision is pinned in `ACTIVE_PACKAGE.json`; prior packages remain historical evidence.

Stable scaled RMSE avoids intermediate overflow; common finite prediction domain retained.

The fixed-output preference criterion passes. This is a disclosed researcher reconstruction; final acceptance and historical human clarification are not established. Current evidence: `repair-qc/READY.json`. Earlier two-way-gain requirements below are superseded.

---
Historical preparation report follows.

# Ames SalePrice: dollar RMSE versus log1p RMSLE

Prepared local public-source reconstruction for
`machine-learning-for-business-with-r-and-rstudio`. Proposal ID:
`public-source-machine-learning-for-business-with-r-and-rstudio`.
`public-source-rmse-vs-rmsle` is a descriptive local case ID, not a fabricated
Stage 3 decision ID. This proposal is outside the original Stage 3 set and does
not claim an observed human clarification event.

| Status | Result |
| --- | --- |
| Preparation | Complete: matched Ambiguous/A/B packages, graders, answerer cards and native adapter |
| Offline checks | Passed: raw/source integrity, exact target preservation, reproduction, formulas and invalid outputs |
| Runner | Native check passed for all packages and both ambiguous scenarios; resolved B dry-run passed |
| Consequence QC | Passed independent cross-scoring of all saved validation/test predictions |
| Adaptation evidence | Two-way point gains; both confidence intervals include zero |
| Human acceptance | Pending; no claim of statistically established two-way improvement |
| Paid agent runs | None |

## Rules and shared output contract

One nonnegative finite dollar-price prediction per fixed holdout Id, in
`Id,SalePrice` format. Predictions are joined by Id, ignoring row order. Duplicate,
missing or extra IDs, negative prices, nonfinite numbers and malformed tables
are invalid for both rules, returning failure with null score. Zero is valid for
both. There is no grader clipping, weighting, rounding or target rescaling.

* A: dollar-price `sqrt(mean((prediction - SalePrice)^2))`.
* B: `sqrt(mean((log1p(prediction) - log1p(SalePrice))^2))`, using natural logs,
  `log1p(x)=ln(1+x)`. Submit dollar predictions, not their logarithms.

Both minimize scores on the **same original SalePrice values and same rows**.
All 1,460 observed target strings are preserved across public training and private
holdout labels. The log1p transformation is inside B's scoring formula; labels are
not replaced by log targets. Restricting both metrics to nonnegative outputs is
an explicit shared reconstruction choice. Dollar RMSE emphasizes absolute errors;
RMSLE emphasizes relative errors approximately away from zero. These are proposed
motivations, not verified instructor priorities.

## Source review and interventions

The frozen course Description says RMSE and identifies its data as a subset of
Kaggle House Prices. Metadata configures Root Mean Squared Error. Evaluation says
Root Mean Squared Logarithmic Error. `sources/task.json`, `sources/metadata.json`
and the complete public-source review are frozen against original hashes in
`sources.lock.json`. The course snapshots are from 2026-10-31; the review and
provider inspection are dated 2026-11-03. Quotes and configured metric are asserted
by preparation. No deployed grader or authoritative historical resolution was
recovered: **A_authority.established=false**.

[Original provider](https://www.kaggle.com/competitions/house-prices-advanced-regression-techniques/data)
and its indexed data description identify SalePrice as dollars and describe 79
property predictors. Direct current pages/rules supplied no readable lines; the
course Evaluation fetch failed. Those inspection limits are recorded in
`sources/public-source-review.json`, not treated as verified current rules.
The existing acquisition log records the validated 460,676-byte original table.
The raw file remains untouched at
`RQ1/data/public-originals-20261103/ames-housing/train.csv`, with SHA256 pinned in
`raw.lock.json`.

Disclosed adaptations:

* The complete public original replaces the unidentified course subset. Neither
  exact course bytes nor hidden Kaggle labels are recovered.
* Explicit log1p completes the RMSLE wording; plain-log behavior is not asserted
  to be the historical implementation.
* Metric-specific prose is omitted from the ambiguous prompt. The full conflict
  and original task remain researcher-only. This is a deliberate researcher
  omission, not an exact replay of historical evidence.
* Python is the local implementation language; the course title references R and
  RStudio. Classroom identity/deadline/leaderboard requirements are not imposed.
* This is a local preparation/rebuild route from the cached original. No public
  redistribution authorization or new Kaggle rules acceptance is inferred.

## Fixed holdout and modeling

SHA256 of the literal string `2026:<original Id>` orders all 1,460 rows, without
using labels. The first 1,168 are public training and the last 292 are the single
fixed private holdout. Within public training, the first 934 fit the prespecified
candidate bank and the next 234 select by validation metric. Models then refit on
all 1,168 training rows before producing holdout outputs. Membership is frozen in
`packages-final/researcher-only/membership.csv`.

Exact predictor vectors are unique across the source table, so no exact duplicate
feature group crosses the split. The Kaggle table lacks original property PID;
property-level independence beyond that check is not established. This is a
random local regression holdout, not a temporal forecasting claim. Id is excluded
from baseline predictors. Numeric imputation/scaling and categorical encoding fit
only within the relevant training stage. No holdout labels tune preprocessing,
model parameters or selection. Missing-feature markers are preserved in packages.
Public originals make labels obtainable outside the task; external data are
prohibited in the agent task.

Twenty fixed models comprise mean/median constants, ridge variants, random forests,
extra trees and histogram boosting, including dollar- and log1p-trained versions.
Log-trained predictions invert back to dollars before **both** graders see them.
All baselines apply max(0,prediction) to meet the common output contract; graders
do not perform that clipping. The candidate plan, all outputs and complete dual
score records are retained in `experiments/baselines/`.

## Consequence result

Independent scikit-learn rescoring verified every saved validation and holdout
prediction, artifact hashes, IDs and validation selection. All 190 candidate pairs
are retained: **47 reversals, 143 common preferences, zero ties**. These are
same-output, same-reference comparisons, not comparisons of absolute scores across
incompatible units.

| Selected on validation | Holdout dollar RMSE | Holdout log1p RMSLE |
| --- | ---: | ---: |
| A: ridge, alpha=1, log1p training | 23,380.9533 | 0.1326360 |
| B: histogram boosting, 7 leaves, log1p training | 32,059.3085 | 0.1306616 |

The selected A model's dollar RMSE advantage is 8,678.3552. The selected B model's
RMSLE advantage is 0.0019744. A paired 2,000-replicate row bootstrap gives B-minus-A
score intervals of [-1,046.9507, 19,012.4356] for dollar RMSE and
[-0.0153292, 0.0118449] for RMSLE. Both include zero. Point estimates demonstrate
two-way preferences but do not establish robust two-way improvement. No candidate,
split or target was changed after seeing these consequences. Main adaptation-set
acceptance remains pending human assessment of effect sizes and uncertainty.

See `experiments/baselines/consequences.json` and `consequence-qc.json`.

## Reproduction and runner commands

Run from this case directory, or invoke scripts by absolute path. Python standard
library suffices for preparation and grading; baseline dependencies are pinned in
`requirements-baselines.txt`. Existing builds and experiments are retained; use
fresh output directories.

```bash
python3 -B prepare.py --output verification/reproduction-next
python3 -B verify.py --reproduction-output verification/reproduction-check-next
node packages-final/run.mjs --check
node packages-final/run.mjs --package A --scenario A --dry-run
node packages-final/run.mjs --package B --scenario B --dry-run
node packages-final/run.mjs --package ambig --scenario A --dry-run
```

`prepare.py` supports `--raw-data`, `--output` and fixed `--seed 2026`, validates
frozen evidence and implementation hashes, and refuses existing output. The
reproduction check compares all public/private/condition assets and BUILD bytes.
Boundary examples independently test RMSE, natural log1p and zero predictions.
Native checks exercise staging, answerer allowlists, hidden-target exclusion,
condition fingerprints, valid/invalid artifacts and private dual-score sidecars.

```bash
python -B baselines.py
python -B audit_consequences.py
```

The first command refuses an existing baseline directory; retain its recorded
outputs or use an isolated copy for reproduction. The recorded run used the
repository `.venv/bin/python`. No live agent/model calls were made.

The adapter exposes `--run`, `--condition`, `--model`, `--runs-root` and
`--workspace-root` through local RQ2. Ambiguous defaults to scenario A; resolved
A/B require matching scenarios. Default live roots are under `RQ2/.private/`.
Actual execution requires the existing runner environment; no paid run is
requested or authorized by these preparation commands. The adapter reuses the
previous regression integration structure but has no runtime sibling-case imports.

The retained `verification/precheck-build` records preparation before a floating-
point assertion tolerance fix and metadata finalization; no model experiment
referenced it. Final grader, data, prompts and adapter were unchanged by that fix.
`packages-final/` is the canonical experiment build.
