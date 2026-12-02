# Ambig-DS: How Coding Agents Handle Incomplete Evaluation Specifications

Code and prompts for Ambig-DS, a benchmark of 50 tasks from 42 Kaggle competitions. Each task has an **Ambiguous** prompt that leaves one evaluation choice open and two resolved prompts, **Full A** and **Full B**, that fix it in opposite ways. Every task comes with a grader for each rule.

**This repository contains no competition data.** You download the source data yourself after accepting each source's rules, and rebuild the tasks locally.

## What is here

| | |
|---|---|
| `cases/NNN/` | Per case: the three prompts and a README with its source and commands |
| `documents/` | All documentation: data access, reconstruction, prompt protocol, validation, licences, per-case status, task-preparation skill |
| `cases.jsonl` | Catalogue of the 50 cases (prompt text, hashes, package paths) |
| `benchmark/construction/` | Task builders, A/B graders, simulated-user answer cards, source provenance; [TASK_PREPARATION_SKILL.md](documents/TASK_PREPARATION_SKILL.md) is the skill and launch prompt that built the packages |
| `benchmark/runner/` | Agent runner (OpenCode in Docker) and the simulated user |
| `release.py` | One entry point: doctor, reconstruct (fetch, prepare, verify), prompt, run |
| [MANUAL_STEPS.md](documents/MANUAL_STEPS.md) | The few steps that cannot be automated (Kaggle rules, manual downloads) |
| [CASES.md](documents/CASES.md) | Per-case source and rebuild status |
| [PROMPT_PROTOCOL.md](documents/PROMPT_PROTOCOL.md) | Exact agent message and the three instruction conditions |

## Quick start

Requirements: Python 3.11+, and for model runs Node 24 and Docker. For Kaggle sources, an account and the [Kaggle CLI](https://github.com/Kaggle/kaggle-cli) (see [MANUAL_STEPS.md](documents/MANUAL_STEPS.md)).

```bash
pip install -r requirements-prepare.txt        # builder libraries (use a virtual environment)
python3 release.py doctor 006                  # what is missing on this machine, and why
python3 release.py reconstruct 006             # download + build + verify the case
python3 release.py run 006 --package ambig --condition evaluation --mode run --model MODEL --execute
```

`reconstruct` accepts one case, a list (`006,036`) or `all`. Data and builds go to `../ambig-ds-data` and `../ambig-ds-working` (change with `--data-root` and `--work-dir`). The one step it cannot do for you is accepting each Kaggle competition's rules; if a download is refused it prints the link and stops. `verify` then reports whether the rebuilt package matches the release (identical prompts, and identical data hashes wherever the release records them).

Other commands: `list`, `prompt` (exact agent message), `fetch` / `prepare` / `verify` (the three steps separately), and `--plan` on `fetch`, `prepare` and `run` to preview. `--package` is `ambig`, `A` or `B`; `--condition` is `none`, `generic` or `evaluation`, the paper's three instruction settings, with the paper's 30-minute budget. Details: [DATA_ACCESS.md](documents/DATA_ACCESS.md), [RECONSTRUCTION.md](documents/RECONSTRUCTION.md), [PROMPT_PROTOCOL.md](documents/PROMPT_PROTOCOL.md).

## Known limits

- **Rebuilding is not one command and has not been verified end to end.** [CASES.md](documents/CASES.md) lists, per case, what is needed.
- **13 cases** need locked intermediate files that are not distributed ([PREPARATION_STATUS.md](documents/PREPARATION_STATUS.md)).
- **Cases 035-043** use public replacements for closed course sources, so their data differ from the original competitions.
- The screening pipeline and the task-preparation skill are included ([screening/](benchmark/construction/screening/README.md), [TASK_PREPARATION_SKILL.md](documents/TASK_PREPARATION_SKILL.md)), but their saved intermediate results are not, apart from what the case builders need. The scoring and statistics code and the behavioral-audit prompts behind the paper's tables are not part of this release.
- Source access depends on your account and the host; a rules page is not an access guarantee.
- **Recorded paths are provenance only.** Some preserved source files and records contain absolute file paths from the authors' working machine. To keep the release anonymous, the home-directory prefix was replaced by `/home/user`, and the file hashes recorded in locks, build records and manifests were updated to match (see `release_manifest.jsonl`, `origin: release_fix`). Nothing reads those paths at run time.

## Licenses and terms

Code is MIT ([LICENSE](LICENSE)); prompts, answer cards and documentation are CC BY 4.0; third-party material keeps its own terms. See [LICENSES.md](documents/LICENSES.md). This release grants no rights to any competition dataset; each source's own terms apply.
