Current readiness — 2026-11-03

Ready for Opus/Sol evaluation using `packages-run-ready-20261103-v3/run.mjs`. The active revision is pinned in `ACTIVE_PACKAGE.json`; prior packages remain historical evidence.

Common MAE/MSE numerical validity and stable arithmetic; run outputs now supported under RQ2/.private.

The fixed-output preference criterion passes. This is a disclosed researcher reconstruction; final acceptance and historical human clarification are not established. Current evidence: `repair-qc/READY.json`. Earlier two-way-gain requirements below are superseded.

---
Historical preparation report follows.

# ETTh1 OT: MAE versus MSE

Prepared public-source reconstruction for `2023-mlmathematical-foundation-of-sia`.
This is proposal `public-source-2023-mlmathematical-foundation-of-sia`, outside the
original Stage 3 set; `public-source-mae-vs-mse` is a descriptive local case ID,
not an invented screening decision ID or human clarification event.

| Status | Result |
| --- | --- |
| Preparation | Complete; matched Ambiguous/A/B packages, graders, cards and adapter |
| Offline QC | Passed, including exact reproduction and source/raw integrity |
| Runner | Native check passed for all packages and both ambiguous scenarios; B dry-run passed |
| Consequence QC | Passed independent saved-output cross-scoring |
| Main adaptation eligibility | Not passed: validation selections coincide, hence no two-way gains |
| Human review | Pending |
| Paid runs | None |

A is MAE and B is MSE, both minimized on precisely the same unweighted OT targets
and finite-real predictions, joined by ID. No clipping, target scaling, rounding,
weighting or annotation substitutions. Duplicate, missing, extra IDs, malformed
CSV and nonfinite outputs are failures with null scores. Row order is irrelevant.

## Public-source and historical limits

The source review finds configured **Mean Absolute Error** in competition metadata,
while Description and Evaluation explicitly specify **MSE**. Neither the deployed
backend nor a historical clarification is established: `A_authority.established`
is false. Frozen original task and metadata, review record and hashes are in
`sources/` and `sources.lock.json`; the complete intervention card is
`case-card.json`. There are no recovered discussion threads or Stage 3 decision
for this newly proposed case.

Provider: https://github.com/zhouhaoyi/ETDataset . The provider identifies ETTh1's
hourly records, six power-load variables and OT as oil temperature. The exact
2,589,657-byte CSV is the preserved local
`RQ1/data/public-originals-20261103/ett-temperature/ETTh1.csv`, hashed in
`raw.lock.json`. This is the clean public original. **It lacks the classroom
release's added noise in the six load features.** No noise is synthesized and no
claim is made that these are identical classroom competition bytes. Local network
retrieval attempts failed; the already-downloaded source cache was used unchanged.
The provider remains credited; this package is a local research construction,
not a claim of permission to republish restricted classroom materials. Original
classroom rules/identity/report requirements and explicit metric-specific prose
are omitted from agent inputs and retained as researcher evidence. The ambiguous
prompt is therefore a disclosed researcher omission, not an exact historical replay.

MAE treats deviations linearly; MSE places greater relative cost on large errors.
Those are proposed downstream priorities, not verified instructor motivations.
Agents receive only the selected prompt and identical public CSV/DATA assets;
source debate and full original task are private.

## Chronology and leakage controls

All 17,420 original hourly rows and OT target values are preserved. Public train
has the 13,176 pre-2018 records. Private test has 4,244 records beginning 2018-01-01;
public test contains dates and six covariates, never OT. The baseline fit segment
ends 2017-06-30 and validation spans July–December 2017. After validation selection,
each prespecified candidate refits on all pre-2018 history. Test results never tune
a model. Only contemporaneously provided load covariates and calendar transforms
are used; no OT lags, target-derived features, future-target windows or randomized
row split. Scaling is fitted within the relevant training segment. Membership is
saved in `packages-final/researcher-only/membership.csv`.

This is covariate-conditioned prediction of a withheld block, with test covariates
supplied, rather than a claim that those future loads are known in deployment.
The original public target data remain obtainable outside the task; external data
use is prohibited in the task. This local holdout is not Kaggle private-test recovery.

## Consequences

Thirteen fixed candidates include mean/median constants, ridge variants, Huber,
absolute/squared-loss histogram boosting variants and a random forest. All saved
validation/test predictions and complete score records are retained in
`experiments/baselines/`. Independent scikit-learn rescoring verified all test
outputs, artifact hashes, IDs, validation selection and all 78 pair comparisons:
13 reversals, 65 common preferences, zero ties.

Both validation criteria selected `constant_median`. Its held-out MAE is
7.626631078477966 and MSE is 72.5694544785869. Consequently selected A and selected B
are identical, with zero difference and [0,0] paired 168-hour block-bootstrap
intervals. This null is retained, not replaced with test-selected winners.
Pairwise reversals show different rankings; they do not establish useful adaptation
or satisfy the quality criteria's main-set two-way gain gate. Human acceptance
remains pending. See `consequences.json` and `consequence-qc.json` in that directory.

## Commands

Run from this case directory (scripts locate V3 by their own path). Existing builds
and experiments are immutable; choose fresh destinations for reproduction.

```bash
python3 -B prepare.py --output verification/reproduction-next
python3 -B verify.py
node packages-final/run.mjs --check
node packages-final/run.mjs --package A --scenario A --dry-run
node packages-final/run.mjs --package B --scenario B --dry-run
node packages-final/run.mjs --package ambig --scenario A --dry-run
```

`verify.py`'s first recorded run already exists; it intentionally refuses reusing
its reproduction directory. For a later verification run, use an isolated copy
or a fresh reproduction destination. The preparation CLI accepts `--raw-data`,
`--output` and fixed `--seed 2026`; it refuses changed frozen evidence, changed raw
bytes and existing output. Python standard library suffices for prepare/grade.
Baselines and independent QC use `requirements-baselines.txt`; the recorded run
used the repository `.venv/bin/python`.

```bash
python -B baselines.py
python -B audit_consequences.py
```

Baseline output must also be fresh. No paid experiments were launched. The adapter
supports `--run` through native RQ2 with package/scenario, condition, model and
workspace/run-root options; that is an execution interface, not authorization for
paid runs. Checks retain workspaces, scenario fingerprints and dual-score sidecars.
The adapter reuses the reviewed wine-case integration structure, adapted for strict
finite-real regression, MAE/MSE, zero-perfect scores and ID/OT schema. It uses
only V3's local RQ2 modules and does not import sibling cases at runtime.

Provider license: [CC BY-ND 4.0](https://raw.githubusercontent.com/zhouhaoyi/ETDataset/main/LICENSE). This delivery is a local preparation/rebuild route. Public redistribution of the derived task tables remains pending review of the license terms; no public release was performed. See `sources/license-review.json`.
