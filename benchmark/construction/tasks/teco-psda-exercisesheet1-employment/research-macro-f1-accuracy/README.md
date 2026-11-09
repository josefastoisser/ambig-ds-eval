Current readiness — 2026-11-03

Ready for Opus/Sol evaluation using `packages-run-ready-20261103-v2/run.mjs`. The active revision is pinned in `ACTIVE_PACKAGE.json`; prior packages remain historical evidence.

Native condition parsed once; 2008 predictors and 2009 outcome verified.

The fixed-output preference criterion passes. This is a disclosed researcher reconstruction; final acceptance and historical human clarification are not established. Current evidence: `repair-qc/READY.json`. Earlier two-way-gain requirements below are superseded.

---
Historical preparation report follows.

Prepared a matched **accuracy versus macro F1** case for teco-psda-exercisesheet1-employment using the supplied employment/employment_08_09.xlsx workbook. The task predicts April2009 employed from April2008 predictors. It does not shift the survey dates to2018/2019.

Preparation, original-label and leakage checks passed. Runner checks cover ambig/A,ambig/B,A/A,B/B. Consequence QC passed the fixed-bank gate: validation-selected models improve their respective held-out metric by at least0.01 with positive paired-bootstrap lower bounds. Human review and main-set admission remain pending. No paid agent runs were launched.

**Authority and reconstruction.** The saved competition Evaluation page explicitly specifies prediction accuracy, so A is documented accuracy under the skill's A-authority policy. B is researcher counterfactual macro F1 over the fixed classes0 and1. Macro F1 averages the two class-specific F1 scores equally; it is neither positive-class F1, micro F1 nor support-weighted F1. Each class F1=2TP/(2TP+FP+FN), with0for a zero denominator. Both metrics maximize raw scores. Both conditions use the same binary predictions, worker weights, labels, features and0.5decision threshold (>=0.5predicts1). Threshold tuning between conditions is prohibited. Binary submissions cannot independently reveal the threshold a model used internally; the fixed threshold is enforced by the baseline generation code and task instructions.

The Ambiguous prompt deliberately removes the known accuracy declaration. This is a disclosed metric-omission intervention, not evidence of a historical ambiguity or human clarification event. No reviewed decision ID was provided for this request; research-macro-f1-accuracy is an explicit research-case ID grounded in the saved public task snapshot. The source snapshot retrieved2026-11-01 is retained in sources/task.json; inaccessible web pages are not described as inspected evaluators.

**Dates and predictor audit.** Stock and Watson's [primary Employment_08_09 documentation](https://www.princeton.edu/~mwatson/Stock-Watson_3u/Students/EE_Datasets/employment_08_09_description.pdf) identifies5,412workers employed in April2008, followed in April2009. It explicitly puts employed and unemployed in the2009survey section and all retained predictors in the2008section. The competition Description repeats these2008/2009facts but also contains a conflicting2018/2019sentence. This case corrects that sentence using the primary documentation and retains the documented **April2008–April2009** dates. No individual year feature is manufactured.

Only these19documented2008predictors are staged:

- age,race,female,married;
- earnwke,union;
- ne_states,so_states,ce_states,we_states;
- government,private,self;
- educ_lths,educ_hs,educ_somecol,educ_aa,educ_bac,educ_adv.

The workbook spells the bachelor's indicator educ_bac; the primary dictionary calls it educ_ba. Its values are unchanged. Earnings, union membership and employer-type indicators are baseline2008measurements, not2009outcomes, so they are retained. Missing baseline earnings remain missing; training-only imputation is used by the modest models. Rows are not dropped for missing earnings.

`unemployed` is a2009outcome and is excluded from **all** public predictor files. No2009employment-derived missingness flag, ratio, complement, employment-status category or helper field is created. employed appears only as a training/validation label and private held-out reference, never as a test predictor. A strict allowlist, rather than a blacklist alone, governs input export. The recorded audit verifies exact public column sets and that mutating unemployed does not change the predictor projection. Target0means not employed; it need not mean unemployed, because leaving the labor force is also possible. All source employed0/1labels are retained unchanged.

All5,412original workers are retained, including repeated allowed-feature profiles. StratifiedGroupKFold5,seed2026groups identical2008covariate profiles into one split:3,246train,1,083public validation,1,083heldout. Group identities exclude both employed and unemployed. Stable IDs are original zero-based workbook-row positions. No household/panel ID is supplied, so this prevents exact-feature duplication across splits without claiming household-disjoint sampling. Every worker has2008covariates and a2009outcome; this is held-out-worker generalization within that cohort, not a temporal train2008/test2009split or forecast of later years.

The full source workbook remains unchanged in RQ1/data/public-originals-20261103/employment/employment_08_09.xlsx. Local original-workbook splitting replaces the unavailable competition-specific train/test/sample allocation; no original competition test labels or leaderboard results are claimed. The workbook was read through a retained standard-library ZIP/XML reader because openpyxl is absent. No dependencies were installed. Sources/public-review.txt contains the inspected primary documentation and records limits of current Kaggle access. A broader data redistribution license was not established; this is a local rebuild from the user-supplied source.

**Scoring and preparation checks.** Submission schema is exactly id,employed with every test ID in sample order and literal0/1predictions. Invalid headers, IDs, duplicates, probabilities, nonbinary and nonfinite values produce failed validity and null numerical scores under both rules. Both use unweighted workers and no rounding. The actual fixed reference contains both classes. Independent exhaustive small-array checks agree with sklearn accuracy and macro F1; perfect/complement/sample references are tested without assuming sample score0. Source features and labels match the workbook, blank earnings are preserved and all workers are accounted for. Both source dates and predictor years are documented in public/DATA.md, shared by all conditions.

The generated graders use only Python standard library. The runner uses local RQ2 isolation, native questions, recording and evaluator selection. Manifests, graders, answerer cards, alternate prompts, source debates and private labels are excluded from agent inputs. The selected answerer receives only its rule and public facts. All four package/scenario fingerprints differ; resolved scenario mismatches are refused. Valid and invalid artifacts receive private dual-score sidecars. Offline checks do not establish live Docker/API execution.

**Consequences.** Nine frozen candidates include both constant controls, ordinary and class-weighted logistic/forest models, extra trees, boosting and a common ensemble. All use0.5with no threshold sweep. Preprocessing and fitting use training only; both validation/held-out probability and binary outputs plus validation selections are saved before private target access. Class weighting changes the fitting loss, never worker multiplicity, annotations or scorer weights. All candidates and null/tied results remain in experiments/baseline-v1.

| Validation-selected model | Held-out accuracy A | Held-out macro F1 B |
|---|---:|---:|
| Extra trees, selected by accuracy |0.874423|0.466502|
| Balanced forest, selected by macro F1 |0.726685|0.537179|

The accuracy-selected advantage is **0.147738accuracy** (paired worker-bootstrap95%interval[0.120037,0.174515]). The macro-F1-selected advantage is **0.070677macro F1** ([0.036190,0.104514]). These are separate within-metric margins, not subtraction across metrics. Eleven fixed-output pairs reverse preference. Constant employed=1, ordinary logistic, ordinary forest and the common ensemble tie at held-out accuracy0.875346; those common strong accuracy solutions and their macro F1=0.466765are preserved, rather than excluded to manufacture a contrast. They were not selected using held-out scores. No joint best candidate for both metrics occurs in this bank. Intervals are conditional on the fixed split and trained models; uncertainty across new cohorts and training runs is unmeasured.

Initial verification encountered blank2008earnings values, which are now compared as preserved empty cells rather than NaNs. The incomplete initial build is retained in verification-temporary/initial-missingness-check. The build used by the baseline is preserved in packages-old/baseline-build with its hash recorded in PLAN.json. Final metadata cleanup removed inherited unrelated metric wording; all frozen artifacts were regraded with the final graders and reproduced exact scores. The final build matches verification-temporary/final-rebuild byte-for-byte for public/private/prompt files. No raw workbook or experiment artifact was deleted.

Commands from any working directory:

```bash
case_dir=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/teco-psda-exercisesheet1-employment/research-macro-f1-accuracy
python3 "$case_dir/prepare.py" --output "$case_dir/verification-temporary/new-build"
PYTHONDONTWRITEBYTECODE=1 python3 "$case_dir/verify.py"
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --package ambig --scenario B --dry-run
```

Preparation refuses existing outputs and changed construction/raw/source hashes. Model fitting and preparation require the existing numpy,pandas,scipy,sklearn environment; the XLSX reader requires no Excel package. For an explicitly authorized live experiment, configure pinned images/private model access per RQ2/README.md and use run.mjs --package A --scenario A --run --model MODEL (or B/B,ambig/A). Defaults are30minutes,2CPUs,4GiB with RQ2/.private run/workspace roots. No live or paid agent command was launched here. Baseline code refuses an existing experiment destination; preserve the recorded build and artifacts when reproducing.

Artifacts: STATUS.json; construction.lock.json; sources/{task.json,public-review.txt}; packages-final/researcher-only/{BUILD,case-card,checks,consequences}.json; packages-final/researcher-only/runner-checks/latest.json; verification/leakage-and-reproduction.json; experiments/baseline-v1/{PLAN,selection-before-heldout,consequences}.json; all probabilities, predictions and dual scores.
