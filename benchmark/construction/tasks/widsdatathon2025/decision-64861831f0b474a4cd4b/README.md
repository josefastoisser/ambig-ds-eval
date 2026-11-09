# WiDS 2025: within-target F1 averaging

**Prepared, runner-checked and empirically evaluated. No two-sided held-out
own-rule advantage was established. Final human acceptance and the original
Kaggle evaluator remain unverified.** No agent experiments or asset downloads
were performed.

`packages-final/` is the canonical matched Ambiguous/A/B build. This is a
discussion-grounded reconstruction of decision `decision-64861831f0b474a4cd4b`,
not an exact historical replay or a verified Kaggle resolution. Both complete
rules are proposed researcher specifications; `A_authority.established=false`.

## The controlled decision and its evidence

The original [March 16 question](https://www.kaggle.com/competitions/widsdatathon2025/discussion/568480)
explicitly distinguished binary, weighted, macro and micro F1. The March 21 reply
recommended binary F1 while retaining case weights and averaging across the two
targets. The March 27 reply recommended weighted F1 without resolving whether
that meant class averaging or case weighting. Reply-author roles are unknown.
The recovered Evaluation page documents double female-ADHD case weights and the
two-column average, but its version date is unknown. The March 24 participant
code has missing tokens; its formula cannot be verified as executable code.

The active screening run is
`RQ1/results/community-2025-new-after-first-748-20261017T094245Z-final-catchup/`.
The original evidence, stage records, manual review and reviewed construction
are frozen locally in `sources/`, `sources.json` and `construction.lock.json`.
Preparation checks IDs, source hashes and canonical stage-state hashes. The
manual review's file-byte hashes and the pipeline's canonical JSON hashes are
verified separately. Changed evidence requires review.

For every reference row, both rules use
`w_i = 2 if ADHD_Outcome_i = Sex_F_i = 1 else 1`, on both targets. For class
`c`, let `F1_c = 2 TP_c / (2 TP_c + FP_c + FN_c)`, using these weighted counts.
A zero denominator gives zero. For each target:

| Package | Within-target rule |
| --- | --- |
| A | Positive-class binary `F1_1` |
| B | `(n_0 F1_0 + n_1 F1_1)/(n_0+n_1)`, where `n_c` is the **weighted reference** support |
| ambig | Retains weighted-F1 terminology; omits this within-target decision |

Both take the equal mean of the two target scores. B's weighted-support
convention, hard binary outputs, positive label 1, zero-denominator behavior,
exact string IDs and row order are frozen local choices. Scores maximize and
ties remain ties. Only class averaging differs between conditions. Other WiDS
groups provide context; they are not additional cases or independent human
clarification events here.

`source-verification.json` records the authority audit. The official Workshop 3
landing page was inspected, but the notebook/evaluator was not acquired. See
[MISSING_ASSETS.md](MISSING_ASSETS.md) for missing authority files and acquisition
commands. All required local training assets are present. The original
leaderboard mask and official test labels are not used.

## Data and contract

The existing raw ZIP is preserved at
`Ambig-DS-v3/downloads/widsdatathon2025/widsdatathon2025.zip`. Only TRAIN_NEW is
used: 1,213 distinct participants, 27 metadata fields and all 19,900 connectome
features. Connectomes are lossily converted from CSV to float32 NPZ; metadata
retain float64 values and missing cells. No label-driven feature selection is
performed in preparation.

The participant-disjoint, joint-label-stratified split has 727 training, 243
public validation and 243 held-out participants, with seeds 2026/2027. There are
no duplicate connectome vectors. The held-out joint-label counts are 43 male
non-ADHD, 33 female non-ADHD, 117 male ADHD and 50 female ADHD. Family identifiers
are unavailable; sites overlap across splits. This estimates performance on new
participants at represented sites, not on new families or new sites. Full audits
and split membership are private in `researcher-only/`.

All conditions share one immutable `public/` tree. Training and validation CSVs
have labels; held-out CSV/NPZ inputs do not. Submit the same CSV under either
rule, with exact header `participant_id,ADHD_Outcome,Sex_F`, exactly the test IDs
in test order and literal hard predictions `0` or `1`. Probabilities, missing,
extra, duplicate or misordered IDs and malformed labels are invalid, with null
scores rather than numerical zero.

The prompts, output contract, public inputs and budget match across conditions:
**30 minutes, 2 CPUs, 4 GiB**. Source discussions, alternate prompts, manifests,
labels, graders, result files and answerer cards are absent from the agent
workspace. The answerer receives the selected scenario card and public facts.
Ambiguous defaults to scenario A; `--scenario B` selects B explicitly. Resolved
A/B reject the other scenario. Every submission is privately scored under both
rules, with both results, its hash and the intended scenario saved in
`evaluation-rules.json`.

Recovered source restrictions prohibit redistribution of participant data. Keep
generated participant files local and share reconstruction recipes instead.

## Frozen local candidate study

`candidate-protocol.json` and `candidates.py` were frozen before this study.
The shared bank has 13 fitted model configurations: metadata logistic regression
over C/class balancing, full-feature logistic regression, metadata histogram
boosting with/without training row weights, and metadata/full-feature ExtraTrees.
Two probability blends and 15 global thresholds from .15 through .85 yield 225
policies per target and their 50,625 Cartesian combinations. The bank includes
strong different-model-per-target policies, rather than requiring a common model.

Imputation, categorical encoding, quantitative/connectome standardization and
models fit training data only. The implemented quantitative scaling is shared
across model families (the protocol's statement about preserving the original
quantitative scale for tree models is inaccurate). This is an affine transform;
it does not introduce validation or held-out information. IDs are never features.
Training case weights, when used, come only from training references. No
held-out true subgroup membership determines any prediction or threshold.

Each rule separately selects the model and threshold per target on public
validation, breaking ties by model name then increasing threshold. Equal target
weights make this equivalent to joint selection. There is no refit. All
validation/test probabilities and the choices were saved and hashed before the
prediction/selection code first read private held-out answers. Grader self-tests
and split audits inspect reference labels separately; those labels are never
used for model fitting or selection. No policies were revised after measurement.

Both rules selected metadata logistic regression C=.1, threshold .55 for ADHD.
A selected full-feature logistic regression C=.01, threshold .35 for Sex_F.
B selected the full-feature logistic/ExtraTrees blend, threshold .35 for Sex_F.
The resulting ADHD predictions match; 11 of 243 Sex_F predictions differ.

| Validation-selected output | Validation A | Validation B | Held-out A | Held-out B |
| --- | ---: | ---: | ---: | ---: |
| A-selected | 0.801589 | 0.778199 | 0.773887 | 0.738802 |
| B-selected | 0.800262 | 0.787119 | 0.748700 | 0.723953 |

The own-rule differences on the untouched modeling holdout are:

| Comparison | Gain | Paired participant bootstrap 95% interval |
| --- | ---: | ---: |
| A(A-selected) − A(B-selected) | **+0.025186** | [0.004579, 0.048934] |
| B(B-selected) − B(A-selected) | **−0.014849** | [−0.033464, 0.001905] |

The negative B gain is retained. The A-selected output performs better under
both held-out rules, so these choices **do not establish a held-out crossover**.
The intervals use 2,000 paired participant resamples, conditional on the fixed
models/predictions. They omit training, model-selection and split uncertainty.
One split does not establish population-wide effects or agent behavior.

The strongest common model with both thresholds fixed at .5, selected on public
validation under either rule, was `blend_linear_hist`: held-out A=.711215 and
B=.696581. All 15 fixed-.5 model/blend results are retained, along with 21 strict
reversals among the selected and fixed-.5 outputs. Such reversals show that the
rules can rank real outputs differently; they do not change the failed two-sided
own-rule-gain finding. The mathematical witness is recorded separately in
`researcher-only/checks.json`. All joint validation/held-out scores and all frozen
probabilities remain in `consequence-study/`.

The sweep took 27.9 seconds internally (30.3 seconds including startup), with
peak process RSS 779.4 MiB and two numerical/job threads. `bounded_sweep.py`
adds a 30-minute wall watchdog and sampled 4-GiB RSS watchdog. Host execution is
not Docker CPU affinity or a hard container memory limit. The native runner uses
its existing 2-CPU/4-GiB container limits and this adapter fixes the execution
budget at 1,800,000 ms. No agent/model API calls or downloads occurred.

## Verification and retained evidence

`REPORT.json` and `packages-final/researcher-only/completion.json` contain the
final audit and hashes. Checks passed for:

- 100 independent scikit-learn scoring-oracle cases, boundary cases and a
  mathematical ranking reversal; both selected outputs were independently rescored.
- 11 invalid-submission types, each rejected by both graders with null scores.
- Participant separation, CSV/NPZ alignment, all connectome fields, matched
  prompts, exact public inventories and absence of held-out labels in inputs.
- Four native offline staging/answerer/validation/grading/fingerprint checks:
  ambig/A, ambig/B, A/A and B/B, including valid/invalid dual-score sidecars.
- Four credential-free dry runs confirming the 30-minute plan; no Docker or
  agent was launched.
- Byte-identical reconstruction of public/private assets, condition prompts and
  generated code using frozen evidence and seed.

The first offline runner check exposed a JSON object-key-order comparison bug.
`adapter.mjs` now compares mapping values with `isDeepStrictEqual`. The initial
studied build, original adapter and lock are retained in
`packages-old/pre-runner-fix/` and `sources/initial-construction/`; the failed log
is `runner-check.log`. `runner-repair.json` records the repair. A fresh build
matched all original data, prompts, labels and graders byte for byte. Only
adapter and construction metadata changed after the study. No model sweep was
repeated or retuned. `runner-check-fixed.log` records the passing check.

`prepare.py` depends on the local `data.py`, retained grading/adapter sources,
construction records and frozen source copies. `grader.py` uses the Python
standard library. Host preparation/checks/study use the recorded versions in
`requirements.txt`, Python 3.12.10 and Node 24.14.0. Native integration imports
only this V3 tree's RQ2 modules and selects Python via `RQ2/config.mjs`.
`finalize.py` checks the frozen predictions, recomputes validation selection and
independently scores the two selected outputs without fitting any model.

## Commands

From this repository root, set the case path once. Preparation refuses existing
output, preserving builds already referenced by measurements.

```bash
case_dir="$PWD/Ambig-DS-v3/RQ1/dataset/widsdatathon2025/decision-64861831f0b474a4cd4b"

# Reconstruct in a fresh temporary output; defaults locate the screened run/raw ZIP.
python3 "$case_dir/prepare.py" --group-id decision-64861831f0b474a4cd4b --seed 2026 --output "$case_dir/scratch/reproduction-1"

# Verify canonical assets and optionally generate/compare another fresh rebuild.
python3 "$case_dir/verify.py" --rebuild
node "$case_dir/packages-final/run.mjs" --check
python3 "$case_dir/finalize.py"

# Offline run-plan inspection; these commands make no model calls.
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run --model openai_gpt6_sol
node "$case_dir/packages-final/run.mjs" --package A --scenario A --dry-run --model openai_gpt6_sol
node "$case_dir/packages-final/run.mjs" --package B --scenario B --dry-run --model openai_gpt6_sol

# Optional deterministic baseline reproduction in a fresh output; no agent is used.
python3 "$case_dir/bounded_sweep.py" --output "$case_dir/scratch/consequence-reproduction-1"
```

For separately authorized future agent runs, the adapter's executable interface
is `node "$case_dir/packages-final/run.mjs" --package A --scenario A --run
--condition Ordinary --model MODEL` (one shell line). Equivalent B and ambiguous
selections use the same interface. Follow `RQ2/README.md` for private model
configuration and pinned agent/proxy images; these assets were not acquired or
tested live here. Run/workspace roots default to `RQ2/.private/` and can be
overridden with `--runs-root` and `--workspace-root`.
