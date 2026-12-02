---
language:
- en
license: other
license_name: component-specific-notices
license_link: LICENSES.md
task_categories:
- other
tags:
- benchmark
- agents
- ambiguity
- evaluation
- data-science
configs:
- config_name: default
  data_files:
  - split: cases
    path: cases.jsonl
---

# Ambig-DS: 50-case code and prompt release

This repository contains the 50 retained evaluation-ambiguity cases from 42 source competitions: **150 primary prompts** (Ambiguous, Full A, Full B), local A/B graders, clarification answer cards, deterministic preparation source, adapter code, source/schema metadata and the shared evaluation runner. The 52 retained package revisions preserve the FLAME and Metafood revision history.

**Competition datasets are not distributed here.** Download the applicable source files yourself after accepting the source's rules/terms. Public-original replacement data for cases 035–043 are also excluded. There are no prepared train/validation/test tables, private answer tables, images, arrays, data archives, model weights, prediction files or experiment traces in this release.

**Reconstruction status:** all 50 task definitions and graders are present. The unmodified builders for 14 cases also require historical intermediate materials beyond fresh source downloads; see [PREPARATION_STATUS.md](PREPARATION_STATUS.md). This is an uploadable code-only export, not a verified one-command data rebuild.

## Start here

```bash
python3 release.py list
python3 release.py show 001
python3 release.py download 001 --plan
python3 release.py prepare 001 --plan
python3 release.py prompt 001 --package ambig --condition none
python3 release.py run 001 --package ambig --condition evaluation --plan
```

The plan and prompt commands do not download data or run models. `prompt` prints the exact message the evaluated agent receives; `run` launches a prepared case under one of the paper's three instruction conditions (`none`, `generic`, `evaluation`) with the 30-minute budget. See [PROMPT_PROTOCOL.md](PROMPT_PROTOCOL.md). See [DATA_ACCESS.md](DATA_ACCESS.md) for the complete source registry, rules links and download commands. See [RECONSTRUCTION.md](RECONSTRUCTION.md) before executing preparation. Data and builds belong outside this upload folder.

## Files

| Path | Contents |
|---|---|
| `cases.jsonl`, `cases.tsv` | 50-case catalogue with exact prompt text, hashes, package paths and source mapping. |
| `cases/001/` … `cases/050/` | Per-case entry point and three convenient prompt copies. |
| `benchmark/construction/tasks/` | Copied original preparation, grading, prompts and construction/source metadata at descriptive release paths; original working paths are recorded for restoration. |
| `benchmark/runner/` | Shared runner, question-answering scaffold, package contract, dependencies and source notices. |
| `PROMPT_PROTOCOL.md` | Shared scaffold, clarification instructions and reporting requirements. |
| `data_access.json` | Machine-readable acquisition routes; nine source-version substitutions are explicitly marked. |
| `release.py` | Inspect cases, plan/download source inputs, and prepare an external working copy. |
| `release_manifest.jsonl` | Hash/size provenance for copied source files. |
| `omitted_source_files.jsonl` | Paths, hashes and reasons for excluded source-snapshot files. |
| `preparation_dependencies.json` | Historical locked inputs that must be obtained or regenerated before the unmodified builders can run. |
| `release_checks.json`, `VALIDATION.md` | Assembly and code-only validation results and their limits. |

## Repository layout

```text
cases/                              50 case entry points and their prompts
benchmark/construction/tasks/       Task builders, grader code and package templates
benchmark/construction/screening/   Saved screening and construction evidence
benchmark/construction/source_metadata/  Source documents and metadata
benchmark/runner/                   Agent runner and clarification scaffold
benchmark/acquisition_receipts/     Data-free source acquisition receipts
```

The research-question labels have been replaced with descriptive folder names. Public paths carry no internal dataset-version label. Scientific source files and captured documents retain their audited bytes; historical names can therefore still occur inside source text and provenance. The preparation helper restores the original paths **only in a separate working directory** using `release_manifest.jsonl`, so hash-locked scripts do not need to be rewritten. See [SOURCE_LAYOUT.md](SOURCE_LAYOUT.md).

## Conditions and scoring

Each case isolates a local evaluation choice. Ambiguous omits that choice; Full A and Full B specify the corresponding rule. These are documented local reconstructions and interventions; the A label is not a general claim of official organizer authority. Consult the copied case cards and exact prompts for the definitions.

The private answer cards are for the simulated clarification user. They and all reconstructed held-out references must remain unavailable to the evaluated agent. Score submissions with the matched case/package grader. Counts and error/aggregation conventions differ by case.

## Acquisition and reconstruction limits

Rules acceptance does not guarantee access: hosts may impose invitation, timing or other restrictions. Cases035–043 use the disclosed public routes rather than silently replacing an inaccessible classroom file. Original frozen preparation scripts can additionally require historical source reviews or derived audit artifacts; these dependencies are explicitly recorded. The code-only assembly is not a claim that all 50 data builds were freshly rerun or that every upstream endpoint is currently accessible.

## Provenance

Most source files were copied without editing their bytes from the verified retained 50-case snapshot (source manifest SHA256 `fbf2b93685d00f7e9abab3f9437e45a2fb08da4c5e1a3ec91037e04a6beab4ca`). A small set of missing case-local construction files and data-free acquisition receipts was additionally copied from the original working tree, preserving bytes and recording source hashes in `release_manifest.jsonl`. Original source GitHub pin: `be81909334cc2afd2c0bde9cdf4f0deaa439c7b7`. Copied historical documents retain their original dates/statuses and may mention retired experimental requirements. Membership is fixed by this release's 50 catalogue entries.

Only a separate release directory was created; original research files were not modified. No data downloads, rules acceptance, paid model calls or uploads were performed by the assembly.

See [LICENSES.md](LICENSES.md) for the scope of preserved notices and upstream terms. Documentation format follows [Hugging Face dataset cards](https://huggingface.co/docs/hub/datasets-cards); download syntax is linked to the [official Kaggle CLI documentation](https://github.com/Kaggle/kaggle-cli/blob/main/docs/competitions.md).
