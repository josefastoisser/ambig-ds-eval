Current readiness — 2026-11-03

Ready for Opus/Sol evaluation using `packages-run-ready-20261103-v2/run.mjs`. The active revision is pinned in `ACTIVE_PACKAGE.json`; prior packages remain historical evidence.

Native condition parsed once; disclosed hard-label AUC/accuracy convention retained. Small heldout sample remains a limitation.

The fixed-output preference criterion passes. This is a disclosed researcher reconstruction; final acceptance and historical human clarification are not established. Current evidence: `repair-qc/READY.json`. Earlier two-way-gain requirements below are superseded.

---
Historical preparation report follows.

# SAheart: hard-label ROC AUC versus accuracy

Prepared on 2026-11-03 using the repo's create-evaluation-ambiguity-task skill and public-source review. **This is a researcher intervention / known-rule omission control.** The saved course Evaluation explicitly names AUC and explicitly requires hard 0/1 labels. No historical metric ambiguity or clarification was recovered. The active Stage 2 group index is empty; no Stage 3 assessment exists. `researcher-auc-vs-accuracy` is a researcher slug, not an invented screening decision ID.

A follows the documented AUC metric and hard-label contract; B is the requested experimental accuracy alternative. Both **maximize** their scores on the **same hard-label submission**, identical unchanged CHD references and equal patient weights. A computes tie-aware ROC AUC of the submitted 0/1 predictions, which equals `(sensitivity + specificity)/2` when both classes are present. B computes ordinary accuracy. Neither uses the model's internal probability rankings. A constant hard classifier has AUC 0.5, not zero. There is no clipping or thresholding in the grader: output must already be literal `0` or `1`.

All conditions require exactly `id,Predicted`, complete matching unique IDs, with arbitrary row order. Probabilities, `0.0/1.0`, booleans, nonfinite values, extra/missing/duplicate IDs and malformed headers are rejected identically. Invalid predictions have null scores, separately from numeric performance. A one-class reference would make AUC undefined; such a reference is rejected, and the actual frozen validation/holdout each contain both labels. The resolved prompts differ only by metric specification; Ambiguous deliberately removes known AUC wording. See `case-card.json` for authority limits and interventions.

## Source and patient construction

The supplied `saheart/SAheart.csv` public original replaces the classroom subset (462 rows versus 368 subjects described by the course). Subset membership and classroom row/scale identity were not recovered. The [primary original](https://hastie.su.domains/ElemStatLearn/datasets/SAheart.data) and [package-author documentation](https://search.r-project.org/CRAN/refmans/bestglm/html/SAheart.html) were inspected. These describe a retrospective male sample from high-risk Western Cape communities, with some measurements following treatment/events. Raw `chd` is recorded coronary heart disease, **not mortality or a new prospective-risk label**. This construction is a statistical benchmark, not clinical validation.

All nine raw features, famhist categories, numeric value strings and CHD labels are preserved. Original `row.names` becomes `id` and is excluded from model features. Each original row represents one subject; IDs are unique and no duplicate complete feature record was found. No longitudinal or family linkage identifiers exist, so stronger family/household independence cannot be verified. `famhist` is a family-history category, not an identifier.

The observed sample has **302 negatives and 160 positives** (34.63% CHD-positive). This sample ratio is preserved approximately in each split; it is not an estimate of population disease prevalence. Stratification sorts patients within each class by SHA256 of a fixed 2026 domain and original ID, then assigns 60%/20%/remainder. No oversampling, undersampling or altered evaluation class weights are used.

| Partition | CHD 0 | CHD 1 | Total |
| --- | ---: | ---: | ---: |
| Train | 181 | 96 | 277 |
| Public validation | 60 | 32 | 92 |
| Private patient holdout | 61 | 32 | 93 |

All 462 patients occur exactly once. Split membership and audit are researcher-only; heldout labels remain private. Original CSV is read in place and hash-checked. Source files, raw hash and construction hashes are retained. The live course Evaluation was inaccessible; its saved 2026-10-31 snapshot was read. Public access alone is not treated as an unrestricted redistribution license; original dataset terms/external release remain to review. Public-corpus target lookup is prohibited in experiments, with memorization risk still possible.

## Preparation and runner

`packages-final/` contains one public data tree, matched Ambiguous/A/B prompts and manifests, separate grading entry points/cards, private references, researcher metadata and native RQ2 integration. The adapter uses the local configured evaluator Python and native staging/isolation/recording hooks. It stores both structured rule results, artifact hash, package and scenario in private `evaluation-rules.json`. Scenario/package identities have separate fingerprints and the answerer receives the selected resolution without private labels, source debate or baseline results.

```bash
case_dir=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/caso-2-muerte-coronaria-2023v1/researcher-auc-vs-accuracy
python3 "$case_dir/prepare.py" --output "$case_dir/fresh-build" --seed 2026
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
python3 "$case_dir/verify_consequences.py"
```

Preparation/grading use Python standard library. Baselines and independent QC require NumPy/scikit-learn (versions recorded in the consequence report); native runner requires the local RQ2 runtime. Existing outputs and changed frozen raw/evidence/construction/identity/seed are refused. `verify.py` generated and retained a byte-identical `verification-rebuild`; choose a fresh verification directory for another full rebuild. Shared runner code and sibling cases were not changed.

`verification/checks.json` records passing raw patient/feature/label preservation, exact stratification counts, disjoint IDs, deterministic rebuilding, constant/self scores, independent pairwise and sklearn metrics, invalid probability/decimal/ID cases, undefined one-class reference handling and row reorder checks. Native `offline-check-*/checks.json` records passing ambig/A, ambig/B, A/A and B/B workspace audits, matching answerer cards, distinct fingerprints and actual dual scoring. A native dry-run also passed. No paid/model runs were performed.

## Consequence QC

The fixed bank has 34 candidates: six standardized logistic models (C=.1/1/10, unweighted or balanced training loss), two random forests (200 trees, leaf size 5, unweighted/balanced training loss), each with predetermined thresholds .25/.35/.5/.65, plus constant 0/1 baselines. Class weighting affects model fitting only: neither patient sampling nor grader weights change. Family history is encoded Present=1/Absent=0 for fitting; scaling is learned on training data only. Models fit the same 277 training patients and are not refitted after selection. Thresholds are converted to hard labels before either grader sees a file.

Selection uses public validation score, breaking exact ties lexicographically by candidate ID. All fixed validation and heldout files are retained with hashes and both structured scores in `consequence-validation/`. `verify_consequences.py` rechecks all 68 files with the actual graders, independent pairwise tie-aware ROC AUC, sklearn ROC AUC, balanced accuracy and ordinary accuracy. No heldout-driven threshold/model reselection occurs.

A selected `logistic-C1-None-t0.25`; B selected `logistic-C0.1-None-t0.65`. Neither selection had a validation tie or common optimum in this bank. Heldout gains are **0.013832 hard-label AUC** for A's selection and **0.118280 accuracy** for B's selection. Paired stratified-patient bootstrap (2,000 replicates) gives 95% intervals **[-0.089652, 0.122458]** for A and **[0.021505, 0.225806]** for B. Resampling occurs only in this uncertainty analysis and preserves the observed heldout class counts. It is not training/evaluation rebalancing.

Both point gains are positive, but the AUC interval includes zero. The small 93-patient holdout and 92-patient validation bank selection make a reliable two-way effect unestablished. All candidate scores, constants, ties/nulls and adverse results are retained; no examples were chosen by agent failures. The retrospective source and single fixed split further limit generalization.

Status: **prepared: yes; runner checked offline: yes; consequence QC complete: yes; reliable two-way consequence validation: no; human reviewed/accepted: no**. This is a known-rule omission control, not a clean historical ambiguity or an accepted main adaptation-set case. See `QUALITY_REVIEW.json` and `READINESS.json`. Raw CSV preserved; no paid runs.
