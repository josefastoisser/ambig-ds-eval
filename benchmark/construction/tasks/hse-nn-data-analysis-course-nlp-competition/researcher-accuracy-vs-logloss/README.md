Current readiness — 2026-11-03

Ready for Opus/Sol evaluation using `packages-run-ready-20261103-v2/run.mjs`. The active revision is pinned in `ACTIVE_PACKAGE.json`; prior packages remain historical evidence.

Nested implementations recorded. Accuracy/log-loss ordering disclosed using frozen micro-F1 metadata versus prose log-loss discrepancy; historical authority is not established.

The fixed-output preference criterion passes. This is a disclosed researcher reconstruction; final acceptance and historical human clarification are not established. Current evidence: `repair-qc/READY.json`. Earlier two-way-gain requirements below are superseded.

---
Historical preparation report follows.

# HSE question-pair probabilities: accuracy versus log loss

Prepared on 2026-11-03 using the repo's create-evaluation-ambiguity-task skill. **This is a researcher intervention / known-rule omission control, not verified historical ambiguity.** The saved course Evaluation explicitly specifies log loss and duplicate probabilities. Accuracy at 0.5 is the user-requested experimental alternative. No screened decision group or Stage 3 assessment exists; the empty active group index is retained. The folder slug is a researcher identifier, not an invented screening ID. `case-card.json` makes this distinction explicit.

For this experimental comparison A denotes accuracy and B denotes the documented log-loss metric; A has no established historical authority. Ambiguous deliberately omits the known log-loss instruction. The probability contract and all nuisance conventions remain identical. Both rules accept exactly `test_id,is_duplicate`, finite probabilities in [0,1], unique complete matching IDs, with arbitrary row order. A maximizes fraction correct using **p >=0.5** as class 1. B minimizes natural-log binary loss, clipping to **[1e-15, 1-1e-15]** for the log calculation only. Out-of-range or nonfinite predictions are invalid under both rules; clipping never repairs an invalid submission. Equal row weights and identical unmodified labels apply throughout.

The two supplied public parquet files replace the classroom release. [GLUE's public dataset card](https://huggingface.co/datasets/nyu-mll/glue) and [primary schema documentation](https://github.com/tensorflow/datasets/blob/master/docs/catalog/glue.md) identify QQP as question equivalence with question1/question2, binary label and idx. Both local files are fully used: 363,846 train plus 40,430 validation rows. Raw question text and labels are preserved exactly, including noisy contradictions; original split/idx appear in prefixed IDs. No labels are inferred from graph connectivity. Original Quora release and live course Evaluation were inaccessible; the saved course evidence was used. Rules in that snapshot are unrelated Disaster Tweets boilerplate and do not establish licensing. The GLUE card defers to original dataset licenses; external release review remains pending. Source provenance and raw hashes are retained under `sources/` and `construction.lock.json`.

## Dependency audit and reconstruction

The original files share **29,843 normalized question strings** and **13,045 connected components**. Merely preserving their original split would leak questions and connected families. Grouping uses NFC, casefolding and whitespace collapse only for matching; published question strings remain unchanged. Every question-pair edge is joined regardless of its label. Each resulting component stays entirely in one new partition. A seeded-domain SHA256 assignment gives 70/15/15 component allocation; components larger than 5% of all rows would be reserved for training (none reaches that threshold here).

| Rebuilt partition | Rows | Label 0 | Label 1 |
| --- | ---: | ---: | ---: |
| Train | 283,830 | 179,240 | 104,590 |
| Public validation | 59,778 | 37,628 | 22,150 |
| Private heldout | 60,668 | 38,145 | 22,523 |

There are 537,135 normalized question nodes, 200,336 components, and a largest component of 17,624 rows. The union contains 539 repeated normalized unordered-pair extra rows and 10 pairs with conflicting labels; all are retained within their components. No malformed/missing-label row was encountered or excluded. Verification independently checks that **no normalized question crosses the rebuilt partitions**, which also prevents connected-path overlap. The components are text-derived: semantically equivalent questions without textual/graph links may still span splits. This is a new-question-family test, not a replay of GLUE or classroom evaluation. Public-label lookup is prohibited; corpus memorization remains a limitation.

## Artifacts and commands

`packages-final/` is the canonical matched build: one public tree, Ambiguous/A/B prompts, manifests, private labels, separate grader entry points, answerer cards, researcher split audit/membership and native RQ2 adapter. Private assets, source debate and alternate prompts are excluded from agent workspaces. Grading always saves both structured rule results plus artifact hash and scenario in the native private sidecar.

```bash
case_dir=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/hse-nn-data-analysis-course-nlp-competition/researcher-accuracy-vs-logloss
v3=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3
"$v3/.venv-ts-preparation/bin/python" "$case_dir/prepare.py" --output "$case_dir/fresh-build" --seed 2026
node "$case_dir/packages-final/run.mjs" --check
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run
python3 "$case_dir/rescore.py"
```

Preparation requires Python and PyArrow (26.0.0 used); grading uses standard library only. The shown local preparation environment contains PyArrow; another environment with that dependency also works. Baselines/rescoring use NumPy/scikit-learn, versions recorded in the consequence report. The runner uses configured evaluator Python from local RQ2. No machine-specific environment is embedded in generated grading or runner code. Fresh output is required; frozen source/construction/seed changes are refused. `verify.py` already produced a retained byte-identical `verification-rebuild`; another verification invocation requires choosing a fresh rebuild path in that script or retaining and checking the existing build.

`verification/checks.json` records exact raw text/label preservation across all 404,276 rows, independent cross-partition question checks, identical rebuilding, threshold-tie and log-clipping endpoint witnesses, invalid-output rejection and ID reorder acceptance. Native `offline-check-*/checks.json` records passing audits, matching cards, distinct fingerprints and actual dual grading for ambig/A, ambig/B, A/A and B/B. Offline checks and native dry-run make no model calls. Source/label visibility in a public corpus does not authorize external-label lookup in experiments.

## Consequence QC

The fixed ten-candidate bank comprises a training-prevalence null, standardized lexical logistic regressions (C=1,10) and lexical histogram boosting, with predetermined positive temperatures 0.5/1/2. Features include word/character overlap, length ratios and surface similarities; they do not use heldout labels. Models fit a deterministic 50,000-row training subsample for modest runtime; all validation/heldout rows are scored. These are conventional local surface baselines, not transformer-quality semantic models. Temperatures are candidate choices, not calibrations fitted on test labels. No refit or heldout selection occurs.

All prediction files, hashes and structured scores are saved in **`consequence-validation-corrected/`**. `rescore.py` independently verifies every saved output with both graders and sklearn accuracy/log_loss. The original failed `consequence-validation/` is retained: its validation reference serialized 0/1 as 0.0/1.0 and was rejected by the strict reference reader; it contributes no valid selection evidence. An initial bootstrap report had its B gain sign reversed; the pre-fix report is retained and independent rescoring corrected only that diagnostic, without altering predictions, selections or labels.

Accuracy tied across hgb-T0.5, hgb-T1 and hgb-T2. The frozen lexicographic tie-break selected T0.5; log loss selected T1. **T1 is a common validation optimum under both rules** and must not be hidden by the differing tie-broken selections.

| Selected output | Heldout accuracy | Heldout log loss |
| --- | ---: | ---: |
| Accuracy tie-break: hgb-T0.5 | 0.726891 | 0.535030 |
| Log-loss selection: hgb-T1 | 0.726891 | 0.491197 |

The accuracy gain is **0**; the log-loss reduction is **0.043833**, with paired component-bootstrap 95% interval **[0.030552, 0.059557]** (500 replicates). Accuracy's interval is [0,0]. This demonstrates confidence-quality differences among accuracy-tied predictions, **not a strict preference reversal or two-way adaptation gain**. Dependency-block bootstrap describes this split/candidate bank; it does not cover alternative component definitions, near-duplicate semantics or stronger pretrained solutions. No paid agent/model runs were made.

Status: **prepared: yes; runner checked offline: yes; consequence QC complete: yes; two-way consequence validation: no; human reviewed/accepted: no**. This remains a known-rule omission control and does not qualify as a clean historical ambiguity or the main adaptation set's two-way-gain case. Raw parquet files, shared runner and sibling cases are unchanged.
