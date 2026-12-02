# Reconstruct data in a separate working tree

The released files are copied from the retained 50-case source snapshot. Preparation scripts and graders are unmodified. This folder contains no observations or held-out answers, so grading a real submission requires data reconstruction first.

## Workflow

```bash
pip install -r requirements-prepare.txt
python3 release.py doctor 001           # checks this machine and explains anything missing
python3 release.py reconstruct 001      # fetch -> prepare -> verify
```

`reconstruct` runs three commands you can also run separately:

1. `python3 release.py fetch 001` downloads and extracts the sources into `../ambig-ds-data/<source-id>/` and is safe to repeat. Kaggle sources need your account and an accepted rules page ([MANUAL_STEPS.md](MANUAL_STEPS.md)); if the host refuses, the command prints the exact link or the folder to place a manual download in. FLARES additionally uses pinned organizer repositories (see its receipts).
2. `python3 release.py prepare 001 --execute` restores the hash-locked source layout in `../ambig-ds-working` and runs the original builder, with the downloaded data linked in at the location the builder expects. It stops early, and lists the files, if the case needs locked inputs that are not distributed (see below). `--attempt-anyway` runs the builder regardless.
3. `python3 release.py verify 001` compares the rebuilt package with the release: the three prompts (hash), and every data and condition file whose hash the release records (the case's `researcher-only/BUILD.json`), then runs the package's offline check. The result is `FAITHFUL`, `PARTIAL` (prompts match but no data hashes are recorded for the case), `DIFFERS` or `MISSING`.

Install the pinned libraries before preparing: some builders split data with scikit-learn, and the split depends on its version (case 040, for example, gives a different split with scikit-learn 1.2 than with the recorded 1.9.1). `verify` says so when it finds differences and your libraries differ from the recorded ones.

Use `--data-root` and `--work-dir` to choose other folders (both must be outside this one), and `--plan` on `fetch` and `prepare` to preview without changing anything. Several source archives need extra layout or supplementary files; the case README and `prepare.py` describe them.

## Historical construction gates

The original research builders sometimes require **more than the raw competition download**: frozen source reviews, split/acquisition receipts, evaluator notebooks, cached taxonomy, data-inspection files, or earlier study artifacts whose hashes were locked. The release keeps code and non-observational construction metadata. It intentionally omits observation-bearing JSON, private references, derived data and historical prediction CSVs.

`preparation_dependencies.json` lists every locked material absent from this release. `omitted_source_files.jsonl` provides original relative paths, sizes and hashes for omitted files available in the source snapshot. An entry in this list is an external/reconstruction prerequisite, not a missing grader or prompt. These dependencies must be obtained under the original terms or regenerated using the retained research code. No new end-to-end 50-case reconstruction from fresh downloads has been claimed. Do not bypass source checks or relabel an altered build as the retained benchmark.

## After preparation

The fresh package contains public inputs and private grading references. Run it through the release helper, which selects one of the paper's three instruction conditions:

```bash
python3 release.py run 001 --package ambig --scenario A --condition none --mode check --execute --work-dir /path/to/ambig-ds-working
python3 release.py run 001 --package ambig --scenario A --condition evaluation --mode run --model MODEL --execute --work-dir /path/to/ambig-ds-working
```

The helper calls the package's original `run.mjs`; pass `--package-dir` if the package was written somewhere other than the default `packages-reconstructed` output. Calling `run.mjs` directly cannot select the evaluation-specific invitation by name; see [PROMPT_PROTOCOL.md](PROMPT_PROTOCOL.md).

Use the fresh package's own grader CLI for local scoring. Inspect `private/grade_A.py`, `private/grade_B.py`, and `private/grader.py`; argument contracts vary across cases. Keep grading references and clarification cards outside the evaluated agent's workspace.

## Evaluated revisions

There are 50 cases, each with exactly one package. `cases.jsonl` records each case's package root.
