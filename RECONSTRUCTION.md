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

The fresh package contains public inputs and private grading references. Its original `run.mjs` supports offline package checks and model runs as documented in the copied runner contract. Use the package output directory printed by the preparation helper as `PACKAGE_ROOT`. The compatibility working tree uses the original internal paths; it differs from the descriptive public layout. For example:

```bash
node "$PACKAGE_ROOT/run.mjs" --check
node "$PACKAGE_ROOT/run.mjs" --package ambig --scenario A --dry-run
```

Use the fresh package's own grader CLI for local scoring. Inspect `private/grade_A.py`, `private/grade_B.py`, and `private/grader.py`; argument contracts vary across cases. Keep grading references and clarification cards outside the evaluated agent's workspace.

## Evaluated revisions

There are 50 logical cases and 52 retained package revisions, including FLAME and Metafood history. `cases.jsonl` records every retained root. The convenient `cases/NNN/prompts/` copies use that case's primary audited package. Package-local prompt files preserve alternate revisions.
