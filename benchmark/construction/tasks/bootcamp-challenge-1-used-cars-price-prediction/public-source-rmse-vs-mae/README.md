Current readiness — 2026-11-03

Ready for Opus/Sol evaluation using `packages-run-ready-20261103-v2/run.mjs`. The active revision is pinned in `ACTIVE_PACKAGE.json`; prior packages remain historical evidence.

Stable scaled RMSE avoids intermediate overflow; original price units and duplicate groups verified.

The fixed-output preference criterion passes. This is a disclosed researcher reconstruction; final acceptance and historical human clarification are not established. Current evidence: `repair-qc/READY.json`. Earlier two-way-gain requirements below are superseded.

---
Historical preparation report follows.

# Used-car Price: RMSE versus MAE in INR lakhs

Prepared local public-source reconstruction for
`bootcamp-challenge-1-used-cars-price-prediction`. Proposal ID:
`public-source-bootcamp-challenge-1-used-cars-price-prediction`.
`public-source-rmse-vs-mae` is a descriptive local case ID, not an invented Stage 3
decision ID. This newly reviewed source is outside the original Stage 3 set;
no historical human clarification event is claimed.

## Rules and provenance

A minimizes `sqrt(mean((prediction - Price)^2))`; B minimizes
`mean(abs(prediction - Price))`. Both use the same unchanged observed Price
values in **INR lakhs**, with the same test rows and unweighted means. Predictions
remain in lakhs, not rupees or crore. One lakh equals 100,000 rupees; the target
column is not multiplied by that factor. RMSE places greater relative emphasis
on large errors; MAE emphasizes typical absolute errors. These are proposed
priorities, not documented organizer motivations.

Both accept the identical artifact: `Id,Price`, one nonnegative finite prediction
per test Id, with row order ignored by ID matching. Zero is valid; negative or
nonfinite predictions, duplicate/missing/extra IDs and malformed CSV are invalid
with null scores. Graders do not clip, round or convert either predictions or
reference targets.

The frozen task's data description explicitly identifies Price as INR lakhs, and
Evaluation names MAE. Frozen metadata configures Root Mean Squared Error. This
supports a disclosed metadata/prose reconstruction; the deployed grader is not
verified and `A_authority.established=false`. Source snapshots are dated
2026-10-31; public-source review is dated 2026-11-03. Preparation asserts the cited
wording and configured metric against frozen original files and hashes.

[Public upstream](https://www.kaggle.com/datasets/avikasliwal/used-cars-price-prediction)
was checked, but its current page supplied no readable lines. The current bootcamp
Evaluation fetch failed. The metric reference, official scikit-learn MAE
documentation, was readable. Original evidence comes from preserved task/metadata
and the public-source review, not an invented inspection of inaccessible content.
See `sources/`, `sources.lock.json` and `sources/public-source-review.json`.

The preserved public CSV is
`RQ1/data/public-originals-20261103/used-car-prices/train-data.csv`, 662,723 bytes,
with SHA256 pinned in `raw.lock.json`. Its 6,019 observed Price strings remain
unchanged. This upstream table replaces the unknown classroom split; matching
schema is not proof of exact competition bytes. The blank index header becomes
`Id`; metric-specific wording is omitted from the ambiguous prompt. Those are
researcher interventions, not a historical replay. The local rebuild route uses
already acquired bytes; no current rules acceptance or public redistribution
clearance is inferred. No hidden test labels are needed or invented.

## Duplicate control and fixed split

The audit finds 6,002 distinct full predictor vectors: 17 repeated rows in 16
multiple-row groups. All 16 groups have multiple recorded Price values. Every
observed value is retained without averaging, deletion or replacement.

A conservative grouping key uses normalized Name, Year, Fuel_Type and Transmission.
Normalization case-folds and collapses whitespace. It ignores location, mileage,
owner and condition differences so potential relistings remain together even if
those fields change. There are 3,798 groups, including 1,135 multiple-row groups;
the largest has 16 rows. This deliberately overgroups some distinct vehicles.
No VIN or registration identifier exists in the table; different names/spelling
or model years can escape this grouping, so full entity deduplication is not
claimed. Every exact repeated vector and every conservative group stays within
one partition.

The fraction derived from `SHA256('2026:' + canonical_group)` selects fit below
0.64, validation from 0.64 through below 0.80, and holdout otherwise, independently
of labels. This yields:

| Partition | Rows | Groups |
| --- | ---: | ---: |
| Fit | 3,911 | 2,453 |
| Validation | 971 | 630 |
| Fixed holdout | 1,137 | 715 |

Public train combines fit and validation: 4,882 rows. Public test withholds Price.
The baseline bank selects only on validation, then refits each fixed candidate
on all public training rows before producing holdout outputs. This is a grouped
regression task, not a temporal deployment claim. No alternate split was tried
after seeing performance. Membership, repeated IDs/prices and complete audit
counts are in `packages-final/researcher-only/`.

## Unit parsing and preprocessing isolation

Raw feature strings remain in public CSVs. All conditions receive the same
`units.py` helper and DATA.md. Parsing is stateless and never reads Price:

| Field | Convention |
| --- | --- |
| Mileage | Separate kmpl and km/kg features; no assumption that fuel mass equals fuel volume |
| Engine | Numeric CC |
| Power | Numeric bhp; literal `null bhp` and empty entries become missing |
| New_Price | Lakh unchanged; Cr multiplied by 100 to obtain lakhs |
| Year, Kilometers_Driven, Seats | Numeric parsing; empty/null markers missing |

Mileage includes 5,951 kmpl, 66 km/kg and 2 empty records. Engine has 36 empty
entries; Power has 36 empty plus 107 literal `null bhp` values. New_Price has
5,195 empty, 807 Lakh and 17 Cr entries. Observed numerical zeros remain zeros.
Unexpected units fail rather than silently losing suffixes. Example checks verify
that 1.25 Cr becomes 125 lakhs and km/kg is not put in the kmpl channel. **Only
New_Price feature units are converted; target Price is untouched.**

Baseline numeric median imputation/scaling and categorical missing-value/rare-
category encoding fit within each training stage only. Every pipeline asserts
its fitted numeric medians against that stage's training rows and its scaler
sample count against the training count. No target-derived imputation, global
fit on train+test, target encoding or holdout-informed tuning is used. Price and
Id are excluded from features. The parser is checked for invariance to changing
Price. External data are prohibited in the agent task, although public originals
make labels obtainable outside the task.

## Preparation, checks and execution

Run from this case directory, or invoke scripts by absolute path. Preparation and
grading use Python standard library only. Baseline dependencies are pinned in
`requirements-baselines.txt`. Existing builds and experiment outputs are retained;
choose fresh reproduction destinations.

```bash
python3 -B prepare.py --output verification/reproduction-next
python3 -B verify.py --reproduction-output verification/reproduction-check-next
node packages-final/run.mjs --check
node packages-final/run.mjs --package A --scenario A --dry-run
node packages-final/run.mjs --package B --scenario B --dry-run
node packages-final/run.mjs --package ambig --scenario A --dry-run
```

`prepare.py` also accepts `--raw-data` and fixed `--seed 2026`, refuses changed
frozen sources/construction/raw bytes, and refuses existing output. Its generated
BUILD records public/private/condition hashes and source code. Verification
compares regeneration bytes, checks target preservation, unit examples, zero/
negative/nonfinite cases, wrong/missing/duplicate/extra IDs and group isolation.
Native checks stage all three packages and both ambiguous scenarios, audit
leakage, compare public hashes, validate scenario-specific answerer references
and fingerprints, and exercise private dual-score sidecars. Checks and grading
assets are absent from agent workspaces.

```bash
python -B baselines.py
python -B audit_consequences.py
```

The baseline command requires a fresh experiment directory. The recorded run uses
the repository `.venv/bin/python`. The adapter supports native `--run`,
`--condition`, `--model`, `--runs-root` and `--workspace-root`, defaulting live roots
to `RQ2/.private/`. Ambiguous defaults to scenario A; resolved packages require
matching scenarios. The integration reuses the existing regression adapter's
structure but imports only local RQ2 modules at runtime. No paid agent/model
runs are part of preparation.

## Consequence QC and readiness

Twenty fixed candidates include mean/median constants, ridge variants, random
forests, extra trees and histogram boosting with squared/absolute training losses.
Dollar-style raw-target and log1p-trained variants all return predictions in the
original INR-lakh units before either grader scores them. Baselines apply
max(0,prediction) to meet the shared contract; graders do not clip. No candidate
or split was changed based on holdout results.

Independent scikit-learn scoring verifies every saved validation/holdout output,
IDs, artifact hashes, validation-only selections and all 190 candidate pairs:
**20 preference reversals, 170 common preferences, zero ties**. Complete records
and outputs remain in `experiments/baselines/`; summaries are also in
`packages-final/researcher-only/`.

| Selected on validation | Holdout RMSE, lakhs | Holdout MAE, lakhs |
| --- | ---: | ---: |
| A: extra trees, leaf=1, raw target | 4.287062 | 1.438042 |
| B: extra trees, leaf=1, log1p training | 4.275094 | 1.410515 |

The validation-selected B model wins under **both** held-out metrics. This common
winner is preserved; test-selected replacements are not substituted. B-minus-A
score differences are -0.011968 RMSE and -0.027528 MAE, both in lakhs. Paired
1,000-replicate bootstrapping of intact vehicle groups gives 95% intervals
[-0.389177, 0.258048] and [-0.102451, 0.042863], respectively. Both include zero.
The fixed candidate bank demonstrates ranking differences but does **not** pass
the main adaptation-set criterion of meaningful held-out gains in both directions.

| Status | Result |
| --- | --- |
| Prepared | Complete: matched Ambiguous/A/B packages, graders, cards, adapter |
| Offline QC | Passed: unit/target/group checks and byte-identical reproduction |
| Runner checked | Native checks passed for all packages and both ambiguous scenarios; B dry-run passed |
| Consequence QC | Passed independent saved-output scoring and comparison audit |
| Main adaptation gain gate | Not passed; selected B is a common winner, with uncertainty spanning zero |
| Human reviewed / accepted | Pending |
| Paid agent/model runs | None |

This is a completed local preparation and QC result, not final dataset acceptance
or a verified historical resolution. See `STATUS.json`, `consequences.json` and
`consequence-qc.json` for machine-readable status and full precision.
