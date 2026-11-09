Current readiness — 2026-11-03

Ready for Opus/Sol evaluation using `packages-run-ready-20261103-v2/run.mjs`. The active revision is pinned in `ACTIVE_PACKAGE.json`; prior packages remain historical evidence.

Nested implementation files now recorded. A 34-model follow-up found 55 heldout reversals; original eight-model null retained.

The fixed-output preference criterion passes. This is a disclosed researcher reconstruction; final acceptance and historical human clarification are not established. Current evidence: `repair-qc/READY.json`. Earlier two-way-gain requirements below are superseded.

---
Historical preparation report follows.

# housingdataset: RMSE versus MAE

Prepared and checked on 2026-11-03. This is a **researcher intervention grounded in a conflicting classroom Evaluation page**: the saved page names MAE and displays RMSE. No authoritative scorer or historical clarification was recovered. A uses the equation (RMSE); B uses the named metric (MAE). Both minimize error on identical unaltered house values and equal row weights.

The active screening index has no decision group for housingdataset and no Stage 3 assessment. `researcher-rmse-vs-mae` is an explicit researcher slug, not an invented screening ID. Full classroom sources and the empty group index are retained under `sources/`. The source rules contain unrelated Playground boilerplate and are not used for authority or licensing. The linked classroom Colab was not inspected. See `case-card.json` and `sources/source-audit.json` for provenance and limitations.

The supplied `RQ1/data/public-originals-20261103/california-housing/cal_housing.tgz` replaces the classroom release. Its SHA-256 matches the archive identified by the [scikit-learn loader](https://github.com/scikit-learn/scikit-learn/blob/main/sklearn/datasets/_california_housing.py). Raw eight features and original dollar targets are preserved exactly; room/bedroom totals are not converted to averages and targets are not divided by 100,000. Original target capping remains: 965 rows have value 500001. Classroom row/scale equivalence is not asserted. The fully-connected-network restriction and 0.6000 classroom threshold are removed identically across conditions. General regressors are permitted.

The geographic construction is fixed before baseline evaluation: train latitude <35.5 (11,685 rows), validation 36–<37 (1,253), heldout latitude >=37.5 (6,157). The intervening half-degree bands exclude 1,545 rows. Coordinates cannot cross partitions, all eight raw features are retained, and there are no exact duplicate feature rows. This is a northward regional extrapolation test, not a random census sample; geographic distribution shift is substantial. Split membership and summary are private researcher records. Original 1-based archive row IDs preserve traceability. The public validation file contains labels; heldout labels remain private. Public-corpus lookup is prohibited but memorization risk remains.

`packages-final/` contains one public data tree, Ambiguous/A/B prompts, separate graders and answerer cards, private references and a native RQ2 adapter. Ambiguous removes both conflicting metric cues; resolved prompts add only their scoring specification. All require exactly `id,MedHouseVal`, complete unique matching IDs and finite dollar predictions. Graders do no clipping or normalization. Invalid artifacts receive failure and null score.

Run from any directory (replace the case path as needed):

```bash
case_dir=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/housingdataset/researcher-rmse-vs-mae
python3 "$case_dir/prepare.py" --output "$case_dir/fresh-build" --seed 2026
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
```

Preparation refuses existing outputs or changed frozen inputs/construction. Preparation/grading use Python standard library; consequence QC uses NumPy and scikit-learn (versions recorded in its report). The runner uses the local RQ2 modules and configured evaluator Python. No paid runs were performed. `--run` is available through the native harness but was not invoked.

`verification/checks.json` records passing exact raw-feature/target checks, geographic buffers, independent sklearn metric comparisons, zero reference scores, invalid-output rejection and byte-identical reconstruction. `verify.py` builds into fresh `verification-rebuild`; retain it and choose a fresh path for another reproduction instead of overwriting. Runner offline reports are retained in `offline-check-*/checks.json`: all four package/scenario combinations stage and audit successfully, receive matching cards, have distinct fingerprints, validate artifacts and save both rule results. No Docker/model calls are needed for these checks.

Eight modest baselines comprise training mean/median, standardized ridge/Huber, and histogram boosting with squared/absolute losses and two tree sizes. Hyperparameters are fixed in `baselines.py`; selection uses only public validation, with no refit or heldout tuning. Predictions for every candidate on validation/heldout are retained and hash-recorded under `consequence-validation/`, with both structured scores against fixed labels.

Both metrics selected **hgb-absolute_error-15**. Its heldout RMSE is **88,545.62 dollars** and MAE **74,574.41 dollars**. Consequently both directional selection gains are **zero**; the common-winner/null is preserved. A paired 500-replicate geographic-cell bootstrap also gives [0,0] for both gains because selections are identical. This does not imply equivalence of metrics across all candidates. Huber performs better on this northern heldout region despite losing validation selection; no candidate was reselected from heldout results. The single regional split does not establish geographic robustness or two-way adaptation benefit.

Status: **prepared: yes; runner checked offline: yes; consequence QC completed: yes, common-winner null; human reviewed/accepted: no**. This case does not satisfy the main adaptation set's two-way heldout-gain criterion. It remains a proposed page-conflict/control case pending human and external redistribution review. The archive has no explicit license file; do not infer classroom licensing for the replacement corpus.

The first native check failed because offline root configuration was incomplete. `preparation-first-build/` and its original lock retain that build; canonical adapter configuration was corrected and checked. Baseline public/private data are unchanged between those builds. No raw downloads or sibling cases were modified.
