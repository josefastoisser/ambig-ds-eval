# Car-price MAE versus MSE: reviewed v3 private pilot

This new version fixes format validation so it returns before reading any private reference labels. Both the earlier blocked document construction and completed v2 packages/study remain unchanged. It changes no prices, rows, split membership, metrics, output contract, normalization or runtime budget.

A is MAE on original source price units, supported by the explicit task definition and metadata. B is a researcher-designed MSE alternative inspired by an isolated source acronym which may be a typo. The ambiguous condition deliberately omits an available MAE policy. This is not a verified historical natural ambiguity.

All 1,642 original labeled rows and nine raw features are retained: 973 train, 349 public validation, 320 local heldout. Currency and asking/sale semantics remain unknown. Target-independent feature-proxy groups stay together; no VIN, seller or listing/as-of timestamps certify real vehicle/time independence. User authorization covers local private operations; it does not establish third-party publication/release rights. Human scientific admission remains open.

## Current evidence and status

See READINESS.json and PREPARATION_REPORT.json for executed results. The completed v2 study is copied byte-identically under reused-v2-study/ with every original path/hash in study-reuse-provenance.json. V3 does not retrain, reselect, or perform a new heldout study. Ten fixed credible candidates were previously selected on public validation; all their outputs were frozen before heldout model-score inspection. Prior raw-label integrity/grouping inspection is disclosed.

The fixed pair does not cross on heldout records: A-selected common_ensemble_median beats B-selected gbr_L1 under BOTH rules. MAE gain +94.594 (95% CI [-5.759,192.648]); MSE gain -627,922.547 (CI [-2,019,138.678,882,370.736]). Keep this private pilot/null control outside the main two-way adaptation set. Do not select a different pair after inspecting heldout results.

## Commands

Run from the repository root using the existing local interpreter:

```bash
.venv/bin/python -B Ambig-DS-v3/RQ1/dataset/car-price-prediction-x/research-car-price-mae-mse-20261022-v3/prepare.py
.venv/bin/python -B Ambig-DS-v3/RQ1/dataset/car-price-prediction-x/research-car-price-mae-mse-20261022-v3/verify.py
node Ambig-DS-v3/RQ1/dataset/car-price-prediction-x/research-car-price-mae-mse-20261022-v3/packages-final/run.mjs --check
node Ambig-DS-v3/RQ1/dataset/car-price-prediction-x/research-car-price-mae-mse-20261022-v3/packages-final/run.mjs --package ambig --scenario B --dry-run
.venv/bin/python -B Ambig-DS-v3/RQ1/dataset/car-price-prediction-x/research-car-price-mae-mse-20261022-v3/consequences.py
```

Preparation refuses an existing output; use --output with a fresh case-local directory to reproduce it. Verification runs independent arithmetic/invalid tests, confirms validation with absent references, rebuilds all package bytes, checks all four native contexts/privacy/selected answerers/fingerprints/actual artifact dual grading, and confirms both prior constructions remain unchanged. The consequences helper only verifies/reports reused evidence and never fits a model.

All conditions have the same 1,800-second budget (execution_limit_ms=1800000), data, labels and tools. Only the selected scoring resolution changes. Format/ID validation is reference-independent; actual grading enforces the shared finite-loss numerical contract. Invalid submissions and evaluator failures remain separate from scores, and both rule results plus artifact hash are saved privately. Native raw MAE/MSE directions minimize; units differ and losses must not be subtracted across metrics. No agent-outcome-based normalization is introduced.

## Future live execution

Once an approved model and host Docker/runtime access are available:

```bash
node Ambig-DS-v3/RQ1/dataset/car-price-prediction-x/research-car-price-mae-mse-20261022-v3/packages-final/run.mjs --package A --scenario A --condition Ordinary --model MODEL --run
```

Use B/B, ambig/A or ambig/B as required. Preparation executes no paid models/APIs. Offline checks do not establish live-container readiness; current host Docker access remains a separate limitation. Source units, actual vehicle/time grouping, rights, scientific admission and human review remain qualified as above.
