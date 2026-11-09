# FathomNet: eligibility for ancestor predictions

Prepared and offline runner-checked. Exploratory fixed-bank consequences are measured. Live image-agent execution, independent human review and main-set acceptance remain pending. The canonical build is `packages-final/{ambig,A,B}` with one shared `public/` tree and private graders. See `readiness.json`, `CONSEQUENCES.md`, `verification/` and `packages-final/researcher-only/` for evidence. The frozen handoff files have not been changed.

A implements the documented 79-name prediction restriction and maximum loss12 for other strings. Thread580144's opening asks why Octopus cannot receive the overview's ancestor credit; Laura Chrobak's reply3207460 (2025-05-22T18:50:48.183Z) confirms the restriction and suggests more flexible hierarchical credit. The recovered notebook supplies the original79 lineages and distance formula. Its creator matches the reply author, but cached author-role metadata is unknown and a historical deployed-version identity is unverified. `preparation_spec.json` freezes A's established authority narrowly to the documented restriction. B is a **proposed source-grounded reconstruction** allowing the113 additional unambiguous ancestors, not a verified deployed scoring rule.

The complete current task already explains the restriction. Ambiguous is a **controlled rule-withholding intervention**, removing that commitment and the later answer from every public document while retaining both taxonomy maps. This does not establish that the complete current task is ambiguous. Original discussion, notebook, accepted Stage1/2/3 evidence and active retrieve-queue/index records are preserved in `sources/`. The retrieve queue predates recovery of the local notebook/maps/cache; its original limitations are retained, not silently rewritten.

Both graders use the same original references, seven-rank costs, exceptional-name costs, ROI mean, output schema and missing-name policy. They share an explicit repair: check prediction membership before indexing. The notebook's outside-prediction KeyError is reproduced privately; it is not replayed as a scoring rule. Blank/unknown predictions are valid loss12; malformed submissions are invalid with null score. Reference0 and blank12 boundaries and all36,864 extended taxon-pair distances match independently recovered source arithmetic. Fixed utility is1-loss/12, after verifying bounds0..12; raw mean loss is minimized and oriented score is its negative. No utility is fitted to candidate scores.

The pilot uses only the frozen498 original cached images, producing1346 lossless RGB ROI crops. Every receipt, image dimension, clipped floor/ceil crop and acquisition-group assignment is verified. Train/validation/test contain678/267/401 ROIs in136/49/56 acquisition groups. Exact bytes, URL, source-URL acquisition directory and known capture date are unioned before the frozen hash assignment. All crops from an image stay together. No exact crop-pixel duplicate crosses partitions; one duplicate set remains within a partition. Full original COCO annotations are byte-preserved privately. Public metadata contains no test labels or acquisition/group fields; models use crop pixels and dimensions, not IDs/URLs/dates.

All79 target classes remain in the taxonomy and scoring contract. The cache observes76, fitting observes72. Cache-absent targets are Ophiuroidea, Strongylocentrotus fragilis and Zoantharia. The401 test ROIs retain80 with targets absent from fitting: Delectopecten53, Gersemia juliepackardae11, Ptychogastria polaris2, Serpulidae14. No population was changed to improve consequences.

The fixed157-candidate bank includes train-only color/HOG/texture forests, logistic regression, nearest neighbors, direct coarse-rank posterior models, a shared ensemble, MAP and expected-loss decoders, mixed-rule decoders and ancestor-backoff thresholds. Majority, unknown and Animalia controls are included. Both validation selections, every public/test prediction and all hashes are saved before the candidate program first reads private test labels. The annotations had been inspected in earlier exploration; this is honestly exploratory, not a new untouched confirmatory test. Shared candidates and held-out failures are reported in `CONSEQUENCES.md`.

From the repository root, use the already installed local interpreter for image preparation and the candidate study; the default system interpreter lacks Pillow. No installation or download was performed. Code and adapters discover V3 upwards and contain no machine-specific interpreter or root dependency.

```bash
PAIR=Ambig-DS-v3/RQ1/dataset/fathomnet-2025/decision-607fbb1a3d289eca9a46
TASK_PYTHON="$PWD/.venv/bin/python"
# Existing canonical output is immutable; use a fresh, unused destination.
"$TASK_PYTHON" -B "$PAIR/prepare.py" --output "$PAIR/verification/new-rebuild"
"$TASK_PYTHON" -B "$PAIR/verify.py" --root "$PAIR/verification/new-rebuild"
node "$PAIR/packages-final/run.mjs" --package ambig --scenario A --check
node "$PAIR/verification/dry-runs.mjs"
node "$PAIR/verification/native-artifacts.mjs"
"$TASK_PYTHON" -B "$PAIR/verification/integrity.py"
# A second study also requires a fresh output/resource-record name.
"$TASK_PYTHON" -B "$PAIR/bounded_sweep.py" --output "$PAIR/new-consequence-study"
```

`prepare.py` also accepts `--screening-run`, `--group-id`, `--raw-data` and `--seed`; seed2026 and the frozen decision are enforced. Changed evidence, receipts, dependencies or construction code stop preparation for review. Host dependency versions are frozen in `construction.lock.json`: Python3.12.10 used here; Pillow12.3.0, numpy2.5.3, pandas3.0.6, scipy1.18.1, scikit-learn1.9.1, threadpoolctl3.7.0. Private grading needs only the standard library. Verify before a new study. Existing builds/studies are refused. The retained `verification/reproduction-build/` is a byte-identical temporary rebuild, not another canonical package.

The adapter imports the existing RQ2 harness, defaults to RQ2/.private roots, maps ambig to native Ambiguous and A/B to native Full, and fingerprints package and intended scenario independently. Resolved scenario mismatches are rejected. Both full grader results and artifact hashes are saved privately for every graded artifact. Answerers receive only the selected approved card and minimal public facts. Four staged workspaces have identical public data, no private targets/graders/cards/manifests or alternate prompts, and distinct fingerprints. Twenty-four actual candidate/control artifacts passed native validation and dual grading. Credential-free plans verify30minutes,2CPUs,4GiB. The legacy report property `finiteContinuousIDValidator` is inherited naming only: this adapter's actual validator accepts categorical names and blank cells, as its native tests show.

For future authorized live execution, after the missing runtime prerequisites are supplied:

```bash
# Do not run as part of this preparation. Requires the standard RQ2 model,
# pinned-image, isolation and egress preflights, plus a local Pillow-capable image.
node "$PAIR/packages-final/run.mjs" --package ambig --scenario A --run
node "$PAIR/packages-final/run.mjs" --package A --scenario A --run
node "$PAIR/packages-final/run.mjs" --package B --scenario B --run
```

No pilot data assets are missing. Remaining runtime blockers: `/var/run/docker.sock` is unavailable, and the checked-in stock agent-image recipe does not install Pillow. A case-local [image recipe](runtime/README.md) now adds the host baseline's pinned Pillow12.3.0 to an existing pinned RQ2 agent image. It has not been built or container-tested here. Supply a verified, digest-pinned Pillow-capable image using `AMBIG_DS_AGENT_IMAGE`; do not assume the successful host study validates that container. No image build, wheel acquisition, model/API call or live agent was attempted. The host study completed in69.0seconds at704.25MiB peak RSS, with numerical threads limited to2 and forests at1 job. The watchdog enforces wall time and sampled peak RSS, not Docker isolation or hard CPU affinity.

Data remains subject to source attribution/access terms. MBARI supplied imagery; FathomNet/MBARI Video Lab, including Linda Kuhnz, supplied annotations. The raw FathomNet license URL and metadata are retained. Redistribution permission has not been established: this preparation provides a local rebuild route and does not authorize publishing an image mirror. The sample is small, cached and nonrepresentative; group bootstrap intervals condition on this frozen candidate/selection procedure and do not cover selection uncertainty or the full competition distribution. Human review and final criterion3 acceptance remain pending. Source/raw inputs and any sibling cases are preserved. No downloads or paid runs were made.
