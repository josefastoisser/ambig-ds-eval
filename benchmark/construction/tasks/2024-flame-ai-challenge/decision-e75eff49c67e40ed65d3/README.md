# FLAME AI 2024 — decision-e75eff49c67e40ed65d3

Prepared and offline runner-checked. The consequence study is complete and exploratory; **criterion-3 admission and human review remain pending**. No screening pipeline, Docker experiment or external model call was run. See `packages-final/researcher-only/STATUS.json` for machine-readable status.

This is a **researcher intervention**, not a recovered historical ambiguity. The original group asked whether supplemental metrics affected prizes. The saved evaluation page names MSE, and Jen Zen Ho's 10 October 2024 reply confirms MSE-only prizes and supplemental publication metrics. Scenario A preserves that documented objective; B deliberately promotes SSIM to the sole primary objective on exactly the same arrays. The designed ambiguous prompt omits the answer-bearing metric policy. Original task pages, discussion, prize text and alternate prompts are host-only. They are not supplied through another public file. The proposed downstream priorities are pixel occupancy accuracy under A and local spatial fire-front structure under B; neither constitutes a validated operational wildfire-management requirement.

`case-card.json` records sources, dates, authority, adaptations and limitations. The full ranked record, Stage 3 assessment, evidence bundle, relevant Stage 1/active Stage 2 records, and normalized/raw original threads are preserved under `sources/`. Source files are pinned by `source-lock.json`; all raw inputs, including the original ZIP and format example, are pinned by `raw-lock.json`. Original downloads remain untouched.

The saved task evaluation text and replies establish A. The current [workshop organizing committee](https://flame-ai-workshop.github.io/organizers.html) corroborates the reply authors' organizer status, which the earlier review could not establish. This does not recover overwritten historical page versions. B's motivation is source-named SSIM; its full numerical definition is our design, fixed in `frozen-spec.json` before candidate experiments. The later publication helper's prediction-dependent data range is **not** used.

| Rule | Raw score and direction | Frozen conventions |
|---|---|---|
| A | Pixel MSE; minimize | Average squared pixel error, then 20 frames, then cases equally |
| B | Spatial SSIM; maximize | data_range=1; uniform 7×7 spatial windows; population variance/covariance; C1=0.01², C2=0.03²; valid centers x=3…109, y=3…28; mean windows → frames → cases |

SSIM per window is `((2*mu_x*mu_y+C1)*(2*cov_xy+C2))/((mu_x^2+mu_y^2+C1)*(var_x+var_y+C2))`, where moments divide by 49. All-background pairs score 1. Negative scores are retained. Both rules use five input frames, exactly 20 future xi frames, the original 113×32 grid and the same references. No temporal SSIM, evaluation clipping, thresholding, resizing or horizon changes occur. Finite real predictions are accepted without an enforced [0,1] bound; numerically unscorable/overflowing submissions fail validity rather than receiving a fabricated score. Fixed-range global PSNR is not an alternative, because it preserves MSE ordering.

The contemporary first-place solution's original loader reads float32 and reshapes in C order `(Nt,113,32)`. An independent competition implementation explicitly uses little-endian `<f4` with the same layout. The recovered code, provenance and web extraction are saved in `sources/loader-and-authority-web.json`; `verify.py` compares the actual arrays to the contemporary expression and independently reads binary offsets `4*((t*113+x)*32+y)`. Byte counts are only an additional check. **The organizer's exact Starter_Notebook/generate_submission version was not recovered**; no claim is made that it was inspected. The layout is source-corroborated, rather than guessed from byte counts. The original loader reference is [the first-place notebook](https://github.com/ajayasai/2024-Flame-AI-Challenge---Kaggle/blob/main/Training/ResidualCNN_1T/2024%20FLAME%20AI%20ResidualCNN%201T.ipynb), with [independent code](https://github.com/lizhuoq/FLAME_AI) corroboration.

IDs remain six-digit strings. Numeric ID 16525 maps to `016525` and `xi_id016525.dat`; test numeric ID 98830 maps to `098830`. CSV and filename IDs are compared numerically without losing the original filename. Window IDs append `_t000`, etc. Output columns flatten `(20,113,32)` in C order: `k=t*3616+x*32+y`.

`linear_model.csv` is a format example only. The [2 October 2024 bug thread](https://www.kaggle.com/competitions/2024-flame-ai-challenge/discussion/537245) reports zero first-step predictions and a loop-start correction from `range(self.n_predictions)` to `range(1,self.n_predictions)`. That notebook revision could not be inspected, so no complete causal reconstruction is claimed. Direct inspection of the downloaded 27-row file finds **nonzero first frames** (32 nonzero values in each of the first three rows), consistent with a different/corrected artifact. It is never treated as truth or used in the candidate bank. See `sources/linear-example-audit.json` for all rows.

The nine labeled simulations are split before windows, using `default_rng(2026).permutation` on sorted IDs. Training: `016525,220212,868570,930086`; public validation: `661713,808631`; private held-out: `633229,875935,804025`. Each simulation supplies six nonoverlapping 25-frame blocks starting at 0,25,50,75,100,125: five observed inputs followed by 20 xi references. That gives 24 train, 12 validation and 18 held-out forecast cases, but only 4/2/3 simulation units. Full training simulations permit additional within-training windows. Complete validation/test fields are absent from public data; their input arrays contain only five observed frames. Official test future labels are unavailable and no official test score is reported. Xi remains the instantaneous fire-line indicator, not temperature or accumulated burned area.

The seeded split happens to hold out all three `u=2` simulations, at slopes 0,5,10; training and validation use `u=4,6`. Thus the study evaluates a previously unseen wind regime, not a representative sample of all conditions. The split was not revised after observing candidate results. Bootstrap/t intervals across three simulations are fragile, and no pixels, frames or windows are counted as independent replicates.

`prepare.py` builds into a fresh directory and refuses existing output. It checks saved group/evidence identities and file hashes, creates one shared public asset tree without symlinks, matched prompts/manifests, separate A/B grading entry points, answerer cards and `run.mjs`. The only resolved-prompt additions are their respective objective rules. The answerer receives the selected specification and public task facts; no labels, source debate, grader, split membership, performance results or modeling advice enters its approved context. The adapter reuses local RQ2 isolation, question recording, artifact export and budgets. Ambiguous defaults to A; `--scenario B` selects B's card and a distinct fingerprint. Resolved packages require matching scenarios. Every artifact gets both raw-rule results in the private `evaluation-rules.json`, including invalidity/null scores. A minimizes and B maximizes; scores are never subtracted across metrics.

From the repository root, using Python with NumPy and SciPy and Node ≥24.14:

```bash
case_dir=Ambig-DS-v3/RQ1/dataset/2024-flame-ai-challenge/decision-e75eff49c67e40ed65d3
PYTHONDONTWRITEBYTECODE=1 python3 "$case_dir/prepare.py" \
  --screening-run Ambig-DS-v3/RQ1/reports/community-2024-quality-rereview-20261021T105415Z/shard_3 \
  --group-id decision-e75eff49c67e40ed65d3 \
  --raw-data Ambig-DS-v3/downloads/2024-flame-ai-challenge \
  --output "$case_dir/temporary/rebuild-new" --seed 2026
PYTHONDONTWRITEBYTECODE=1 python3 "$case_dir/verify.py" \
  --root "$case_dir/packages-final" \
  --raw-data Ambig-DS-v3/downloads/2024-flame-ai-challenge
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --dry-run --package ambig --scenario A
node "$case_dir/packages-final/run.mjs" --dry-run --package A --scenario A
node "$case_dir/packages-final/run.mjs" --dry-run --package B --scenario B
```

Use another fresh output name if `rebuild-new` exists. `requirements.txt` records the preparation environment's exact numeric-library versions; `BUILD.json` records Python/NumPy/SciPy versions and hashes. The adapter resolves RQ2 by walking up to the V3 root and uses `RQ2/config.mjs` for evaluator Python, without sibling-checkout imports. Future authorized live execution uses the same adapter with `--run --package A --scenario A --model MODEL` (or the matching B/ambiguous selection), after normal RQ2 image/model preflight. It defaults to `RQ2/.private/interactive-runs` and `interactive-workspaces`, with `--runs-root` and `--workspace-root` overrides. All packages use 30 minutes, 2 CPUs and 4 GiB. No live call was made here.

`verify.py` independently evaluates centered 7×7 patches rather than reusing the grader's uniform filter. Maximum discrepancy on random arrays is 1.09e-15. Checks cover constants, population moments, valid borders, negative SSIM, temporal independence, perfect MSE=0/SSIM=1, all-background pairs, no clipping, frame/case aggregation, IDs/shape, wrong headers, missing rows, duplicate IDs, NaN/infinity, and private reference reconstruction from actual raw files. `audit_case.py` also verifies original raw quote payloads, intentional disposable evidence-mutation rejection, fresh-build equality and all four selected CSV artifacts against both graders and an independent SSIM calculation. The runner check stages all four package/scenario combinations, compares every public hash, audits workspace leakage and answerer references, distinguishes fingerprints, and exercises valid/invalid submissions and dual-score sidecars. It does not test generated answerer prose or live Docker execution.

`baselines.py` and `consequences.py` define a pre-frozen bank of **46 shared candidates**: all-background, persistence, pixel extrapolation, global/local transport, train-fitted speed transport, learned local ridge autoregression, ensembles, explicit smoothing/uncertainty, calibration powers, thresholding and Otsu/dilation masking. Learned coefficients use training simulations only. Covariates in ridge rollouts are persisted from observed inputs; true future wind/temperature are never read. These are credible modest CPU baselines, not a reproduction of neural prize winners. Validation chose separately under A/B, plus a rank-sum shared compromise. No refitting occurred after selection. The validation bank and selected prediction arrays, model coefficients, CSVs, code hashes, split and selection locks are retained in `consequence-study/`.

| Validation-selected forecast | Validation MSE ↓ | Validation SSIM ↑ | Held-out MSE ↓ | Held-out SSIM ↑ |
|---|---:|---:|---:|---:|
| A: ensemble + uncertainty 0.3 | 0.014838 | 0.825702 | 0.014018 | 0.883596 |
| B: global advection + square-root calibration | 0.021374 | 0.916660 | 0.016617 | 0.934077 |
| Shared: global advection + uncertainty 0.3 | 0.015225 | 0.906898 | 0.013074 | 0.918647 |
| All background | 0.023847 | 0.900831 | 0.025038 | 0.901455 |

Only these validation-selected choices and the predeclared background control were scored on held-out references. Their forecasts were saved and hashed before the consequence script read held-out labels. Offline runner preflight had earlier graded the all-zero control and the perfect reference for infrastructure checks; those were not candidate tuning results. No losing bank candidate was screened on held-out performance.

The A/B selected pair shows both intended gains: MSE improvement **0.00259882** for A (simulation-level t 95% interval [0.00125989,0.00393775]) and SSIM improvement **0.05048090** for B ([0.03309946,0.06786233]). Each gain is positive on all three simulations and exceeds the predeclared practical thresholds 0.0001 MSE and 0.001 SSIM. Exact cluster-bootstrap percentile intervals and per-simulation deltas are in `consequences.json`; the exact one-sided sign-flip p-value is **0.125 for each**, so this is not robust significance evidence. The shared candidate dominates A's choice on both held-out averages, exposing imperfect selection generalization. Moreover, a forecast that misses all fire has SSIM 0.90145 because empty windows dominate these sparse fronts. We retain these findings and do not claim criterion-3 admission, final acceptance, or operational utility. The synthetic stripe example in metric checks is a mathematical same-preference example, not an empirical reversal or admission witness.

Reproduce consequences into a **fresh** study folder, preserving the original study:

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 \
  python3 "$case_dir/consequences.py" --phase freeze --output "$case_dir/temporary/consequence-reproduction"
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 \
  python3 "$case_dir/consequences.py" --phase validation --output "$case_dir/temporary/consequence-reproduction"
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 \
  python3 "$case_dir/consequences.py" --phase heldout --output "$case_dir/temporary/consequence-reproduction"
```

Freeze, validation selection and held-out scoring are separate phases with checked locks. The original local validation phase took about 5.3 seconds and held-out computation about 1.3 seconds before CSV export; these timings do not imply neural-model readiness. Reproduction is for checking determinism, not selecting a new split or tuning against held-out outcomes.

`packages-final/researcher-only/` separates `checks.json`, `preparation-audit.json`, `reproducibility.json`, `runner-checks.json`, `consequences.json`, and `consequence-review.json`. `temporary/rebuild-corrected/` is the clean deterministic rebuild used for byte comparisons. `temporary/precheck-evidence/` preserves the original adapter/build from a failed optional staging-cleanup attempt; `build-repair.json` records its pre-experiment correction. The public data, graders and prompts were unchanged by that repair. Native check workspaces/sidecars are retained under `researcher-only/runner-checks/`.

Rebuild requires the obtainable Kaggle competition download, with its access/terms requirements satisfied. The task rules allow offline work; this local preparation asserts no unrestricted raw-data redistribution license. Human review is still needed for the designed SSIM priority, scientific acceptance and any intended public release. No source, model exposure or null/negative limitation has been hidden.
