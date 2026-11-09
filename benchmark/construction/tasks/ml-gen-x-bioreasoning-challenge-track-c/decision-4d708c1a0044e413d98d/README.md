# BioReasoning: bounded coverage reconstruction

Prepared and offline runner-checked on 18 October 2026. **This remains a bounded
coverage diagnostic, not an accepted main adaptation case or an agent-ready
biological benchmark.** The two-way consequence gate fails, and a competent
biological baseline has not been established. Independent human review and
data-release permission review remain pending. No downloads, downloaded weights,
API calls or paid agent runs were used.

`packages-final/` is the canonical build, with one shared `public/` tree, matched
`ambig/`, `A/`, `B/`, two private graders and answerer cards, researcher metadata
and the existing-runner adapter. Current readiness is recorded in
`verification/readiness.json`. The original `PREPARATION.md`, specification and
split files remain unchanged handoff inputs; their original status fields do not
describe the completed build.

The July 19 question in thread 727502 explicitly contrasts aligned biological
splits with sampling across them. Reply 3500846 describes disjoint axes and links
an image; its text does not recover the public/private biological masks. The
image was unavailable locally and was not downloaded or inspected. Thread 728199
explains how one CSV supplies both leaderboards, without resolving biological
composition. The later submission-validation discussion concerns compliance,
not a recovered scoring-mask change. Historical page versions remain unknown.

**A and B are researcher proposals; `A_authority.established=false`.** The
supplied later handoff makes the case operational by substituting one aligned
cohort versus the full two-cohort pool. This deliberately replaces the earlier
Stage 3 complementary public/private mask family with a smaller coverage
comparison. It does not recover Kaggle masks, reproduce their row counts or
establish broad biological generalization.

| Condition | Validation selection | Final scored population | Rows required in output |
| --- | --- | --- | ---: |
| A | V2 = C2, 122 rows | T2 = C4, 109 rows | 201 |
| B | V1+V2 = C1+C2, pooled 230 rows | T1+T2 = C3+C4, pooled 201 rows | 201 |
| ambig | Coverage omitted | Coverage omitted; scenario A default | 201 |

The documented **common formula** is unchanged in every condition:

- DE AUROC: positive reference is `label != none`, score is `p_up+p_down`.
- DIR AUROC: retain non-none rows, positive reference is `label == up`, score
  is `p_up/(p_up+p_down)`. Replace a zero denominator with **1**, giving score 0.
- Final score is the mean of the two components; maximize. Exact ties receive
  half credit. B pools rows before AUROC; it is not a mean of cohort AUROCs.

The retained repository implementations, `kaggle_metric.py` and
`kaggle_metric_track_c.py`, establish that formula and corner convention, not
the scoring populations. The local source repository commit is
`0d4424ea24836f56a5db2edb415483c8260b25b1`. Source snapshots, URLs, dates,
coverage limits, research choices and access notes are frozen in `sources/`.

All submissions use UTF-8 `id,prediction_up,prediction_down`, exactly one row per
C3/C4 test ID in any order. Probabilities must be finite and in [0,1], with
sum <=1. Missing, extra or duplicate IDs and malformed rows invalidate both
rules. Invalid predictions in A-unscored C3 still fail A. Undefined reference
class support is a construction error, including a deficient unscored reference
cohort. Graders return `status: passed|failed|construction_error`, `valid`,
`rawScore`, `metric`, `direction`, `diagnostics` and `error`. Diagnostics include
both components and each test cohort's score.

The source ZIP contains 7,705 labeled training rows. The frozen algorithm hashes
`2026:axis:identifier` modulo eight: buckets 0..3 form train, then V1/V2/T1/T2.
Only rows whose two axes map to the same cohort are retained. Membership was
neither optimized for class counts nor changed after model results.

| Frozen cohort | Public identifier | Rows | Genes | Perturbations |
| --- | --- | ---: | ---: | ---: |
| train | C0 | 2,225 | 591 | 211 |
| V1 | C1 | 108 | 60 | 41 |
| V2 | C2 | 122 | 62 | 45 |
| T1 | C3 | 92 | 58 | 34 |
| T2 | C4 | 109 | 51 | 42 |

All five contain up/down/none labels. The 5,049 cross-cohort rows remain
host-only and unused for fitting. Public files contain train labels and V1/V2
validation labels; test labels remain private. Original unlabeled test files,
source ZIP, full original training CSV, debates and private metadata are never
staged. No labels or external functional annotations were fabricated.

Perturbation identities do not overlap across cohorts on their axis, and target
gene identities do not overlap on their axis. The two hashes are axis-specific,
so a few symbols occur across cohorts in different roles. The complete cross-role
overlap is reported in `packages-final/researcher-only/data-audit.json`; this is
not union-of-roles identity isolation. Cohort names are neutral public population
keys, not predictive features. Hash cohorts are not demonstrated functional cell
types, deployment populations or biological difficulty levels.

The task predicts observed expression-response labels. It does not adjudicate
the unrelated CRISPRi-versus-knockout wording conflict. Original Track C LLM
fine-tuning, inference restrictions, model/backbone limits, reasoning/token
metadata and ZIP submission requirements are explicitly omitted in this local CPU
reconstruction. These packages are not competition-compliant Track C submissions.

From the repository root, using Python 3.11+ and the existing RQ2 Node runtime:

```bash
case_dir=Ambig-DS-v3/RQ1/dataset/ml-gen-x-bioreasoning-challenge-track-c/decision-4d708c1a0044e413d98d
python3 -B "$case_dir/prepare.py" --output "$case_dir/verification-temporary/new-build"
python3 -B "$case_dir/verify.py" --reproduce --source-crosscheck
python3 -B "$case_dir/verify_guards.py"
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package B --scenario B --dry-run
```

Without `--output`, preparation targets `packages-final/`. It refuses any existing
output; choose a fresh output path when rebuilding. `--screening-run`,
`--raw-data`, `--source-repo`, `--group-id` and `--seed` are supported. The group,
seed 2026, source bytes and cohort memberships must match the frozen construction.
Root discovery is portable within V3; both complete preparation and four runner
dry runs were also verified from `/private/tmp`.

Preparation and grading use only Python's standard library. `case_utils.py`
provides deterministic I/O and cohort auditing; `grader.py` and `adapter.mjs`
generate all grading code and `run.mjs`. `construction.lock.json` pins the
construction and active screening records. Rebuilding does not depend on a
previous output. Ordinary prompts differ only in the intended coverage clause;
the AUROC formula and every public asset are common.

Verification passed: 46 generated files reproduce byte-for-byte, 101 independent
pair-enumeration examples and another 101 weighted examples agree, 80 further
examples agree with both retained source evaluators, 15 refusal/guard checks
pass, and malformed submissions are rejected identically. The sample constant
scores .5, the reference boundary examples score 1 and 0, zero probabilities
score .5, and the zero-denominator convention is checked explicitly. A separate
arithmetic coverage witness is retained as mathematical evidence only.

The adapter imports the existing `RQ2/interactive_runner` modules and uses
`RQ2/config.mjs` for evaluator Python. Shared runner code is unchanged. Offline
`--check` passes for all three packages and both ambiguous scenarios, including
exact workspace allowlists, common staged data hashes, safe answerer references,
distinct fingerprints, native artifact validation and dual private grading.
Answerers receive the selected coverage rule, common metric and public facts;
they receive no private labels, source debate, grader code or modeling advice.
Resolved packages require their matching scenario. Each native attempt writes
both results, artifact hash, package and intended scenario to private
`evaluation-rules.json`.

For later authorized live execution, the command is:

```bash
node "$case_dir/packages-final/run.mjs" --package A --scenario A --condition Ordinary --model MODEL --run
```

No live run was launched. Existing RQ2 pinned-image, credential, proxy, isolation,
recording, question and export gates apply. Runs default to
`RQ2/.private/interactive-runs` and `RQ2/.private/interactive-workspaces`, with
`--runs-root` and `--workspace-root` overrides. All four dry-run plans have the
same 30-minute, 2-CPU, 4-GiB budget. Offline checks do not establish live Docker
or model/API access.

The fixed candidate bank contains 39 cheap solutions: gene/perturbation character
features, additive and hashed interactions, symbol descriptors, regularized
multiclass logistic models (C=.1/1/10, unweighted/balanced), ExtraTrees, cosine
neighbors, priors and a common hybrid. All models fit C0 only. The plan, complete
prediction bank and validation selections were saved before test scoring. No test
result selected or changed a candidate. Saved repository outputs contain 1,813
original test IDs per file and zero IDs from this reconstruction, so no compatible
mechanistic predictions were available. Symbol features are not verified pathways.

Both A and B selected **the same 5-neighbor model** using their prescribed public
validation populations. Its held-out results are:

| Population | DE AUROC | DIR AUROC | Mean |
| --- | ---: | ---: | ---: |
| T1 / C3, diagnostic | .456020 | .564103 | .510061 |
| T2 / C4, rule A | .498620 | .434375 | .466497 |
| T1+T2 pooled, rule B | .487799 | .494891 | .491345 |

**A gain = 0 and B gain = 0.** Paired two-axis cluster bootstrap intervals are
[0,0] for both differences. Of 3,000 gene/perturbation pigeonhole resamples,
2,996 supported the component classes and four were skipped. The resampling
conditions on these two cohorts and fixed selections; it does not estimate
between-population generalization. Individual cohort scores, all components,
both raw rule scores, margins, ties and uncertainty are retained. The 65
post-selection pairwise reversals elsewhere in the bank do not override the
null selected gains. **Criterion 3 fails.**

The full bank fit, predicted and selected in 9.68 seconds at 236.1 MiB peak RSS
with two numerical threads; total including bootstrap was 13.16 seconds on this
host. This demonstrates manageable runtime, not biological competence. The
selected model is near chance and does not establish a credible biological
baseline, so scientific agent-readiness remains false. All 39 saved test CSVs
were independently validated and dual-scored with the generated grader source.

To repeat the fixed bank using already installed dependencies and a fresh output:

```bash
python3 -B "$case_dir/consequences.py" --output "$case_dir/verification/consequences-new"
```

Observed versions: Python 3.12.10, NumPy 2.5.3, SciPy 1.18.1, scikit-learn 1.9.1,
pandas 3.0.6 (source-evaluator cross-check only), threadpoolctl 3.7.0. No packages
were installed. `verification/consequences/` retains the frozen plan, selections,
all predictions and results. The result summary is also copied to
`packages-final/researcher-only/consequences.json`. Temporary builds and guard
fixtures remain under `verification-temporary/`; canonical construction does not
depend on them. An initial reversed-score test fixture was corrected before the
canonical build; the common grader implementation was unchanged.

These are exploratory results on already public/inspected source labels.
Independent human acceptance, a credible biological baseline and permitted release
remain unresolved. Source competition rules restrict sharing data outside
participation, and no general redistribution permission was established. Rebuild
from the existing local archive; do not infer public-release rights from a public
source repository. This work does not promote the bounded reconstruction into a
historically verified Kaggle rule or a broad biological evaluation.
