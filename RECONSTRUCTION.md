# Reconstruct data in a separate working tree

The released files are copied from the retained 50-case source snapshot. Preparation scripts and graders are unmodified. This folder contains no observations or held-out answers, so grading a real submission requires data reconstruction first.

## Workflow

1. Find the case with `python3 release.py list` or `python3 release.py show 001`.
2. Follow DATA_ACCESS.md. Accept the actual source's terms and download its inputs outside this folder. FLARES additionally uses the pinned organizer/RUN-AS sources in the acquisition receipts. Preserve archived ZIPs; extract them if the case expects a directory layout.
3. Install the original preparation dependencies listed in copied requirements and case documentation. Python 3.11, Node and the Python scientific stack are commonly needed. Additional cases use Pillow, PyArrow, OpenCV, h5py or trimesh. No environment or credentials are included.
4. Plan and then prepare a separate copy:

```bash
python3 release.py prepare 001 --plan --work-dir /path/to/ambig-ds-working --data-root /path/to/ambig-ds-data
python3 release.py prepare 001 --execute --work-dir /path/to/ambig-ds-working --data-root /path/to/ambig-ds-data --raw-data /path/to/extracted/filament-data
```

`prepare --execute` restores the source files into their original internal layout in a fresh working directory using the manifest mapping, points the documented raw location at the external download directory, and calls the original builder with a fresh `packages-reconstructed` output under the copied case directory. Keeping this location is necessary because the original adapters find the construction lock and runner code through their parent directories. It never overwrites the release's template package. Use `--builder-args` for case-specific options such as a reader Python or screening-run path. Several source archives need further subdirectory layout or supplementary files; inspect the original case README and script.

See [PREPARATION_STATUS.md](PREPARATION_STATUS.md) for the affected cases and exact missing-material paths.

## Historical construction gates

The original research builders sometimes require **more than the raw competition download**: frozen source reviews, split/acquisition receipts, evaluator notebooks, cached taxonomy, data-inspection files, or earlier study artifacts whose hashes were locked. The release keeps code and non-observational construction metadata. It intentionally omits observation-bearing JSON, private references, derived data and historical prediction CSVs.

`preparation_dependencies.json` lists every locked material absent from this release. `omitted_source_files.jsonl` provides original relative paths, sizes and hashes for omitted files available in the source snapshot. An entry in this list is an external/reconstruction prerequisite, not a missing grader or prompt. These dependencies must be obtained under the original terms or regenerated using the retained research code. No new end-to-end 50-case reconstruction from fresh downloads has been claimed. Do not bypass source checks or relabel an altered build as the retained benchmark.

## After preparation

The fresh package contains public inputs and private grading references. Run it through the release helper, which selects one of the paper's three instruction conditions and sets the 30-minute budget:

```bash
python3 release.py run 001 --package ambig --scenario A --condition none --mode check --execute --work-dir /path/to/ambig-ds-working
python3 release.py run 001 --package ambig --scenario A --condition evaluation --mode run --model MODEL --execute --work-dir /path/to/ambig-ds-working
```

The helper calls the package's original `run.mjs`; pass `--package-dir` if the package was written somewhere other than the default `packages-reconstructed` output. Calling `run.mjs` directly uses the runner's 15-minute default and cannot select the evaluation-specific invitation by name; see [PROMPT_PROTOCOL.md](PROMPT_PROTOCOL.md).

Use the fresh package's own grader CLI for local scoring. Inspect `private/grade_A.py`, `private/grade_B.py`, and `private/grader.py`; argument contracts vary across cases. Keep grading references and clarification cards outside the evaluated agent's workspace.

## Evaluated revisions

There are 50 cases, each with exactly one package. Case 034 (Metafood) is the 30-minute build (`packages-ready-20261026-30min`). The paper's first repetition of Metafood ran on an earlier build that differed only in its execution budget (15 minutes); that build is not part of this release. `cases.jsonl` records each case's package root.
