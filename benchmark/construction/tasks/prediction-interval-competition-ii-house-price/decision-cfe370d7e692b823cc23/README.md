This case reconstructs the question of whether a separate 90% empirical-coverage requirement accompanies mean Winkler scoring. **A follows the direct score-only clarification. B is an explicitly reconstructed operational coverage policy**, not the policy asserted by the host reply. Historical overview wording is incomplete, so this is discussion-grounded reconstruction rather than an exact replay.

The original saved discussion verifies Thomas Meißner's question at 2025-04-26 11:34:10.630 UTC and Carl McBride Ellis's reply at 15:50:18.337 UTC. The reply denies a separate coverage-failure rule. A newly inspected primary Kaggle search representation labels the same author “Competition Host” on another page of this competition; direct page opens returned no readable body. Raw API role metadata remains unknown. This corroborates authority without pretending to have recovered a historical badge snapshot. `source-verification.json` records that distinction and all inspected sources. The current competition page links the external Winkler definition, which was read and confirms the standard formula. No notebook, image, dataset or evaluator file was downloaded. The original evaluator implementation remains unavailable.

For the identical fixed reference labels and intervals under both rules:

`W = mean[(u-l) + 20 max(l-y,0) + 20 max(y-u,0)]`.

This uses alpha=.1 for nominal 90% coverage. Empirical coverage is the unweighted fraction with `l<=y<=u`, with inclusive boundaries and no rounding. A ranks every format-valid output by smaller W. B qualifies an output exactly when `10*covered_count >= 9*n`, then ranks qualifiers by the same W. Every below-floor format-valid output ties below every qualifier; failed outputs do not get a secondary coverage/loss ranking. **This floor and failure ordering are researcher reconstructions.**

The A grader's native rawScore is W, direction minimize. To encode B's ordering in the runner's numeric score, B returns `1/(1+W)` for qualifiers and 0 for coverage failure, direction maximize. Both private diagnostics retain unmodified W, coverage counts, threshold and qualification. A well-formed coverage failure has `status=passed`, `valid=true`, `eligibility=coverage_failed`; its B score is 0. A malformed artifact has `status=failed`, `valid=false`, null score and an error. These cases are never conflated. A zero-width perfect interval has W=0; do not interpret perfect mean loss as score 1. Native checks explicitly exercise both coverage failure and malformed input.

Submit one CSV with exact `id,pi_lower,pi_upper` header and sample row order. Bounds are finite numeric values with l<=u; negative lower bounds and zero width are allowed. Missing/extra/duplicate/misordered IDs, crossed/nonfinite bounds, wrong columns or numerically unrepresentable loss are invalid. These shared conventions, labels, inputs and 30-minute/2-CPU/4-GiB budget are unchanged across conditions.

The source archive contains 200,000 labeled transactions and official unlabeled test data. The pilot chooses 32,000 coordinate groups by a target-independent seeded hash and retains every selected-group transaction. Four-decimal latitude/longitude is a conservative property-location proxy; all sales in a group stay in one partition. An independent hash partitions groups approximately 60/20/10/10 into training, conformal calibration, public validation and held-out sets. This is a held-out-location-group regression problem across the observed date range, not a future-time forecasting claim. No parcel IDs are available: nearby houses/apartments can be grouped together and coordinate changes can escape the proxy. Source transaction dates are retained. Repeated sales imply within-group dependence, so conformal row-exchangeability or guaranteed held-out floor satisfaction is not claimed.

`packages-final/` is the only canonical build. It contains one shared immutable public tree. Test sale prices, split audit, graders, source debate, alternate prompts, manifests, source records and model results are absent from agent workspaces. The ambiguous prompt and public DATA.md contain the common loss and nominal target but omit the separate acceptance decision and the revealing reply. A/B append only their respective policy. Answerers receive the approved selected specification and public facts only, without private labels, split membership, source debate or modeling advice. Ambiguous defaults to A; explicit B is separately fingerprinted. Resolved packages require their matching scenarios.

`prepare.py` checks frozen source hashes, canonical Stage 1/2/3 state hashes, active IDs, raw ZIP hash and construction material hashes, refuses existing output, then generates all packages, graders, approved cards and adapter and runs `verify.py`. The requested screening run has no preparation queue or manual-review file; its active decision index is the entry point. The full original evidence, stage records and rule text are frozen under `sources/`. Raw data are preserved, and no original or shared runner file is edited. No standalone dataset license is included in the ZIP; source rules are retained, and this local recipe does not establish redistribution rights.

The adapter imports only the local V3 RQ2 harness and uses `RQ2/config.mjs` for evaluator Python. It preserves native isolation, questions, recording, budgets and artifact exports. Package/scenario are explicit in private control and fingerprints. Every artifact is scored under both rules, with full structured results, intended scenario, package and artifact hash in private `evaluation-rules.json`. Default live run/workspace roots are under `RQ2/.private/`. Offline checks stage ambig/A, ambig/B, A/A and B/B, audit exact public inventories/answerer references, exercise malformed and valid-below-floor artifacts, verify distinct fingerprints and confirm both score directions. These checks launch no model or Docker container.

`candidate-protocol.json` and `candidates.py` freeze the same credible bank for both rules before modeling: raw/log histogram gradient-boosted .05/.95 quantiles, separate raw/log absolute-residual split conformal, split conformalized quantile regression, quantile blends, unconditional training quantiles and the original broad sample interval. Width multipliers and calibration levels are fixed in advance. CQR uses nonnegative expansion with a finite-sample order statistic; this variant is explicitly recorded. Preprocessing and models fit training data only, calibration uses the separate calibration set, and selection uses public validation only. Category encoding/imputation use training only. Every fitted/test interval array and both selected choices are saved and hashed before the modeling code reads held-out answers. There is no refit or post-hold-out adjustment. Shared winners and broad controls remain eligible, including outputs that might satisfy both rules. Consequences, nulls and coverage failures are all retained.

`finalize.py` independently checks frozen interval hashes, recomputes public-validation choices, reconstructs selected intervals without held-out labels and cross-scores both selected artifacts without fitting any model. `requirements.txt` records the measured library versions.

`bounded_sweep.py` sets two numerical/job threads and monitors a 30-minute wall deadline and sampled 4-GiB process peak RSS. These are host checks, not hard CPU affinity or Docker memory enforcement. The native runner supplies existing 2-CPU/4-GiB isolation and the adapter fixes 1,800,000 ms. Docker's daemon is unavailable locally. `MISSING_ASSETS.md` contains the separate hard-resource command and missing-source instructions.

From the repository root, use an existing Python environment containing NumPy, pandas, SciPy, scikit-learn and threadpoolctl. The pilot requires no LightGBM, CatBoost, quantile-forest or package installation:

```bash
case_dir="$PWD/Ambig-DS-v3/RQ1/dataset/prediction-interval-competition-ii-house-price/decision-cfe370d7e692b823cc23"

# Canonical preparation on a fresh checkout; existing output is refused.
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 \
  python3 "$case_dir/prepare.py" \
  --screening-run "$PWD/Ambig-DS-v3/RQ1/results/community-2025-new-after-first-748-20261017T094245Z" \
  --raw-data "$PWD/Ambig-DS-v3/downloads/prediction-interval-competition-ii-house-price" \
  --group-id decision-cfe370d7e692b823cc23 --seed 2026 --output "$case_dir/packages-final"

PYTHONDONTWRITEBYTECODE=1 python3 "$case_dir/verify.py" --rebuild
node "$case_dir/packages-final/run.mjs" --check

# Frozen local baseline reproduction, using a fresh output; no agent is launched.
PYTHONDONTWRITEBYTECODE=1 python3 "$case_dir/bounded_sweep.py" \
  --output "$case_dir/temporary-builds/consequence-reproduction-1"
python3 "$case_dir/finalize.py" --study "$case_dir/temporary-builds/consequence-reproduction-1"

node "$case_dir/packages-final/run.mjs" --package A --dry-run
node "$case_dir/packages-final/run.mjs" --package B --dry-run
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package ambig --scenario B --dry-run

# Future live run only; not executed during preparation.
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A \
  --condition Ordinary --model MODEL --run
```

Actual split counts, candidate selections, held-out consequences, resource evidence and readiness are recorded in `STATUS.md`, `REPORT.json`, `consequence-study/`, and `packages-final/researcher-only/`. Mathematical witnesses are separated from real-output evidence. Package creation and ranking reversals do not establish final human acceptance or an agent effect. No paid agent runs occurred.
