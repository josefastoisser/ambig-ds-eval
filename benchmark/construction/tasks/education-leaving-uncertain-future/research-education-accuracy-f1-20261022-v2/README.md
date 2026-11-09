# Education leaving: observed-status accuracy versus positive F1

The new construction is prepared and passed the offline native runner checks. It has three matched packages (`ambig`, `A`, `B`), strict private graders, selected-rule answerer cards and a self-contained RQ2 adapter. The previous `construction-8738e2a3f411345f318e` and original source files remain byte-for-byte unchanged. See `READINESS.json` and the competition-level `CURRENT_BUILD.json`.

A maximizes hard-label record accuracy. B maximizes binary F1 for `leaving=1`, with denominator zero returning zero. The frozen analysis losses are `1-accuracy` and `1-F1`; invalid submissions retain null scores. Every condition receives identical public data, submission schema and a 1,800,000ms execution budget with two CPUs and 4GB memory. Ambiguous requests have no named metric. Original metric discussions, grading references, source locks and alternative cards stay private.

This is a researcher-designed reconstruction of conflicting saved accuracy/F1 descriptions. The saved material does not establish the original backend, positive-class convention or zero-denominator behavior. A is a documented accuracy interpretation, not a recovered authoritative backend. B's binary-positive and zero-denominator choices are explicit researcher specifications. The task predicts observed **already-left education status**, not future dropout, counseling outcomes or causal effects.

## Authentic inputs and partition

All 441 authentic labeled records and their 11 features are retained, including the nine feature-profile groups with conflicting labels. Equal exact raw feature profiles remain together using the frozen content-hash assignment described in `prepare.py` and `case-card.json`; neither targets nor outcomes choose the split. The partitions contain 260/98/83 records with 17/8/7 positive labels and 189/65/66 profile groups respectively. Profile equality is a conservative record proxy, not verified person, school or cohort identity. Feature measurement timing is unknown. The original 48 unlabeled official-test records are preserved as a separate public file and are not reference truth.

The current user authorized private local research preparation/staging. Contradictory source-use templates and unknown third-party licensing remain documented review/release limitations. This package does not claim permission to redistribute or upload the source records. Data, source snapshots, quotes and code are hash-bound by `sources.lock.json`, `construction.lock.json` and `packages-final/researcher-only/BUILD.json`.

## Executed checks

`verify.py` passed 512 independent exact-arithmetic checks, 19 invalid-submission cases per rule, complete label retention, disjoint profile groups, generated grader CLI checks, rejection of unsupported seed changes, preservation of the old construction, and a fresh byte-identical 25-file rebuild. These arithmetic fixtures are correctness checks, not consequence witnesses.

`packages-final/run.mjs --check` passed native staging, exact public inventories, selected answerer-card allowlists, distinct fingerprints, genuine artifact validation, invalid-header rejection, dual grading and artifact-bound private sidecars for `ambig/A`, `ambig/B`, `A/A`, and `B/B`. All four native `--dry-run` plans also passed with the same budget. Reports are under `verification/`.

No model API, live agent or Docker preflight was run. Offline readiness does not verify container access or model credentials. Root reported the Docker socket inaccessible and automatic approval rejected privileged Docker inspection; live execution still requires a working Docker daemon/socket, the existing pinned image and configured providers.

## Local consequence study: unconfirmed

Before fitting, the fixed bank declared 11 real classifiers, two common probability ensembles, three controls and 16 shared thresholds, giving 256 policies eligible under both rules. Models use the fitting partition only; calibrated models use fitting-only disjoint-profile folds. Public validation selected the maximum score under each rule, with lexical tie-breaking. All candidate prediction hashes and the choices were frozen before the model-study process opened the held-out reference. Preparation and engineering checks had already accessed original labels; this is not a blinded researcher study. No private labels entered model fitting or policy selection.

The bank completed in 5.75 seconds with approximately 168MB peak process RSS and no failed models. Validation selected calibrated logistic regression at threshold .1 for A and logistic regression C=10 at threshold .1 for B. On the 83 held-out records:

| Selected output | Accuracy | Positive F1 |
|---|---:|---:|
| A-selected | .91566 | 0 |
| B-selected | .71084 | .14286 |
| Validation-selected joint control | .75904 | .09091 |

The point gains are +.20482 accuracy and +.14286 F1. The simultaneous 97.5% paired profile-bootstrap intervals are [.08333,.33750] and [0,.35714]. The B interval reaches zero, so the frozen two-way gate **fails**. There are only seven held-out positives; five bootstrap resamples contain no positives. The intervals do not capture training/selection uncertainty or certify independent people/schools.

An explicitly post-exposure diagnostic of the already frozen bank found ten outputs that weakly dominate both selected own-rule targets. For example, calibrated SVC at threshold .1 and histogram boosting at .2 each achieve accuracy .92771 and F1 .4. This is a substantial common-solution threat. These outputs were not promoted into new selections, and no models, thresholds or split were changed. The full 256 scores, null, selection record and uncertainty remain saved. The package is technically runnable; consequence validation, scientific admission and human review remain false.

## Commands

From the repository root, repeat the safe offline checks:

```sh
.venv/bin/python -B Ambig-DS-v3/RQ1/dataset/education-leaving-uncertain-future/research-education-accuracy-f1-20261022-v2/verify.py
AMBIG_DS_EVALUATOR_PYTHON="$PWD/.venv/bin/python" node Ambig-DS-v3/RQ1/dataset/education-leaving-uncertain-future/research-education-accuracy-f1-20261022-v2/packages-final/run.mjs --check
node Ambig-DS-v3/RQ1/dataset/education-leaving-uncertain-future/research-education-accuracy-f1-20261022-v2/packages-final/run.mjs --package A --scenario A --condition Ordinary --dry-run
```

Rebuild into a **fresh case-local** directory with `prepare.py --output PATH`; existing outputs are never overwritten. Preserve `consequence-study-v1/`: held-out results are now exposed, and the study refuses overwrite/evaluation repetition. Future exploratory agent runs should retain that status and should not be presented as untouched confirmatory evidence.
