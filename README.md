# Ambig-DS: How Coding Agents Handle Incomplete Evaluation Specifications

Code and prompts for Ambig-DS, a benchmark of 50 data-science tasks built from public competitions. Each task has an **Ambiguous** prompt that leaves one evaluation choice open, and two resolved prompts, **Full A** and **Full B**, that fix it in opposite ways. Each task comes with a grader for both rules and a simulated user who answers clarification questions.

**This repository contains no competition data.** One command downloads every source and builds the tasks from it (see below). The download page of each case's source is linked in [documents/CASES.md](documents/CASES.md).

## What is here

| | |
|---|---|
| `cases/NNN/prompts/` | The three prompts of each task, exactly as in the paper |
| `benchmark/construction/tasks/` | One folder per task: the script that builds the task from the downloaded data, the graders, and the simulated-user answer cards |
| `benchmark/runner/` | The agent runner (OpenCode in Docker) and the simulated user |
| `release.py` | One entry point: download, build, check and run |
| `cases.jsonl`, `data_access.json` | The 50 cases and where each one's data comes from |
| [documents/CASES.md](documents/CASES.md) | Every case with its data source and a link to where it is downloaded |
| [documents/PROMPT_PROTOCOL.md](documents/PROMPT_PROTOCOL.md) | The exact message the agent receives and the paper's three instruction conditions |

## Rebuild a task

Requirements: Python 3.11+, the pinned libraries, and for Kaggle sources a Kaggle account with an [API token](https://www.kaggle.com/settings) (set `KAGGLE_API_TOKEN`) and the [Kaggle CLI](https://github.com/Kaggle/kaggle-cli).

```bash
pip install -r requirements-prepare.txt kaggle   # use a virtual environment
python3 release.py doctor 006                    # what is missing on this machine
python3 release.py reconstruct 006               # download, build and verify task 006
```

`reconstruct` takes one case, a list (`006,036`) or `all`. It runs three steps, which also exist on their own:

1. `fetch` downloads the source into `../ambig-ds-data` and unpacks it. It is safe to repeat: finished downloads are skipped, interrupted ones resume.
2. `prepare` builds the task in `../ambig-ds-working`: training data for the agent, private test answers for the grader, the graders, the prompts and the answer cards.
3. `verify` checks that the rebuilt prompts and row counts match the paper's, and runs the task's offline grading check.

The one step no script can do for you: **accept each Kaggle competition's rules** on its Kaggle page (once per competition). If Kaggle refuses a download, `fetch` prints the link; all rules pages are also listed in [documents/CASES.md](documents/CASES.md).

## Run an agent on a task

Model runs need Node 24 and Docker, and an OpenAI-compatible endpoint in `OPENAI_BASE_URL`.

```bash
python3 release.py run 006 --package ambig --condition evaluation --mode run --model MODEL --execute
```

`--package` is `ambig`, `A` or `B`. `--condition` is `none`, `generic` or `evaluation`, the paper's three instruction settings. The budget is the paper's 30 minutes. `python3 release.py prompt 006` prints the exact agent message.

## Licences

- **Code** (`release.py`, the task builders and graders, the runner, the tests) is MIT; see [LICENSE](LICENSE).
- **Prompts, answer cards and documentation** are CC BY 4.0.
- **Third-party files** used unchanged by a few builders or graders keep their own terms: the COCO mask API and its licence (cases 001–003), a competition's official evaluator (case 016) and an organizer's depth-conversion helper (case 034).
- **Competition data** is not included, and this repository grants no rights to it. The sources' own rules apply.
