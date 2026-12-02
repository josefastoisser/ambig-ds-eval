---
language:
- en
license: other
license_name: component-specific-notices
license_link: LICENSES.md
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

# Ambig-DS: How Coding Agents Handle Incomplete Evaluation Specifications

Code and prompts for Ambig-DS, a benchmark of 50 tasks from 42 Kaggle competitions. Each task has an **Ambiguous** prompt that leaves one evaluation choice open and two resolved prompts, **Full A** and **Full B**, that fix it in opposite ways. Every task comes with a grader for each rule.

**This repository contains no competition data.** You download the source data yourself after accepting each source's rules, and rebuild the tasks locally.

## What is here

| | |
|---|---|
| `cases/NNN/` | Per case: the three prompts and a README with its source and commands |
| `cases.jsonl`, `cases.tsv` | Catalogue of the 50 cases (prompt text, hashes, package paths) |
| `benchmark/construction/` | Task builders, A/B graders, simulated-user answer cards, source provenance |
| `benchmark/runner/` | Agent runner (OpenCode in Docker) and the simulated user |
| `release.py` | One entry point: list cases, download, prepare, print prompts, run |
| [CASES.md](CASES.md) | Per-case source and rebuild status |
| [PROMPT_PROTOCOL.md](PROMPT_PROTOCOL.md) | Exact agent message and the three instruction conditions |

## Quick start

Requirements: Python 3.9+, Node 24, Docker, and the [Kaggle CLI](https://github.com/Kaggle/kaggle-cli) for Kaggle sources.

```bash
python3 release.py list                                   # the 50 cases
python3 release.py prompt 006 --condition evaluation      # exact message the agent receives
python3 release.py download 006 --plan                    # show the download command and rules link
```

To run a case, accept the source's rules, then (all paths outside this folder):

```bash
python3 release.py download 006 --execute --extract --data-root ../ambig-ds-data
python3 release.py prepare 006 --execute --work-dir ../ambig-ds-working --data-root ../ambig-ds-data
python3 release.py run 006 --package ambig --condition evaluation --mode run --model MODEL --execute --work-dir ../ambig-ds-working
```

`--package` is `ambig`, `A` or `B`. `--condition` is `none`, `generic` or `evaluation`, the paper's three instruction settings. Runs use the paper's 30-minute budget. Without `--execute`, every command only prints its plan. Details: [DATA_ACCESS.md](DATA_ACCESS.md), [RECONSTRUCTION.md](RECONSTRUCTION.md), [PROMPT_PROTOCOL.md](PROMPT_PROTOCOL.md).

## Known limits

- **Rebuilding is not one command and has not been verified end to end.** [CASES.md](CASES.md) lists, per case, what is needed.
- **13 cases** need locked intermediate files that are not distributed ([PREPARATION_STATUS.md](PREPARATION_STATUS.md)).
- **Cases 035-043** use public replacements for closed course sources, so their data differ from the original competitions.
- The scoring and statistics code, the audit prompts, and the screening code behind the paper's tables are not part of this release.
- Source access depends on your account and the host; a rules page is not an access guarantee.

## Licenses and terms

See [LICENSES.md](LICENSES.md). This release grants no rights to any competition dataset; each source's own terms apply.
