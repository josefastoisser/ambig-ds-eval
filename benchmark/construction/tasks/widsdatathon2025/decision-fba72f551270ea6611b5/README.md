This case is a **controlled omission** of the current WiDS 2025 Evaluation page's explicit female-ADHD row-weight rule. A assigns weight 2 to reference rows with both true ADHD_Outcome=1 and true Sex_F=1, and weight 1 otherwise. B assigns weight 1 to every row. It is a researcher intervention, not a verified historical ambiguity or a new independent clarification event.

Both rules compute **positive-class binary F1**, positive label 1, separately for ADHD_Outcome and Sex_F, then take their equal arithmetic mean. TP, FP and FN are sums of the selected rule's reference-row weights; F1 is 2TP/(2TP+FP+FN), or zero for a zero denominator. The same vector weights both targets. No class-support, macro or micro averaging changes between conditions. A wrong or missing submission is invalid with null scores, not numerical zero.

The complete deployed Kaggle formula could not be verified from the supplied assets. The current Evaluation page documents double female-ADHD weights and equal target averaging. A March 21 reply recommends binary F1, but its author role is unknown. March 24 participant code shares weights across targets but has lost syntax/values. The March 28 code image and Workshop 3 notebook are not supplied. **The common binary-F1 convention is therefore explicitly researcher selected and source grounded, not certified official.** Stage3's speculative class-support averaging was not copied. See `case-card.json`, `source-verification.json`, and the frozen Stage 1/2/3, manual-review and original evidence in `sources/`. Original quoted source text remains intact. Page retrieval on 17 October 2026 is not a historical publication date; the explicit omission is documented only in researcher metadata.

`packages-final/` is the canonical build. The main `prepare.py` reads the preserved screening evidence and raw ZIP, verifies file-byte hashes, canonical stage-state hashes, IDs and the construction lock, and generates the shared public tree, matched prompts, answerer cards, private graders and adapter. It runs `verify.py` automatically. Changed sources, code, group or seed require review. Existing outputs are refused. `data.py` is a local copied helper; `sources/reused-code-provenance.json` records its origin. No runtime dependency exists on the related class-averaging case, which is unchanged.

Only TRAIN_NEW is used: 1,213 unique participants, all 27 metadata fields and all 19,900 connectome features. `data.py` reads XLSX through standard ZIP/XML cached values and rejects formulas; no XLSX package or download is needed. The fixed participant-disjoint, joint-label-stratified split is 727 training, 243 public validation and 243 held-out participants, using seeds 2026/2027. It shares the established split with the related class-averaging case; these cases are not independent participant samples. Duplicate participant IDs and duplicate connectome vectors are rejected. Family IDs are absent and sites overlap, so this tests new participants at represented sites, not independent families or unseen sites.

Public CSVs retain original string participant IDs and numeric metadata/missing cells. Training and validation contain labels; test features contain no ADHD, sex, subgroup or scoring-weight columns. NPZ files contain only float32 connectomes and aligned participant IDs. The local adaptation retains all connectome columns without label-based feature selection, restricts submissions to literal hard 0/1, evaluates all local held-out rows, and preserves IDs as strings despite contradictory source prose calling them integers. Keep participant data local: source rules restrict redistribution; this recipe does not authorize publishing raw or generated data.

`COMMON` in `prepare.py` supplies the identical ambiguous prompt and public DATA.md. A/B append only their row-weight rule. The explicit 2× answer, source discussions, evaluator/notebook material and alternate prompts are absent from every ambiguous public context. The RQ2 answerer receives the selected private card and public facts only. It has no private labels, split membership, model advice or results. Ambiguous defaults to A; `--scenario B` selects B. Resolved A/B reject mismatched scenarios.

The adapter imports only this V3 tree's RQ2 harness and resolves Python through `RQ2/config.mjs`. Package/scenario are recorded separately and fingerprinted. Every artifact is validated and scored under both rules; complete results, intended scenario, package and artifact hash are saved privately in `evaluation-rules.json`. `--check` stages all four combinations, audits exact public inventories and answerer contexts, verifies fingerprints, and exercises valid/invalid native submission and dual-score behavior. The runtime fixes 30 minutes and inherits the runner's 2-CPU/4-GiB isolation limits. No agent experiments were launched.

The frozen `candidate-protocol.json` and `candidates.py` provide 24 fitted configurations: uniform and 2× training weights for metadata/full-connectome logistic models, class-balanced alternatives, metadata histogram boosting and metadata/full-feature ExtraTrees. Four matching-weight probability blends and three constant baselines are retained. For every target separately, the bank permits any of these 31 probability outputs at 33 global thresholds from .1 through .9, including .5: 1,023 policies per target and 1,046,529 joint candidates. Both rules search exactly the same bank. Strong common models and different-model-per-target combinations remain eligible; no common winner is removed to create a reversal.

All imputation, categorical encoding and scaling fit training data only. Quantitative scaling is shared across all models; connectomes are standardized from training only. Training row weights use training true labels only. Inference uses features, trained parameters and one global threshold per target; it never uses held-out true subgroup membership. Public validation independently selects the model and threshold for each rule/target. This is equivalent to maximizing the equal two-target mean. Ties use lexical model name then ascending threshold. No refit or held-out tuning occurs. All probability arrays and choices are saved and hashed before the prediction/selection code opens private answers. The study reports every joint candidate score, both held-out own-rule gains, null/negative results, fixed-.5 common alternatives and conditional paired participant bootstrap intervals. `finalize.py` checks frozen probabilities, independently recomputes public-validation choices, reconstructs selected predictions without held-out labels, and verifies both grader scores without fitting models. `requirements.txt` records the installed library versions.

`bounded_sweep.py` provides a 30-minute wall and sampled 4-GiB process-RSS watchdog and two-thread limits. Host watchdog measurements are not hard Docker resource verification.

From the repository root, use an existing Python environment with NumPy, pandas, SciPy, scikit-learn and threadpoolctl. No packages were installed for this task:

```bash
case_dir="$PWD/Ambig-DS-v3/RQ1/dataset/widsdatathon2025/decision-fba72f551270ea6611b5"

# Canonical preparation on a fresh checkout; refuses existing output.
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 \
  python3 "$case_dir/prepare.py" \
  --screening-run "$PWD/Ambig-DS-v3/RQ1/results/community-2025-new-after-first-748-20261017T094245Z-final-catchup" \
  --raw-data "$PWD/Ambig-DS-v3/downloads/widsdatathon2025" \
  --group-id decision-fba72f551270ea6611b5 --seed 2026 \
  --output "$case_dir/packages-final"

# Checks and deterministic reconstruction in a fresh temporary directory.
PYTHONDONTWRITEBYTECODE=1 python3 "$case_dir/verify.py" --rebuild
node "$case_dir/packages-final/run.mjs" --check

# Modest local baseline study only; use a fresh output for reproduction.
PYTHONDONTWRITEBYTECODE=1 python3 "$case_dir/bounded_sweep.py" \
  --output "$case_dir/temporary-builds/consequence-reproduction-1"
python3 "$case_dir/finalize.py" \
  --study "$case_dir/temporary-builds/consequence-reproduction-1"

# No-model-call run-plan inspection.
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$case_dir/packages-final/run.mjs" --package A --dry-run
node "$case_dir/packages-final/run.mjs" --package B --dry-run
node "$case_dir/packages-final/run.mjs" --package ambig --scenario B --dry-run

# Future live execution only; not executed during preparation.
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A \
  --condition Ordinary --model MODEL --run
```

The raw archive and all required TRAIN_NEW assets are present. Original evaluator/code-image/workshop assets, historical revisions and official test references remain unavailable. No downloads were performed. Optional acquisition commands and their authority limitations are listed in `MISSING_ASSETS.md`; acquisition is separate from preparation. `STATUS.md` records actual results and readiness after verification. Full raw data and prior case outputs remain unchanged.
