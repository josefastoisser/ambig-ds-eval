Prepared and offline runner-checked. **No two-sided held-out own-rule advantage was established.** Final human acceptance, the complete original evaluator and hard container resource verification remain pending. No downloads, agent experiments or model/answerer API calls occurred.

This is a controlled omission of an explicit current 2× female-ADHD rule. A doubles true female-ADHD reference rows in both target calculations; B uses unit weights. Both use positive-class binary F1 with label 1, zero denominator 0, and the equal mean of the two targets. The common binary convention is source grounded but researcher selected: the supplied original evaluator/workshop/image assets cannot verify it as Kaggle's complete deployed rule. The original Stage3 class-support averaging was not copied. Authority, source dates, current-page versus historical uncertainty, and the deliberate omission are documented in `case-card.json` and `source-verification.json`.

`packages-final/` contains a single shared public tree with all 27 metadata and 19,900 connectome features from TRAIN_NEW. Participant IDs are unique and disjoint across train/validation/test; no duplicate connectome vectors were found. The 60/20/20 participant split shares the audited split of the related class-averaging case and is not independent data. Families cannot be separated because their identifiers are absent; sites overlap. The split estimates new participants at represented sites. Source rules and local-only restrictions are retained; no raw or generated participant data were redistributed.

| Partition | Participants | Male non-ADHD | Female non-ADHD | Male ADHD | Female ADHD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training | 727 | 129 | 100 | 348 | 150 |
| Public validation | 243 | 44 | 33 | 116 | 50 |
| Held-out | 243 | 43 | 33 | 117 | 50 |

Only training/validation CSVs carry labels. Test CSV/NPZ inputs carry neither true labels, subgroup membership nor scoring weights. Training weights use training true labels only. Imputers, encoders and scalers fit training data only; model/threshold selection uses public validation only. Every inference policy uses features, trained parameters and one fixed global threshold per target. Private references are first read by the prediction/selection study only after choices and all validation/test probabilities have been saved and hashed. `finalize.py` independently verifies those hashes, reconstructs all validation choices, rebuilds selected predictions without private labels and cross-scores them using both private graders. Preparation and separate grader self-tests may inspect references; they do not feed them into inference.

The frozen bank has 24 fitted model configurations, four probability blends and three constant baselines. Uniform and true-female-ADHD 2× training weights are paired across credible metadata/full-connectome logistic models, class-balanced alternatives, histogram boosting and ExtraTrees. Each target can independently choose any probability model at 33 thresholds from .1 to .9: **1,023 policies per target, 1,046,529 joint outputs**. No common solution or negative result was removed. There was no post-hold-out retuning or refitting.

Both rules selected ADHD from `logistic_meta_C0.1_none_trainw2` at threshold .625. A selected Sex_F from `logistic_all_C0.01_trainw1` at .375; B selected `logistic_all_C1_trainw1` at .275. All selection used public validation.

| Validation-selected output | Validation A | Validation B | Held-out A | Held-out B |
| --- | ---: | ---: | ---: | ---: |
| A-selected | 0.805187 | 0.757240 | 0.763082 | 0.721520 |
| B-selected | 0.804720 | 0.761569 | 0.745581 | 0.708608 |

The held-out own-rule gains are:

| Comparison | Gain | Conditional paired participant bootstrap 95% interval |
| --- | ---: | --- |
| A(A-selected) − A(B-selected) | **+0.017501** | [−0.004606, +0.041378] |
| B(B-selected) − B(A-selected) | **−0.012912** | [−0.032625, +0.005000] |

The A-selected output scores better under both held-out rules. Both intervals include zero. The negative B result is retained; this is not a two-sided held-out crossover. The 2,000 paired bootstrap draws condition on the fixed selected predictions and omit training, model-selection and split uncertainty. A single participant split does not establish a population or prompt/agent effect.

No joint output simultaneously maximized both public-validation metrics. Among single shared probability models with both thresholds fixed at .5, A selected all-positive (`constant_one`) on public validation: held-out A=.737697, B=.661918. B selected the weighted-training metadata logistic model at .5: held-out A=.669019, B=.636000. These include the strong trivial all-positive baseline and are retained alongside every fitted/blended shared model and different-model-per-target option. Across the 33 selected/fixed-.5 representative outputs, 25 strict ranking reversals were measured. These real-output preference changes do not replace the failed two-sided selected-gain result. A separately documented five-row mathematical witness is not empirical data evidence.

The local study completed in **51.45 seconds including startup**, with **792.3 MiB peak process RSS**. Its internal study timer was 48.13 seconds. The host watchdog enforced a 30-minute wall deadline and sampled a 4-GiB process peak-RSS ceiling every .1 seconds. Numerical libraries and estimator job settings were capped at two threads/jobs. This is measured host feasibility, not hard CPU affinity or a container memory limit. The existing runner supplies 2 CPUs/4 GiB and the adapter fixes 1,800,000 ms. Docker's daemon is unavailable locally; an explicit no-pull, no-network resource-check command appears in `MISSING_ASSETS.md`.

Verification passed: 100 independent scikit-learn arithmetic-oracle cases for the two local rules; explicit positive-class/zero-denominator/reference-weight boundary tests; an independent strict mathematical reversal; 11 invalid artifact types rejected by both graders with null scores; exact CSV/NPZ alignment and test-label exclusion; byte-identical reconstruction of public/private assets, prompts and generated adapter; four offline native package/scenario staging, answerer, validation, dual-score and fingerprint checks; four dry runs confirming the 30-minute plan; frozen probability/choice hashes and independent public-validation reselection; and both selected CSVs cross-scored under both graders.

Status: prepared=yes; offline runner-checked=yes; real-output consequences measured=yes; two-sided consequence-validated=no; final human-reviewed=no; deployed evaluator verified=no; host resource-feasible=yes; hard container/resource verification=no; agent experiments=0; downloads=0.

Commands and helper descriptions are in `README.md`; missing authority assets and acquisition instructions are in `MISSING_ASSETS.md`. Detailed results remain in `consequence-study/`, `consequence-study-resource.json`, `verification/final-audit.json`, and `packages-final/researcher-only/`. The complete reproducibility build is explicitly temporary. The original related case and raw ZIP were not changed.
