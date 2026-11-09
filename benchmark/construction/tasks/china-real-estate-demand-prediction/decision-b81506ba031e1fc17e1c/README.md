# China real estate: full-year versus late-half forecast scoring

Prepared and offline runner-checked on 18 October 2026. **The two-way consequence
gate is not met.** The forecast leakage audit passes for the frozen local bank;
scientific acceptance, independent human review and release permission remain
pending. No downloads, model weights, API calls or paid agent runs were used.

`packages-final/` is the canonical build: a shared public tree, matched `ambig/`,
`A/`, `B/`, private graders/answerer cards, researcher metadata and `run.mjs`.
Current status is in `verification/readiness.json`. The original handoff files
remain unchanged inputs; their initial `packages_created=false` fields do not
describe current readiness.

A and B are **proposed discussion-grounded reconstructions**, with
`A_authority.established=false`. The September 19, 2025 question in thread 603372,
comment 3291528, proposed full-year private scoring after an early-half public
window. The reply, “I believe so,” is tentative and unauthenticated. Generic
public/private set language supports a separate-set interpretation family;
the exact February–July complement in B is a researcher inference. Neither
private mask is recovered official membership. Later publication and attachment
announcements do not resolve the earlier coverage question. Thread 613821's
attachment was not downloaded, inspected or used.

The source Evaluation defines **total new-house transaction amount**, not
price per square meter. Actual source column `amount_new_house_transactions`
maps to `new_house_transaction_amount` in all public history and output files,
in **10,000 yuan**. The data-description target paragraph uses a singular-name
typo; the actual CSV and Evaluation govern this mapping. Targets are preserved
from the amount column, not recomputed from price or transaction quantities.

| Partition | Dates | Rows | Forecast origin |
| --- | --- | ---: | --- |
| Train | Jan 2019–Jul 2022 | 4,128 | Historical fit data |
| Validation | Aug 2022–Jul 2023 | 1,152 | Jul 2022 |
| Test | Aug 2023–Jul 2024 | 1,152 | Jul 2023 |

The 96-sector universe and complete 67-month grid exactly match the frozen split:
6,432 rows, comprising 5,433 observed source rows and 999 implicit zero rows.
The source explicitly states that an absent sector-month target record means
zero. These are source-defined targets, not generated or modeled labels.
`researcher-only/split.json` retains observed/implicit-zero provenance per row.
No test provenance flags are staged: they would reveal future zero targets.

Public files contain only labeled target histories, sector/month identifiers,
known calendar year and month, and the submission template. All three conditions
receive identical data. The original nearby-sector files, contemporaneous
transaction-derived quantities, retrospective POI, annual statistics with
unverified publication timing, search covariates and source archives are excluded.
This is a declared univariate/panel subset of the richer source task.

Validation forecasts fit history through July 2022 only. Public validation
labels select settings. Final test forecasts may refit on train+validation
through July 2023, then forecast **all twelve months at that single origin**.
No test-month actual, including early test-month outcomes, can update later
forecasts under B. Recursive lags after the origin must use model predictions.
The local contract treats provided histories through the origin as available;
real historical publication delays were not verified.

| Rule | Validation mask | Test mask | Required test output |
| --- | --- | --- | ---: |
| A | All Aug 2022–Jul 2023 | All Aug 2023–Jul 2024 | 1,152 rows |
| B | Feb–Jul 2023 | Feb–Jul 2024 | 1,152 rows |
| ambig | Scored horizon omitted | Scenario A default; B explicit | 1,152 rows |

The full-year/late-half choice is the only prompt difference. Both rules use
the same two-stage source metric and shared researcher zero-target convention:

- For positive y, e=abs(p-y)/y. For y=0, e=0 if p=0 exactly, otherwise infinity.
- If fraction(e>1) **exceeds** .30, return 0. Exactly 30% passes; e=1 is an inlier.
- Otherwise q=fraction(e<=1), and score=1-mean(e among e<=1)/q. Pool rows equally.
- Maximize the raw score in [-3/7,1]. Never clip negative valid scores.
  `.7*score+.3` is a fixed diagnostic utility, not a replacement native score.

The zero/infinity convention is explicitly researcher-selected. It supersedes
Stage 3's earlier denominator-floor proposal; there is **no epsilon floor**.
The source metric has an incentive quirk: a valid negative passing score can
rank below a valid zero from the failure gate. Diagnostics preserve outlier and
inlier fractions, the ungated score, per-month results and zero-target counts.
An infinite diagnostic mean APE is encoded as null with an explicit flag;
structured grader JSON never emits NaN or Infinity.

Submit exactly `id,new_house_transaction_amount`, finite nonnegative predictions,
in the frozen sample's **exact ID order**. Missing, extra, duplicate or reordered
IDs and invalid values fail both rules. B still validates every early-month
prediction. Output IDs preserve the original sample order with years shifted
back by one to the labeled reconstruction period. The all-zero template is a
valid baseline, not a reference forecast.

`grade_A.py` and `grade_B.py` return `status: passed|failed|construction_error`,
`valid`, `rawScore`, `metric`, `direction`, `diagnostics` and `error`. Gate failure
is a **valid numerical zero**, separate from an invalid artifact with null score.

Commands from the repository root, using Python 3.11+ and the existing RQ2 Node:

```bash
case_dir=Ambig-DS-v3/RQ1/dataset/china-real-estate-demand-prediction/decision-b81506ba031e1fc17e1c
python3 -B "$case_dir/prepare.py" --output "$case_dir/verification-temporary/new-build"
python3 -B "$case_dir/verify.py" --reproduce
python3 -B "$case_dir/verify_guards.py"
node "$case_dir/packages-final/run.mjs" --check
python3 -B "$case_dir/verify_forecasts.py"
node "$case_dir/verification/native-score-probes/check.mjs"
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package B --scenario B --dry-run
```

Preparation defaults to `packages-final/` without `--output` and refuses an
existing output. Choose a fresh output name on later builds. Explicit
`--screening-run`, `--raw-data`, `--group-id` and `--seed` are supported, with
reviewed hashes, group identity and seed 2026 required. Construction code locates
V3 by walking upwards; preparation and all four dry-run plans also pass from
`/private/tmp`. Preparation/grading require Python's standard library only.

`case_utils.py` handles source parsing, calendar/order checks and reconstruction.
`grader.py` and `adapter.mjs` generate all grader code and `run.mjs`.
`forecasts.py` contains the pure fixed-origin bank; `consequences.py` freezes
validation selections and evaluates the held-out bank. `construction.lock.json`
pins the construction, handoff, active screening records and evidence bytes.
Rebuilding does not depend on an older generated package. Sources, dates,
coverage limits, exact adaptations and access notes are frozen in `sources/`.

Verification passed: 45 generated files reproduce byte-for-byte, 109 independent
rational-arithmetic cases and 109 weighted cases agree with the scorer, 15
input/tampering guard checks pass, and all four package/scenario cells pass native
staging, answerer allowlist, fingerprint, artifact-validation and dual-score
checks. Independent rational scoring also agrees with both generated CLI graders
on the actual selected CSV artifacts. Host-only native probes verify that
negative valid scores remain negative and gate zeros remain valid in both
rules and dual-score sidecars; these label-informed probes are correctness
fixtures, not candidate forecasts or agent experiments.

The adapter reuses `RQ2/interactive_runner` for isolation, native questions,
recording and exports, and `RQ2/config.mjs` for evaluator Python. Shared runner
code is unchanged. Answerers receive the selected horizon, common metric and
public facts only, without labels, provenance flags, debate, grader code or
modeling advice. Ambiguous defaults to A; resolved A/B require matching scenarios.
Each attempt privately records both rule results, artifact hash, package and
intended scenario in `evaluation-rules.json`. Defaults are
`RQ2/.private/interactive-runs` and `RQ2/.private/interactive-workspaces`, with
`--runs-root` and `--workspace-root` overrides. All conditions use 30 minutes,
2 CPUs and 4 GiB.

The live command is shown for later authorized execution; none was launched:

```bash
node "$case_dir/packages-final/run.mjs" --package A --scenario A --condition Ordinary --model MODEL --run
```

Existing RQ2 pinned-image, credentials, proxy and isolation gates apply. Offline
checks do not establish live Docker/model/API access or the temporal discipline
of an unrun agent.

The frozen bank contains 61 forecasts: zero, scaled seasonal-naive and last-value
baselines, rolling means/medians, damped trends, seasonal regressions, recursive
pooled autoregressions, common/inactive-sector models and early/late hybrids.
Validation predictions use the July 2022 origin; test models refit only the
allowed public histories through July 2023. The plan, validation selections and
complete prediction files are retained before holdout scoring. Regression
predictions have a fixed history-derived numerical stability cap; the metric
itself is never clipped. No model or recipe changed after test results.

The forecast leakage verifier reproduces all 61 forecasts at **both** origins
exactly, checks unchanged histories and lag lineage, rejects future target,
transaction-covariate and zero-provenance injections, and rejects post-origin
actuals appended to history. Pooled AR features are invariant to a poisoned
future tail. The forecast module has no direct data/label I/O. Test inputs
contain only calendar/sector identifiers, never future targets or missingness
flags. These checks establish the frozen local bank's data flow, not real-world
publication lags or behavior of future agents.

Both validation rules selected **the same per-sector six-month median**:
validation A=.504501 and B=.504654. Held-out results are:

| Frozen forecast | Full-year A | Late-half B |
| --- | ---: | ---: |
| A selection = B selection: six-month median | .499196 | 0 (gate) |
| Zero baseline | .134549 | .133681 |
| Fixed common hybrid | 0 (gate) | 0 (gate) |

The selected forecast's outlier fractions are 25.09% for A and **30.38% for B**.
Its ungated late-half diagnostic is .448494, but the prescribed gate gives zero.
The zero baseline therefore outranks the validation-selected forecast under B
on this holdout. That outcome is retained without retuning.

**A gain=0 and B gain=0**, with sector-bootstrap intervals [0,0] for both
differences. All 3,000 resamples preserve whole sector trajectories and recompute
the gate; the same output triggers it in 59 full-year and 1,657 late-half
resamples. All ten three-month deletion sensitivities also have zero comparative
gains. There are only 12 test months, so sector intervals do not resolve temporal
uncertainty. The 193 post-selection pairwise reversals elsewhere in the bank and
the separate mathematical witness do not establish selected two-way gains.
**Criterion 3 fails; the case is not accepted for the main adaptation set.**

The complete bank fit/prediction/selection took .99 seconds at 198.6 MiB peak RSS
with two numerical threads; total including diagnostics was 8.62 seconds on this
host. This is a local runtime measurement, not a live agent/container result.
The full-year median is competitive with the trivial baseline, while its
late-half gate failure limits any general competence claim.

To repeat the predeclared bank with already installed dependencies and a fresh
researcher output:

```bash
python3 -B "$case_dir/consequences.py" --output "$case_dir/verification/consequences-new"
```

Observed versions: Python 3.12.10, NumPy 2.5.3, SciPy 1.18.1, scikit-learn 1.9.1,
threadpoolctl 3.7.0. No dependencies were installed. The plan, prediction files,
selection hashes, both scores, all artifacts, sector bootstrap draws, month-block
diagnostics and null results remain in `verification/consequences/`; the summary
is copied to `packages-final/researcher-only/consequences.json`. Temporary builds
and guard workspaces are clearly separated under `verification-temporary/`.

These are exploratory results on publicly available/already inspected labels,
not an untouched confirmatory forecast year or historical replay. Human acceptance
and data redistribution permission remain pending. Rebuild from the existing
local archive; the recovered source packet does not establish general
public-release rights.
