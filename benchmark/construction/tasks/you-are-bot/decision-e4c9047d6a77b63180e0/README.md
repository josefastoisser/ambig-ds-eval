# You Are Bot: LogLoss versus ROC AUC

Prepared and offline runner-checked on 18 October 2026. **The main-set two-way
consequence gate is not met.** Independent human acceptance and data-release
permission review remain pending. No downloads, model weights, API calls or paid
agent runs were used. A competent local baseline fits the execution budget.

`packages-final/` is the canonical build: one shared public tree, matched
`ambig/`, `A/`, `B/`, private graders and answerer cards, researcher metadata and
`run.mjs`. The handoff files remain frozen inputs, so their original
`packages_created=false` fields are not a current status report. Current status
is in `verification/readiness.json`.

The recovered official Evaluation snapshot explicitly says LogLoss and lower is
better. A uses that documented metric family and direction. The question in
thread 572987, comment 3183917 (21 April 2025), explicitly names ROC AUC and
supports the B reconstruction. Reply 3184230 reports correcting the description;
its author's scoring authority is not independently authenticated. The old page
wording and whether any evaluator implementation changed are unverified. This
case deliberately removes known metric information from the recovered task;
it is a declared researcher intervention, not an exact historical replay.

The original Russian sources, dates, coverage limits, access notes and source
IDs are frozen in `sources/`. The source card distinguishes the official page
from the unauthenticated reply. The 2026 solution write-up is later context,
not evidence of the 2025 rules. Calibrated probabilities for downstream decisions
and rankings for human review are proposed use cases, not documented deployments.

| Rule | Score | Direction |
| --- | --- | --- |
| A | Participant mean binary LogLoss, natural logs, clip to [1e-15, 1-1e-15] for scoring only | Minimize |
| B | Pooled binary ROC AUC, bot=1, exact ties receive half credit; raw probabilities | Maximize |

`exp(-LogLoss)` is a fixed diagnostic utility. Raw loss remains the native A
score. These formula/edge conventions are researcher completions; no historical
Kaggle evaluator implementation was recovered. The supplied later handoff
supersedes Stage 3's negative-loss orientation and clipping of both metrics.

Both rules accept the same UTF-8 `ID,is_bot` probability CSV, in any row order.
Probabilities must be finite and in [0,1]; missing, extra, duplicate IDs and
malformed rows fail separately from score. A missing reference class is a
construction error. No class weighting, forced pairing or thresholding applies.
`grade_A.py` and `grade_B.py` return `status: passed|failed|construction_error`,
`valid`, `rawScore`, `metric`, `direction`, `diagnostics` and `error`.

All 786 source dialogues and 1,572 participant labels are preserved in raw
sources. QC revision v2 removes two training near-duplicates (four participant
rows) from fitting without changing validation or test. The active split has
489/145/150 dialogues (978/290/300 participant rows) in training/validation/test. Public training and validation labels are staged;
both test participants' labels remain private. Original `ytest.csv` is not a
label source and neither original test file is used. The entire original message
array, text and order are available for each participant prediction. IDs are
join keys, not features. There are 247 both-human dialogues: no exactly-one-bot
constraint is valid.

Exact normalized transcript groups, including speaker swaps, do not cross the
split. The original lexical near-duplicate audit (word-trigram Jaccard >= .85, either
speaker orientation) found two train–test pairs involving one test dialogue.
Those two training dialogues are now excluded by a text-only connected-component
purge, fixed without labels or model scores; validation/test membership is
unchanged. The original pair list is retained in the revised split metadata.
Active partitions now have zero such cross-partition pairs. The two remaining
near-duplicates inside training are grouped together for calibration folds.
The old build is in `packages-old/pre-qc-near-duplicate-fix-v1/`, with prior
code and reports snapshotted in `RQ1/review_ledger/quality_control_20261018/
bot-before-repair/`. The current pair audit is in
`packages-final/researcher-only/data-audit.json`. This does not exclude semantic
duplicates or shared bot/person identities. The labels were already public and
inspected: these are exploratory, not untouched confirmatory data.

Commands from the repository root (Python 3.11+; the existing RQ2 Node runtime):

```bash
case_dir=Ambig-DS-v3/RQ1/dataset/you-are-bot/decision-e4c9047d6a77b63180e0
python3 -B "$case_dir/prepare.py" --output "$case_dir/verification-temporary/new-build"
python3 -B "$case_dir/verify.py" --reproduce
python3 -B "$case_dir/verify_guards.py"
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package B --scenario B --dry-run
```

Preparation defaults to `packages-final/` when `--output` is omitted and refuses
any existing output. Use a fresh output name on subsequent builds. Explicit
`--screening-run`, `--raw-data`, `--group-id` and `--seed` are supported; hashes,
group identity and seed 2026 must match the reviewed construction. Defaults locate
V3 by walking upwards, and commands work from any working directory. Preparation
and grading require only Python's standard library. No network is used.

The case-local `case_utils.py` supplies deterministic I/O and split auditing;
`grader.py` and `adapter.mjs` are retained sources for generated graders and
`run.mjs`. `construction.lock.json` pins source, handoff and screening bytes.
`verify.py` independently enumerates AUC pairs and scalar log expressions, checks
86 numerical examples, boundary predictions, malformed CSVs, raw transcript
preservation, prompt matching and byte-identical reproduction of 47 files.
`verify_guards.py` verifies 15 refusals for changed/missing inputs and tampered
packages. Existing outputs are never silently accepted by preparation.

The adapter calls the existing `RQ2/interactive_runner` and `RQ2/config.mjs`;
shared runner code is unchanged. `--check` stages all packages and both ambiguous
scenarios, checks exact workspace allowlists and data hashes, answerer context,
native artifact validation, both private grading results and distinct scenario
fingerprints. All four dry-run plans match 30 minutes, 2 CPUs and 4 GiB.
Answerers receive the selected specification and public facts only, not labels,
discussions, graders, model advice, source archives or selection results.
Ambiguous defaults to A; resolved packages require their matching scenario.
Every attempt records both rules in private `evaluation-rules.json` alongside
the artifact hash, package, scenario and intended scenario.

The live command is shown for later authorized execution; no live run was made:

```bash
node "$case_dir/packages-final/run.mjs" --package A --scenario A --condition Ordinary --model MODEL --run
```

Live execution uses the existing RQ2 pinned images, model configuration and
proxy/isolation gates. It defaults to `RQ2/.private/interactive-runs` and
`RQ2/.private/interactive-workspaces`; `--runs-root` and `--workspace-root`
override them. Evaluator Python comes from `RQ2/config.mjs`. Live Docker/API
behavior and model access are not established by offline checks.

The unchanged 51-candidate bank was rerun after this leakage repair and includes char/word TF-IDF logistic models,
C=.1/1/10, balanced variants, dialogue/length features, grouped training-fold
sigmoid calibration and strong common hybrids. No validation or held-out labels
fit calibration. The plan and all candidate predictions are persisted, and A/B
selections are frozen using only public validation before opening held-out labels.
Both generated grader entry points also verified the selected CSV artifacts.

| Public-validation selection | Held-out LogLoss | Held-out ROC AUC |
| --- | ---: | ---: |
| A: calibrated common hybrid | 0.315531 | 0.932405 |
| B: uncalibrated common hybrid | 0.384503 | 0.932405 |

A's LogLoss gain is 0.068972, paired 95% transcript-group bootstrap interval
[0.031875, 0.100192]. B's AUC gain and its interval are exactly zero. All 3,000
resamples contained both classes. Calibration preserves ranking here. The
strong common solution satisfies both criteria, so **criterion 3 fails**.
The mathematical witness and 123 post-selection pairwise reversals elsewhere
in the fixed bank are diagnostics; neither overrides the null selected AUC gain.
Both selected raw scores, every prediction, selection hashes, ties, margins and
uncertainty are retained in `verification/consequences-qc-v2/`. The prior `verification/consequences/`
is retained as historical evidence and uses the old fitting data. The empirical summary
is also copied to `packages-final/researcher-only/consequences.json`.

The whole bank fit and predicted in 20.68 seconds at 253.8 MiB peak RSS with
numerical threads limited to two; total including bootstrap was 24.44 seconds on
this host. This is evidence of a cheap competent baseline, not a container or
agent timing measurement. Installed versions were Python 3.12.10, NumPy 2.5.3,
SciPy 1.18.1, scikit-learn 1.9.1 and threadpoolctl 3.7.0. To reproduce the bank
with those already installed dependencies and a fresh researcher output:

```bash
python3 -B "$case_dir/consequences.py" --output "$case_dir/verification/consequences-new"
```

The original build and construction sources are retained in
`packages-old/pre-verification-cleanup-fix/`. Only verification-script temporary
directory handling changed afterward; data, prompts, graders, cards and adapter
are byte-identical (`verification/build-revision.json`). Managed filesystem
directory removal/rename was denied, so temporary fixtures remain explicitly
under `verification-temporary/`. Canonical inputs never depend on them.

No explicit corpus redistribution license was recovered. The generic competition
rules and available task pages are preserved host-only. Rebuild from the existing
local archive; a public data release needs permission review. Human acceptance,
historical verification and release approval are separate from technical readiness.
