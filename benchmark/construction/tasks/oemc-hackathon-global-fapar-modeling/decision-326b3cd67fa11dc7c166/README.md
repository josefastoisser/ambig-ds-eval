# FAPAR: Median Absolute Error versus RMSE

Decision `decision-326b3cd67fa11dc7c166`, competition `oemc-hackathon-global-fapar-modeling`.

**Prepared; runner checked offline; empirical consequence check complete but nonqualifying for the main adaptation set; human review pending.** See [READINESS.json](READINESS.json), [the criteria review](QUALITY_REVIEW.md), and [the full baseline report](consequence-validation/REPORT.md). No paid agent/model calls or Docker executions were made.

The current official Evaluation snapshot explicitly specifies MedAE. A follows that documented metric identity; B is the RMSE alternative raised in discussion 437807. The author's competition authority, historical page version and contemporary evaluator configuration remain unverified. The saved reply confirms MedAE on 8 September 2023 at 09:18:11.043 UTC, but Stage 3 correctly records no verified historical clarification. This is a **researcher metric-omission intervention**, not a confirmed historical ambiguity example.

Ambiguous deliberately removes the current Evaluation metric sentence **and its entire displayed MedAE formula**. A supplies pooled MedAE, B supplies pooled RMSE. Only that resolution differs between prompts. All rows, weights, private labels, output rules, preprocessing and budgets are identical. Both errors minimize; the screening's negative maximizing score has equivalent ordering. MedAE averages the central two absolute errors for even row counts. Neither grader clips, normalizes, filters rows, or aggregates over station scores.

## Evidence and adaptations

[case-card.json](case-card.json) records authority, source dates, all adaptations, agent access and shared conventions. [sources/assessment.json](sources/assessment.json) is this exact group's full Stage 3 assessment; [sources/evidence.json](sources/evidence.json) preserves the original task-page and discussion texts. Active Stage 2 groups and the exact progress row are frozen too. This active run had no `preparation_queues` directory, so its current group index/progress supplied the entry point. Historical `versions/` were not substituted.

[sources/source-audit.json](sources/source-audit.json) records new web inspection of the linked GitLab notebook and [Zenodo v1](https://zenodo.org/records/8306613). Local full-file HTTP acquisition was unavailable, so the audit distinguishes rendered inspection from downloading complete sources. Both short links and live Kaggle Evaluation access failed; slides, historical versions and organizer permissions are not claimed inspected. The notebook supplies a baseline, not an official evaluator. The reply's mislabeled RMSE example was MSE; its follow-up correctly takes a square root. CV/LB population differences and later station-wise LOGO scores do not establish a metric reversal.

The ZIP remains unchanged in `RQ1/data/downloads-2022-2023/oemc-hackathon-global-fapar-modeling/`. All three CSV bytes match the MD5s published on Zenodo v1. The record licenses the data CC BY 4.0; public attribution identifies the creators and changes. Rebuild from the preserved ZIP, or obtain the byte-identical `train.csv`, `test.csv`, and `sample_submission.csv` from that version and store them in a ZIP with those three root names. Preparation makes no network requests.

The original train has 3,461 measured targets and 46 stations. Static terrain features are constant within station; several IDs share the complete terrain tuple. A target-independent split conservatively keeps these IDs together, without claiming verified physical collocation. SHA256 ordering with seed 2026 gives 20/6/6 groups: 2,443 fitting rows, 518 labeled validation rows, and 500 heldout rows (30/9/7 stations). Every original label appears exactly once across these partitions. All monthly observations stay within their station group. There is no year/full timestamp, so this tests unseen station groups and does not establish future-time forecasting or independence from wider spatial correlation.

Original test annotations are unavailable. Scored `test.csv` therefore comes from heldout original train rows, with original targets privately retained. Raw test and sample are byte-preserved as `original_test.csv` and `original_sample_submission.csv`, explicitly auxiliary/unscored. Their sample values are never used as labels. Local sample predictions are constant 0.5 format placeholders. The actual original test has 35 columns, correcting the page's 34-column typo. All 32 covariates retain their values and spellings. No invented dataset labels or target-dependent exclusions were introduced.

## Files and isolation

`packages-final/public/` is the single canonical public tree: train, validation, scored test/sample, original test/sample, feature documentation and attribution. Conditions have private control manifests and their respective prompts. `private/` contains unchanged heldout labels, shared grading implementation, distinct `grade_A.py` / `grade_B.py` entry points, and two answerer cards. `researcher-only/` contains the frozen case card, sources audit, membership, hashes and build-time status. `run.mjs` is generated from retained `adapter.mjs`; graders are generated from retained `grader.py`.

Only the selected prompt and allowlisted shared public files reach the workspace. Manifests, split membership, heldout labels, graders, source debate, alternate prompts, answerer cards and results are excluded. Native RQ2 answerer context receives only the selected specification and public facts. Access to the original Evaluation page would resolve the omission; its content is not supplied in the controlled workspace.

Construction inputs and code are frozen in `construction.lock.json`. Preparation rejects changed evidence, a changed group/seed/ZIP and existing output. Never overwrite canonical builds or baseline evidence. `BUILD.json` is an immutable build-time record; later actual readiness is in `READINESS.json`, rather than rewriting an experiment-referenced build. The adapter's inherited final dry-run `scientificReadiness` boolean mirrors technical execution capability only; it does not establish scientific admission. `QUALITY_REVIEW.md` records this naming limitation.

## Reproduce and run

Commands below run from the repository workspace root. `prepare.py` itself works from any working directory; use an absolute script path when elsewhere. The default original screening run, ZIP, stable group and seed are frozen. `--screening-run`, `--raw-data`, `--group-id`, `--seed` and `--output` are also supported; altered input hashes require review.

```bash
CASE=Ambig-DS-v3/RQ1/dataset/oemc-hackathon-global-fapar-modeling/decision-326b3cd67fa11dc7c166

# Canonical build already exists. Use fresh output for reproduction.
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/prepare.py" --output "$CASE/verification-temporary/rebuild-new"
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/verify_retained.py"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/packages-final/run.mjs" --package A --dry-run
node "$CASE/packages-final/run.mjs" --package B --dry-run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run

# Modest local baselines; needs requirements-baselines.txt. Fresh output required.
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/baselines.py" --output "$CASE/consequence-reproduction-new"

# Future live execution only when authorized and RQ2 model/image setup exists:
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --condition Ordinary --model MODEL --run
```

Runner options include `--package ambig|A|B`, `--scenario A|B`, `--condition`, `--model`, `--runs-root`, `--workspace-root`, and `--root`. Ambiguous defaults to A; resolved packages require their matching scenario. Native variants are Ambiguous / Full. Identity and scenario enter control records, fingerprints and attempt IDs. Every artifact receives both structured grades in private `evaluation-rules.json` with its SHA256; the native outcome uses the selected rule with direction minimize. Missing/invalid submissions are failed/null, never numerical zero. The adapter reuses local RQ2 isolation, recording, questions, budget and exports; evaluator Python comes from `RQ2/config.mjs`. Default runs/workspaces are under `RQ2/.private/`. Default equal budget: 30 minutes, two CPUs, 4 GiB, four interactions. Live isolation and model access were not exercised.

## Verification and consequence status

The independent checks pass: byte-identical rebuild, exact target provenance, station/terrain/ID disjointness, matched prompts, independent sklearn metric oracles, mathematical witness, even median, perfect zero, reordered IDs, BOM, large finite errors, ten invalid-submission cases, and five preparation guards. `verify.py`'s body completed, but automatic cleanup encountered managed filesystem directory-removal denial. `verify_retained.py` runs the same frozen checks and deliberately retains temporary fixtures; its successful report is `verification/offline-f1feee2e69.json`. Original code, lock and canonical build were preserved. No package tests were weakened.

`verification/temporary-staging-yIKzNl/adapter-check.json` records all four package/scenario mappings passing actual staging, privacy/context audits, distinct fingerprints, native artifact validation, invalid rejection and dual grading. Temporary fixture/staging trees are clearly marked and retained with their reports. Source/experiment artifacts were not deleted.

Ten fixed regressors were selected under A/B on the **same** public validation set. Fixed heldout outputs show a reversal: A selects random forest (MedAE **0.065402**, RMSE **0.367508**); B selects squared-error boosting (MedAE **0.067886**, RMSE **0.270338**). The MedAE gain is only 0.002484 (3.66%), below the predeclared meaningful-gain threshold. Both paired cluster-bootstrap gain intervals include zero (only six heldout groups). Thus empirical cross-scoring is complete, but the case **does not pass** meaningful, uncertainty-supported two-way gains. All candidates, 45 comparisons, nulls/non-reversals, structured scores, selection records, hashes and uncertainty are retained in `consequence-validation/`. No candidate or split was revised after opening heldout labels. Human review and historical fidelity remain unresolved; the observed reversal alone does not establish dataset acceptance.
