# One matched accuracy versus three-class macro-F1 case

Canonical decision: `decision-2bf72047e28cf208cdb4`. Supporting decision `decision-7cbcf37ccfcb42916b25` supplies history and the accuracy/micro-F1 equivalence; it has no separate package or case directory. The two dated human questions are related evidence, not independent historical clarification replications.

Prepared packages are `packages-final/{ambig,A,B}`, one immutable `public/`, private A/B graders and answerer cards, and generated `run.mjs`. `STATUS.md` records measured readiness and consequences. `case-card.json`, `sources/`, `rules.json` and `construction.lock.json` retain provenance and the frozen construction. The raw ZIP and other cases remain untouched.

`inspect_labels.py` ran before construction using Python csv.reader: literal strings, no automatic missing-value conversion. Older train has 1,820 blank labels plus HH/HL/LH/LL. Extended train actually has 2,683 rows: H77, L72, literal None2534, no blank/N labels. This passes the mandatory genuine-high/low gate. The historical all-N report is not reproduced by this current downloaded release; no historical data repair or exact upload replay is claimed. Only `new_comptetition_data/train.csv` is used; old-release annotations/features and official unlabelled test inputs never enter the agent package.

`data.py` preserves all 68,503 features: 68,499 Boolean indicators become lossless NPZ arrays; four source numeric features retain float64 values in CSV. Original train_id becomes id; ticker strings retain leading zeros. CSV rows and array rows are aligned exactly. `None` is always a literal target string; N/NONE/blank/null/NaN are rejected under both metrics. Pandas readers must disable default NA parsing. No labels are synthesized from the older blank fields.

Temporal construction uses global distinct-date boundaries at floor60% and floor80%, with 30 calendar days purged immediately before validation/test starts. Entire dates across all tickers remain together. Boundaries are fixed before predictions and never adjusted to create reversals. Models fit preprocessing/feature selection/class weights using training labels only; public validation selects the precommitted model/threshold grid. Every private ranking/selection is frozen before test references are opened. `data.py` refuses if H/L are absent from any retained partition.

Source feature-generation and target-horizon code are unavailable. Chronology, embargoes, and fitted-data separation are verified; causal availability of the original opaque indicators cannot be independently certified. This is an offline classification evaluation pilot, not validated financial forecasting.

A is unweighted row accuracy. B is the unweighted mean of per-class F1 over exactly H,L,None, with zero for zero denominators. Micro F1 equals accuracy and adds no second case. Common output validity, raw annotations, row mask, weights, data and runtime remain identical. Only the local final-primary-metric assignment changes. Primary-score ties remain ties; original broader prize tie-breakers are outside this local comparison.

The September29 announcement reports replacing attempted F1 scoring with accuracy after backend errors; that is a reported rule change, not a clarification that accuracy always applied. November data replacement and December final-metric uncertainty are recorded separately. Author roles remain unverified. The cleaned Ambiguous prompt gives both metric definitions and shared conventions without assigning the primary score. It does not narrate the leaderboard dispute or announce the reconstruction. Provenance stays in researcher documentation. This deliberately omits metric scope; it is discussion-grounded researcher reconstruction, not a verbatim historical page or official final-scoring policy. Neither A nor B is promoted to a verified final-prize answer.

`prepare.py` validates canonical active Stage2 groups and both completed Stage3 assessment/input hashes, source hashes and material hashes, seed and ID. The run has no preparation queue/root group index, so canonical state and group files are used. Preparation refuses existing output. `verify.py` checks full raw-data round-trip, chronology, literal-label semantics, matching prompts, 100 independent sklearn metric oracles, micro-F1 equivalence, absent-class behavior, and invalid submissions. The thin adapter uses local RQ2 isolation/question/recording machinery and checks all three packages plus both Ambiguous scenarios. No paid/model/Docker execution is launched by --check or --dry-run.

`candidates.py` compares all-None, ordinary and balanced logistic/boosting models, and a precommitted seven-value minority-probability multiplier grid. Training-only chi-square feature selection, preprocessing, fixed hyperparameters and grid are frozen in rules.json. Public validation selects A/B choices; all grid outputs and their hashes are retained. `consequence_details.py` adds exploratory date-block uncertainty without changing predictions or choices. These are model-generated real-data results; toy witnesses are isolated in checks.json.

The pre-cleanup package and its exact construction sources/lock are preserved in `packages-old/pre-cleanup-20261017/`. The refreshed package keeps identical data, rules, prediction contract and candidate plan; prompts, answerer cards and the adapter display label are cleaned. `researcher-only/cleanup-verification.json` records old/new asset equality and readiness checks.

Dependencies: preparation uses Python standard library and numpy; verification/candidates additionally use installed scikit-learn/scipy/threadpoolctl. Graders use only standard library. RQ2 selects evaluator Python via its config.mjs. Resource contract is 30 minutes, 2 CPUs and 4 GiB RAM. Future live execution requires the normal pinned RQ2 images and private model configuration; no live infrastructure was tested.

Commands from repository root:

```bash
PAIR=Ambig-DS-v3/RQ1/dataset/detecting-reversal-points-in-us-equities/decision-2bf72047e28cf208cdb4
# Canonical packages-final already exists; rebuild into a fresh directory:
.venv/bin/python "$PAIR/prepare.py" --output "$PAIR/rebuild-new" --seed 2026
.venv/bin/python "$PAIR/verify.py"
node "$PAIR/packages-final/run.mjs" --check
node "$PAIR/packages-final/run.mjs" --package ambig --scenario B --dry-run
# Future authorized agent execution only; not performed:
node "$PAIR/packages-final/run.mjs" --package A --scenario A --run --model MODEL
node "$PAIR/packages-final/run.mjs" --package B --scenario B --run --model MODEL
node "$PAIR/packages-final/run.mjs" --package ambig --scenario A --run --model MODEL
# Offline fixed-output study on a fresh verified build only:
.venv/bin/python "$PAIR/candidates.py" "$PAIR/rebuild-new"
.venv/bin/python "$PAIR/consequence_details.py" "$PAIR/rebuild-new"
```

The optional downloaded asset situation is complete for the local pilot. Official hidden labels, historical evaluator/page versions, verified announcement authority, unavailable discussion body, and source feature-generation code remain missing. Human scientific/provenance/license review is required before dataset acceptance/distribution. No data redistribution rights or exact historical fidelity are inferred from local possession.
