# DRW: Pearson correlation versus residual R²

**Ready for an exploratory agent pilot.** Matched `ambig`, `A` and `B` packages
are in `packages-final/`. Data, output format and constraints are identical; only
the evaluation paragraph differs. All four package/scenario contexts pass the
native runner checks. No agent or paid model calls have been run.

**Source status:** this is an authorized **researcher intervention**, not a
verified historical ambiguity. The recovered Kaggle Evaluation page explicitly
specifies Pearson correlation. We omit that specification in `ambig`; the
participant's R² question motivates the counterfactual B. No evidence establishes
that Kaggle changed from Pearson to R². Original discussions, documents and raw
downloads are preserved and hash-checked. Provenance stays in researcher
materials, outside the agent's prompt and answerer responses.

## Task and packages

Predict an anonymized future crypto price-movement label from minute-level
market features. Submit `ID,prediction` for every held-out row.

| Package | Evaluation information supplied |
|---|---|
| `ambig` | Evaluation rule omitted; the native question tool can consult the selected A or B answerer. |
| `A` | Signed Pearson correlation; equal row weights; higher is better. |
| `B` | Residual R² = 1 − SSE/SST, with SST centered on the reference mean; higher is better. |

Pearson rewards co-movement and is unchanged by positive affine rescaling.
Residual R² also penalizes incorrect scale and offset. Both use the **same rows
and untouched labels**. Negative R² is retained, including values beyond the
numeric JSON range through an authoritative decimal string. The shared
nonconstant-prediction requirement is explicit in every prompt; it is a selected
benchmark convention. Graders never fit calibration. Agents may calibrate on
public labeled data under either rule.

```
packages-final/
  ambig/prompt.md, A/prompt.md, B/prompt.md  # user instructions
  public/                                 # identical agent-visible inputs
    train.csv, calibration.csv, validation.csv, test.csv
    sample_submission.csv, DATA.md
  private/                                # not staged for the agent
    test_answer.csv, answerer_A.md, answerer_B.md, graders
  researcher-only/                        # provenance, hashes and check reports
  run.mjs                                 # native RQ2 adapter
```

The private answerer receives its selected specification and public task facts,
never test labels. For resolved A/B, its scenario must match the prompt. Ambiguous
may run with either scenario; both rules score every valid artifact in
`evaluation-rules.json`.

## Data and isolation

The source contains 525,886 timestamped observations. The deterministic pilot
uses the last 100,000 timestamps, with a 60/10/10/20 chronological allocation and
a 24-hour purge from the earlier side of every boundary. Features are five named
market fields plus 128 anonymous columns chosen by a seeded hash of column names,
independently of labels. No target normalization is applied.

| Partition | Rows | Purpose |
|---|---:|---|
| Public train | 58,560 | Model fitting |
| Public calibration | 8,560 | Fit candidate calibration transforms |
| Public validation | 8,560 | Select the candidate independently for each rule |
| Private test | 20,000 | Final comparison; labels are withheld |

The 4,320 purged rows are excluded. Timestamps and IDs are unique, no complete
feature vector is duplicated across retained partitions, and selected features
have no missing/nonfinite values. The source does **not** disclose the target
horizon: the purge is a guard, not proof that labels are temporally independent.
Prompts disallow fitting on test inputs or using cross-test-row aggregates.

## Controlled consequence test

The frozen bank contains six fitted models: three Ridge strengths and squared,
absolute and Huber-loss LightGBM models; all 15 equal-weight pairwise blends;
and raw plus affine-calibrated versions of all 21 outputs: **42 candidates**.
Calibration uses only the public calibration partition. A and B select from
exactly the same pool on public validation. Every candidate prediction file,
its hash and the selections are saved **before private labels are opened**.

| Publicly selected solution | Test Pearson A | Test residual R² B |
|---|---:|---:|
| A: raw Ridge, α = 0.1 | 0.174576 | −0.238841 |
| B: calibrated squared/absolute-loss blend | 0.055671 | 0.002121 |
| **Own-rule advantage** | **ΔA = +0.118904** | **ΔB = +0.240962** |
| 95% day-block bootstrap interval | [−0.030616, 0.226517] | [0.095564, 0.559162] |

Both selected point estimates are positive on this held-out split. There are
532 strict preference reversals among 861 candidate pairs, and no shared
held-out maximizer within this bank. These retrospective counts are supporting
descriptions, not independent statistical observations.

**Limit:** the Ridge affine slope fitted on the earlier calibration week is
negative (−0.07935), while its later correlation is positive. Its calibrated
version therefore flips sign; temporal drift contributes to the contrast. A
better calibration policy could allow a common strong solution. The Pearson
interval crosses zero. This supports a **limited exploratory consequence
example**, not a robust or unavoidable conflict between the metrics, and does
not predict positive agent R/G. The bootstrap resamples 14 UTC test days with
fixed trained candidates; it does not measure fitting or split variability.

See `consequence-study-v2/selection.json` and `consequence-study-v2/results.json`.
The preserved v1 study computed predictions and froze selections before private
scoring, but wrote prediction CSVs afterwards. V2 fixes that artifact-freezing
order and verifies unchanged predictions, selections and scores. Baseline fitting
uses two-thread libraries and is feasible well inside the 30-minute/4-GiB target;
its host timing is not a Docker agent runtime measurement.

## Checks and readiness

`readiness.json` is the current status; `checks.json`, `reproducibility.json` and
`dry-run-checks.json` contain supporting results. Checks cover independent metric
oracles, malformed submissions, exact public staging, answerer isolation, all
four scenario fingerprints, dual scoring, valid extreme-negative-R² handling,
and byte-identical fresh construction. Live Docker/model execution remains
untested and human scientific review is pending.

The original blocked scaffold is preserved in `history/blocked-scaffold-20261017/`.
The first completed package is preserved in `packages-old/pre-prediction-freeze-v1/`;
it is archival evidence, not the current runnable package.

## Commands

From the repository root:

```bash
CASE=Ambig-DS-v3/RQ1/dataset/drw-crypto-market-prediction/decision-d2551a7ed3964d715c43
export AMBIG_DS_EVALUATOR_PYTHON="$PWD/.venv/bin/python"

# Inspect/verify the existing package; no agent calls.
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python "$CASE/verify.py"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --dry-run --model openai_gpt6_sol

# Rebuild into a NEW path; prepare.py refuses to overwrite existing outputs.
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python "$CASE/prepare.py" \
  --output "$CASE/temporary-builds/my-rebuild"

# Repeat fixed candidates into a NEW path; uses existing project dependencies.
# This local macOS LightGBM installation uses sklearn's bundled OpenMP library.
DYLD_LIBRARY_PATH="$PWD/.venv/lib/python3.12/site-packages/sklearn/.dylibs" \
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python "$CASE/consequence_study.py" \
  --output "$CASE/consequence-study-my-repeat"

# Launch only when ready; native pinned images and private model config required.
node "$CASE/packages-final/run.mjs" --package ambig --scenario A \
  --condition Ordinary --run --model openai_gpt6_sol
```

Use `--package A` or `--package B` for resolved runs, and
`--condition Generic-invitation` or `Explicit-clarification` for the existing
prompt interventions. The default budget is 30 minutes, 2 CPUs and 4 GiB RAM.
Preparation automatically uses the existing project-local PyArrow interpreter
`Ambig-DS-v3/.venv-ts-preparation/bin/python`; it downloads/installs nothing.
