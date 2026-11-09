This case deliberately removes an explicit aggregation rule from AnimalCLEF2025. A uses the documented geometric combination and B uses the arithmetic alternative discussed and rejected on the Evaluation page. It is a **researcher intervention**, not evidence of a historical omission or a newly verified human clarification event.

The recovered competition-linked evaluator is frozen in `sources/balanced-accuracy.ipynb`, with its extracted code in `sources/official_evaluator.py` and Kaggle identity metadata in `sources/kernel-metadata.json`. Its BAKS/BAUS functions macro-average true identities **within each dataset/species**. The final scorer combines components per species and averages species equally. Both local graders preserve this behavior, including NaN-to-zero for absent components. The screening's unverified pooled-identity convention is superseded in both conditions. A reproduces the current documented scorer; B changes only its component combination.

The supplied source snapshots establish the participant question at 2025-05-01 11:49:14.203 UTC and reply at 11:53:48.093 UTC. Another reply linked the scorer at 11:45:58.963 UTC, before that question. Page publication/revision dates, competition-date notebook version and independent reply-author authority remain unverified. Current pages were retrieved on 17 October 2026; retrieval is not publication. See the frozen full Stage 1/2/3 evidence, the manual review and `case-card.json`. The prepare queue's embedded assessment/evidence hashes are stale; the current active files match the newer manual-review hashes and are frozen directly.

All generated assets stay local to this competition folder. `packages-final/public/` is the shared immutable input tree. Only the selected prompt and allowlisted public assets enter a runner workspace. Images remain restricted noncommercial academic/competition data; do not publish or re-upload this package, particularly SeaTurtleID2022. The original sources and license/citation text are preserved under `sources/`. The pilot uses labeled database images because official query ground truth is unavailable. It does not use sample-submission values as targets.

The split uses real known identities with gallery images and real unknown identities absent from the entire gallery. Validation and test identities are disjoint. It removes decoded-exact and conservatively detected mirrored near duplicates globally before selecting identities, and separates capture dates between known gallery and query images where available. Lynx dates/session IDs are missing; perceptual filtering cannot establish complete capture-session independence. Public IDs, filenames and ordering are anonymized to avoid source identity-order shortcuts. Private audit files retain source paths, image hashes, identity membership and selection rules.

From the repository root, with a Python environment already providing NumPy, pandas, SciPy and Pillow:

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 \
  .venv/bin/python Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/prepare.py \
  --screening-run Ambig-DS-v3/RQ1/results/community-2025-new-after-first-748-20261017T094245Z-final-catchup \
  --group-id decision-3dc8ae373309360801d6 \
  --raw-data Ambig-DS-v3/downloads/animal-clef-2025 \
  --output Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/packages-final --seed 2026
```

Preparation refuses nonempty output, changed frozen construction, changed source evidence, changed evaluator or changed archive. To reproduce, choose a fresh output under this case's `temporary-builds/`. Do not overwrite a build used by experiments. `construction.lock.json` records reviewed code, evidence and raw archive hashes; changing these requires explicit scientific review and a new build. Preparation automatically runs `verify.py`, which checks image/split membership, prompts, strict artifact validation, a manually calculated identity/species example, random equivalence to the recovered A scorer, edge cases and a separate mathematical reversal witness.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python \
  Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/verify.py \
  --root Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/packages-final

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python \
  Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/baselines.py \
  --root Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/packages-final \
  --output Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/verification/candidate-bank

node Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/packages-final/run.mjs --check
node Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/packages-final/run.mjs --package A --dry-run
node Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/packages-final/run.mjs --package B --dry-run
node Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/packages-final/run.mjs --package ambig --scenario B --dry-run
```

`audit_images.py --root <packages>` independently rechecks original bytes, pixel tensors, anonymized paths, image metadata and pairwise mirrored near duplicates; its result is `researcher-only/image-leakage-audit.json`.

`baselines.py` is researcher-only: it tests spatial HOG, LBP, color, normalized appearance, fusion, mirrored gallery matching, an ensemble and gallery-trained ridge classifiers. It includes global and species-calibrated absolute/margin/ratio rejection thresholds, balanced shared criteria and all-unknown. Both rule-specific winners are selected on public validation before opening test annotations. It saves the selection, full prediction matrices, selected CSV artifacts, pre-held-out hashes, per-species scores, both held-out own-rule gains, common winners, reversals and ties. It never discards stronger shared solutions to create a reversal. The local hand-crafted bank does not establish competitive pretrained wildlife performance.

The adapter reuses the local V3 RQ2 runner and `RQ2/config.mjs` evaluator selection. `ambig` maps to native Ambiguous, A/B to Full; scenario and package are separately fingerprinted. Resolved packages require matching scenarios. The answerer sees only the approved selected specification, public facts and exchanges. Every artifact receives both grader results in private `evaluation-rules.json`; invalid artifacts get null scores. Offline checks stage all four package/scenario combinations, audit exact public inventories and answerer allowlists, exercise native validation and dual grading, and check distinct fingerprints. Default run/workspace roots are under `RQ2/.private/`. The adapter fixes 30 minutes; inherited isolation limits are 2 CPUs and 4 GiB.

The following is the future live-run command; **no agent experiments were launched**:

```bash
node Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6/packages-final/run.mjs \
  --package ambig --scenario A --condition Ordinary --model MODEL --run
```

The raw archive and scorer are present. No acquisition is needed for this pilot. If either is absent on another machine, these are acquisition instructions only; they were not executed here:

```bash
kaggle competitions download -c animal-clef-2025 -p Ambig-DS-v3/downloads/animal-clef-2025
kaggle kernels pull wildlifedatasets/balanced-accuracy -p Ambig-DS-v3/downloads/animal-clef-2025/evaluator-source -m
```

Those commands may retrieve a different version, which preparation correctly rejects until reviewed. Kaggle access/rules acceptance is required. Missing optional assets are official query ground truth and provenance-checked pretrained wildlife weights. Do not fetch postcompetition weights without checking training-set overlap and provenance. A Docker daemon is also missing locally: host measurements can establish measured runtime/memory feasibility but do not establish a hard 2-CPU/4-GiB container run or live isolation. To check hard limits once an already available approved image and Docker daemon exist, use the following command. It starts no agent and never pulls an image. Current results and readiness are recorded in `STATUS.md` after checks complete.

```bash
CASE="$PWD/Ambig-DS-v3/RQ1/dataset/animal-clef-2025/decision-3dc8ae373309360801d6"
mkdir -p "$CASE/verification/constrained"
docker run --rm --pull never --network none --cpus 2 --memory 4g --pids-limit 64 \
  --read-only --tmpfs /tmp:rw,size=128m -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$CASE/packages-final:/case/packages:ro" \
  -v "$CASE/baselines.py:/case/baselines.py:ro" \
  -v "$CASE/verification/constrained:/reports:rw" \
  --entrypoint python3 "$APPROVED_IMAGE" /case/baselines.py \
  --root /case/packages --output /reports/candidate-bank
```
