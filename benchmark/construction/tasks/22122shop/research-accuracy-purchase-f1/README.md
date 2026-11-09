Current readiness — 2026-11-03

Ready for Opus/Sol evaluation using `packages-run-ready-20261103-v2/run.mjs`. The active revision is pinned in `ACTIVE_PACKAGE.json`; prior packages remain historical evidence.

Native condition parsed once; run-output alias supported; public-original source and split verified.

The fixed-output preference criterion passes. This is a disclosed researcher reconstruction; final acceptance and historical human clarification are not established. Current evidence: `repair-qc/READY.json`. Earlier two-way-gain requirements below are superseded.

---
Historical preparation report follows.

Prepared 22122shop as an explicit researcher metric-omission and source-version-substitution case. No recovered historical ambiguity or human clarification event is claimed. No matching reviewed decision group was located in the inspected screening index; the retained normalized public task snapshot grounds this research construction. Case ID: research-accuracy-purchase-f1.

Preparation passed; runner offline checks cover all three packages and both ambiguous scenarios. Consequence QC passed the predeclared local gate: both validation-selected held-out advantages >=0.01 with positive paired-bootstrap lower bounds. Human review and main-set admission remain pending. No paid agent runs were launched.

The saved competition Evaluation specifies “Mean F1-Score” and the precision/recall F1 formula. A therefore uses the documented F1 family, completed locally as purchase-class binary F1 (Revenue=TRUE positive). Its exact positive-class/aggregation configuration is a researcher completion, not a recovered official evaluator. B is counterfactual accuracy. Removing the explicit F1 declaration from Ambiguous is a researcher intervention, not a historical replay. Accuracy gives equal reward to both classes; purchase F1 focuses on purchase precision/recall. Both use identical binary artifacts and one fixed probability threshold: >=0.5 is positive, including equality. No per-metric threshold tuning occurs. The grader validates submitted binary decisions; the threshold is an instruction/model-generation requirement, not something inferable from binary artifacts alone.

SOURCE-VERSION CHANGE: the 22122shop data page describes 500,000 augmented sessions, abbreviated features and Rev with 50,000 missing labels. This case instead uses the requested original UCI archive online-shoppers.zip: all12,330 original sessions,17features,10,422FALSE and1,908TRUE. No augmented competition rows are claimed to have been recovered. Original feature values and rows, including duplicates, are retained. Revenue spelling is encoded TRUE->1/FALSE->0 without changing targets. Stable IDs are zero-based original row positions. There is no resampling or synthetic class balancing.

Public source review: [UCI Online Shoppers Purchasing Intention](https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset), Sakar and Kastro (2018), DOI10.24432/C5F88Q, CC BY4.0. UCI states12,330sessions, distinct users and no missing values. Its primary page was inspected and frozen in sources/uci-public-review.txt. The current Kaggle evaluation URL was inaccessible via web; sources/task.json is the saved original normalized snapshot, retrieved2026-11-02. No inaccessible page or unpublished official scorer is claimed checked. Dataset attribution is retained in public/DATA.md. Source/raw hashes and construction hashes are enforced by prepare.py.

Identical-feature sessions are grouped using all17predictors (excluding Revenue); StratifiedGroupKFold5 with seed2026 assigns fold0heldout,fold1validation,folds2..4train. All sessions remain:7,398train,2,466validation,2,466heldout. Duplicate feature groups cannot cross splits; actual user identifiers/time ordering are unavailable. This is grouped session generalization, not chronological forecasting. PageValues is retained as an original observational feature; prospective/causal purchase prediction is not established.

A: F1=2TP/(2TP+FP+FN). B: accuracy=(TP+TN)/N. Both maximize raw score, with equal session weights and no rounding, altered annotations or alternative subsets. All test IDs in sample order and literal0/1 are required. Missing/duplicate/misordered IDs, wrong headers, probabilities and nonfinite predictions are invalid and get null scores. Actual references contain both classes. All-negative predictions receive F1=0 and their observed accuracy; no universal sample=0 assumption is imposed.

The fixed bank includes always-negative/positive controls, logistic and class-weighted logistic, forest and class-weighted forest, extra trees, boosting and a strong common ensemble. All learned classifiers use0.5, fixed before validation/held-out results. Class weighting changes fitting loss only, never source labels, row multiplicity, scoring weights or threshold. Fitting/preprocessing uses training data only. Validation and held-out probability/binary artifacts and validation selections are frozen before private target access. All nine candidates, including poorer results, remain in experiments/baseline-v1; each held-out artifact is scored by both graders against identical labels.

| Validation-selected model | Held-out purchase F1 A | Held-out accuracy B |
|---|---:|---:|
| Balanced forest, selected by A |0.680301|0.879562|
| Ensemble, selected by B |0.591503|0.898621|

A selection gains0.088798F1 (paired session-bootstrap95%interval[0.047184,0.137287]); B selection gains0.019059accuracy ([0.004055,0.033262]). These are separate within-metric margins, not subtraction of unlike metrics. Nine fixed candidate pairs reverse preference. The unweighted boosted model is a strong competing solution (held-outF1=0.654971,accuracy=0.904298); its stronger held-out accuracy did not justify selecting on private targets. There is no joint held-out winner in this bank. Full tables preserve common-winner sets and any null selections. Bootstrap intervals are conditional on this split and fixed fitted models; they do not include model-training or source-version uncertainty. The modest local run took approximately5.06seconds.

verify.py independently checks F1/accuracy against sklearn on exhaustive small binary arrays, original source feature/target equality, retention of all sessions, split/group separation, submission validity and private reference scores. Runner --check stages all packages, audits exact public inventories and answerer contexts, rejects scenario mismatches, verifies separate fingerprints and writes dual-score sidecars for valid and invalid artifacts. Graders/cards/private manifests/discussion sources are not agent inputs. Answerer cards reveal only the selected rule and public facts. No Docker/API execution was attempted.

The initial baseline build is preserved in packages-old/baseline-build, with the build hash recorded in the experiment PLAN. A subsequent metadata-only cleanup removed inherited ROC-AUC diagnostic wording. Every fixed baseline artifact was regraded with the final grader and reproduced its exact raw scores. Input data and labels are unchanged. The earlier independently rebuilt copy under verification-temporary/reproduction matches the baseline build; verification-temporary/revised reproduces the final public/private/prompt assets. No experiment artifacts or raw downloads were deleted.

Commands from any working directory:

```bash
case_dir=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/22122shop/research-accuracy-purchase-f1
python3 "$case_dir/prepare.py" --output "$case_dir/verification-temporary/new-build"
PYTHONDONTWRITEBYTECODE=1 python3 "$case_dir/verify.py"
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --package ambig --scenario B --dry-run
```

Preparation refuses existing outputs and changed frozen inputs/construction. The raw source is RQ1/data/public-originals-20261103/online-shoppers/online-shoppers.zip, retained unchanged. Preparation requires numpy,pandas,sklearn; generated graders use standard Python only. Baseline dependencies/parameters are captured in PLAN.json. The adapter uses local RQ2/config.mjs evaluator selection and local harness isolation, native questions and recording. Defaults are30minutes,2CPUs,4GiB and RQ2/.private run/workspace roots. A/B map to native Full, ambig to Ambiguous; package/scenario fingerprints differ. Every attempt privately records both scores, artifact hash and intended scenario in evaluation-rules.json.

For a separately authorized live run, configure pinned images/private model access per RQ2/README.md and use run.mjs --package A --scenario A --run --model MODEL (or B/B,ambig/A). This preparation did not launch that command. Consequence study refuses an existing experiment destination; retain existing evidence when reproducing with a fresh destination/build.
