# House-price intervals: scoring time population

Prepared, offline runner-checked and consequence-measured using the unchanged local handoff. This exploratory pilot is **not main-set accepted or independently human-reviewed**. No downloads, new LLM calls or paid agent runs were made. Current readiness is in `packages-final/researcher-only/STATUS.json`; the case card is a build-time snapshot.

`packages-final/{ambig,A,B}` share all inputs, labels, interval output coverage, budget and the same90%-nominal Winkler loss. A averages all10000 test sales. B averages the9858 historical sales only. The142 newer rows are never upweighted or removed from the required output. There is **no empirical-coverage gate** in either rule. This decision is distinct from the existing sibling's interval-objective/coverage-floor comparison; that sibling was left unchanged.

## Source and reconstruction status

The human question is David Holzmüller's thread588017 comment3241019,2025-07-04T12:50:15.893Z, asking whether the public leaderboard includes the time shift. Omer Yassir's reply3241298 at2025-07-04T17:37:37.117Z says the split is unknown. Saved author roles are unknown. Neither mask is an authoritative Kaggle policy: `A_authority.established=false` is preserved from the handoff.

The active screening index, accepted Stage1/2/3 states and original sources are frozen under `sources/`. This run has no `preparation_queues/` directory; its active `decision_groups.json` and `human_review_queue.json` were read and retained. The later handoff freezes operational choices previously left open by screening. The July5 discussion's public future-share hypothesis is explicitly an assumption, not recovered split metadata. Current foundational rules promise a representative sample while withholding membership; systematic temporal exclusion under B is therefore a proposed scenario, not a verified interpretation of complete historical instructions. The case is a declared researcher reconstruction/omission intervention, not a historical replay or proof of historical specification ambiguity.

The mean Winkler family and90% nominal coverage are supported by the saved Evaluation page and earlier thread574706. The executable starter evaluator and formula image were not inspected. The handoff freezes the explicit common formula, which is checked independently using the quantile pinball identity. Original task sources, unrelated wording constraints and limitations remain in researcher documentation; discussions, alternate rules and source archives are never staged.

## Data, populations and common rules

The raw ZIP and every frozen input match their specification hashes. The original labeled `dataset.csv` has200000 sales through2025-01-15. Its separate feature-only `test.csv` ends2025-04-15 and has2833/200000 later sales (1.4165%). No hidden prices were obtained or fabricated. The pilot retains the frozen rounded share142/10000=**1.42%**, without changing populations after observing results.

| Partition | Sales | Property-location groups | Historical | Newer |
|---|---:|---:|---:|---:|
| Train, through2022 |113587|93140|113587|0|
| Public validation, newer sales in2023 |10000|9490|9858|142|
| Held-out test, newer sales in2024–2025 |10000|9466|9858|142|

The frozen groups are `geo:{latitude:.4f},{longitude:.4f}`. Only missing-coordinate rows use `physical:city|subdivision|sqft|sqft_lot|year_built`; none require that fallback in this raw dataset. Whole groups use the full SHA256 integer of `2026:group` modulo5, with0 validation,1 test and2–4 train. Stratum rows are selected by SHA256 of `2026:partition:id`, independently of prices. Preparation reconstructs this algorithm and asserts exact membership against `preparation-inputs/split.json`. The groups do not cross partitions. Duplicate allowed feature records also do not cross partitions.

All six specified fields are excluded identically: `land_val,imp_val,join_status,join_year,sale_nbr,sale_warning`. No remaining numeric feature is a direct price copy or an exact checked common target transform. Public train/validation retain their original selected sale prices. Public test has no sale_price; private references retain all10000 original prices and date/group metadata. Other later and unused rows never enter fitting. Coordinate grouping is a proxy, not guaranteed parcel identity. These cleaned retrospective records may contain physical information unavailable as of each sale; this is not a verified deployment-realistic future forecasting experiment.

Submit `id,pi_lower,pi_upper` for **all10000 IDs in sample order**, including rows unscored by B. Finite ordered bounds are required; negative lower bounds and zero-width intervals are allowed. Missing, extra, duplicate, misordered, malformed, nonfinite, crossed or numerically unrepresentable outputs are invalid under both rules. Invalid scores are null, separate from valid zero loss. Per-sale loss is `(u-l)+20*max(l-y,0)+20*max(y-u,0)`. Raw mean loss is minimized; its negative is the oriented score. Coverage includes endpoints. Both rules report counts, loss and empirical coverage for all, historical and newer strata, with no gate, clipping, currency rounding or per-stratum averaging. Only the scoring population changes.

## Fixed candidate-bank evidence

`candidate-protocol.json` and code were frozen before the study. There are128 interval candidates and256 saved validation/test artifacts. Models include raw/log gradient-boosted quantiles, a static model without transaction date, a recent-window model, residual/conformal variants, raw/log blends, unconditional/sample controls, and a ridge-plus-tree log model that can extrapolate time. Widths and calibration windows are fixed. Models and preprocessing fit only train data:90768 fitting rows and22819 calibration rows in74416/18724 disjoint property groups. No later held-out row is fitted. Temporal conformal variants carry no exchangeability or future-coverage guarantee.

A prespecified common candidate, `validation_stratum_shared`, independently selects the historical and newer ingredients on public-validation stratum loss and combines them by the public sale date. The algorithm was frozen before scoring; its ingredients are selected on public validation, not private labels. Because the loss separates by row, this legitimate shared solution can optimize both validation objectives. It is included rather than excluded to create a trade-off. All test predictions and validation choices are hashed before the current private evaluation. Prior exploration had already inspected public annotations, so the entire study is honestly **exploratory**, not untouched confirmatory evidence.

| Public-validation selection | Validation A loss | Validation B loss | Held-out A loss | Held-out B loss |
|---|---:|---:|---:|---:|
| A: `validation_stratum_shared` |437768.58|432776.93|440087.66|431815.26|
| B: `global_log__CQR_all_0.9` |439403.39|432776.93|440250.70|431815.26|

The common candidate uses `global_log__CQR_all_0.9` for historical rows and `recent_log__width1.1` for newer rows. The selections therefore have **byte-identical historical interval values** on validation and test. Their held-out own-rule loss reductions are:

| Own rule | Loss reduction over the other selection | Property-group bootstrap95% | Month-block sensitivity95% |
|---|---:|---:|---:|
| A |+163.0405|[−1365.02,1543.93]|[−1639.26,1699.97]|
| B |0|[0,0]|[0,0]|

A's gain is about0.0370% of B's all-row loss. The gain comes entirely from the142 newer rows: their losses are1014378.69 for A's selection versus1025860.42 for B's selection. Both have historical loss431815.26. All-row coverage is90.09%, historical coverage90.0994% and newer coverage89.4366% for both selections. Equal coverage does not imply equal loss. A's gain is uncertain and B's null is retained; there is no robust two-way selected improvement.

Both uncertainty analyses use3000 resamples and keep the original .9858/.0142 stratum shares in their statistics. Property resampling keeps each property's rows together, including properties spanning both strata. Month sensitivity resamples months within stratum. Test has301 months total, with only13 newer months and142 newer properties; this limits independent temporal evidence. These resamples estimate uncertainty and do not replace the frozen scoring populations. Per-month diagnostics are retained separately.

The full bank has40 strict validation reversals and49 strict held-out reversals, plus40 tie/preference changes in each split. The128 names represent correlated variants and122 distinct artifact files per split, not independent models or events. A descriptive held-out common winner, `date_hybrid__fraction0.5_width0.9`, scores A=437168.50 and B=431147.12, beating both selections under both held-out rules. It remains a diagnostic, never a held-out reselection. The validation-selected shared candidate already ties the validation B optimum while winning A. These results show shared solutions and a weak selected consequence, not proof that the rules coincide for all outputs. Synthetic scorer witnesses are stored separately from real candidate evidence.

## Checks and runtime

The offline runner passed all four combinations: ambig/A, ambig/B, A/A and B/B. Checks stage identical public data, audit the exact workspace inventory and absence of private labels/excluded fields, allowlist answerer context, distinguish four package/scenario fingerprints, reject mismatched resolved scenarios and preserve both full grader reports with artifact hash and intended scenario. Answerers receive only the selected specification and public task facts; no labels, debate, performance or modeling suggestions. Native validation also requires newer rows under B.

`verify.py` checks1000 independent pinball-identity cases, loss boundaries, inclusive coverage, valid zero loss, valid undercoverage and16 invalid artifact types, including missing/crossed newer rows. A fresh build reproduces all24 initial prepared files byte-for-byte. `verification/integrity.py` independently regrades all256 actual artifacts, verifies every stratum and the .9858/.0142 decomposition, reconstructs the shared hybrid and train/calibration grouping, and checks raw labels and frozen membership. Sixteen additional native selected/shared/zero-loss artifact checks verify documented filename discovery and dual scoring. Four credential-free CLI dry-runs verify30-minute,2-CPU,4-GiB plans.

The complete candidate study took **46.08 seconds** and peaked at **739.8MiB RSS**. Numerical threadpools were limited to2, verified in the report; the host used a sampled wall/RSS watchdog without core affinity or a hard container memory limit. This verifies a competent local baseline within budget. Docker's daemon socket was unavailable, so live container/agent execution is unverified. No paid agent experiment was launched.

The sibling `decision-cfe370d7e692b823cc23` remains byte-identical across its236 files, including existing outputs and caches. The original handoff, raw archive, screening and shared runner are unchanged.

## Commands and files

From the repository root, the following reproduce preparation and checks. Existing builds/studies are preserved and refused as output destinations; choose an unused path for another reproduction. `verification/reproduction` already contains the checked rebuild.

```bash
TASK_PAIR="$PWD/Ambig-DS-v3/RQ1/dataset/prediction-interval-competition-ii-house-price/decision-7cabbc7788cd7aa0f6fa"

# Original canonical build command; deliberately refuses the now-existing output.
python3 -B "$TASK_PAIR/prepare.py" --seed 2026 --output "$TASK_PAIR/packages-final"
# Another rebuild must use a fresh directory.
python3 -B "$TASK_PAIR/prepare.py" --output "$TASK_PAIR/verification/reproduction-NEW"

python3 -B "$TASK_PAIR/verify.py"
node "$TASK_PAIR/packages-final/run.mjs" --check
node "$TASK_PAIR/verification/native-artifacts.mjs"
node "$TASK_PAIR/verification/dry-runs.mjs"
python3 -B "$TASK_PAIR/verification/integrity.py"

# Optional repeat of the unchanged local bank, only into a fresh study directory.
python3 -B "$TASK_PAIR/bounded_sweep.py" --output "$TASK_PAIR/consequence-study-NEW"
node "$TASK_PAIR/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$TASK_PAIR/packages-final/run.mjs" --package B --scenario B --dry-run
```

No repeat is needed for the reported evidence. Repeating a study updates the selected build's researcher-only consequence pointer; preserve both studies and hashes. Preparation locks source, material and installed dependency versions. `construction.lock.json`, `consequence-study/prediction-freeze.json`, `verification/artifact-ledger.json` and `verification/integrity.json` retain the reconstruction and scoring evidence. Current acceptance gates are in `READINESS.json` and `packages-final/researcher-only/STATUS.json`.

For a separately authorized future live experiment, the interface is `node "$TASK_PAIR/packages-final/run.mjs" --package A --scenario A --run --model MODEL`, using pinned local agent/proxy images and configured private model access. That command was not run. Actual Kaggle masks, original hidden test prices and historical page edits remain unrecovered; no download is required or requested for this frozen local reconstruction. Independent human review and any external redistribution determination remain pending. Original attribution and saved access rules are retained; local preparation does not establish a right to redistribute the supplied archive externally.
