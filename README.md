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
| `cases.json` | The 50 cases and where each one's data is downloaded from (read by `release.py`) |
| [documents/CASES.md](documents/CASES.md) | Every case with its data source and a link to its download page |
| [documents/PROMPT_PROTOCOL.md](documents/PROMPT_PROTOCOL.md) | The exact message the agent receives and the paper's three instruction conditions |

## Step by step

### 1. Accept the data rules

Most tasks come from Kaggle competitions. Kaggle only lets you download a competition's data after you accept its rules on its website, once per competition. Sign in to Kaggle, open each Kaggle link in [documents/CASES.md](documents/CASES.md) and click **I Understand and Accept**. The few non-Kaggle sources need no action. If you only want some tasks, accept only their competitions.

### 2. Install the requirements

You need Python 3.11+ and a Kaggle [API token](https://www.kaggle.com/settings) (set `KAGGLE_API_TOKEN`). To run agents you also need Node 24 and Docker.

```bash
pip install -r requirements-prepare.txt kaggle   # use a virtual environment
python3 release.py doctor all                    # says what is still missing
```

### 3. Build the dataset

```bash
python3 release.py reconstruct all     # or one task: reconstruct 006, or several: reconstruct 006,036
```

For each task this
1. downloads its source into `../ambig-ds-data` (finished downloads are skipped, interrupted ones resume, so it is safe to run again),
2. builds the task in `../ambig-ds-working`: the agent's data, the private test answers, the graders, the three prompts and the answer cards,
3. checks that the prompts and row counts match the paper and that the grader works.

If Kaggle refuses a download, the rules of that competition were not accepted yet (step 1); the command prints the link.

### 4. Run an agent

Set an OpenAI-compatible endpoint in `OPENAI_BASE_URL` (with `OPENAI_API_KEY`), then:

```bash
python3 release.py run 006 --package ambig --condition evaluation --mode run --model MODEL --execute
```

`--package` is `ambig`, `A` or `B` (the Ambiguous, Full A and Full B prompts). `--condition` is `none`, `generic` or `evaluation`, the paper's three instruction settings. The budget is the paper's 30 minutes. `python3 release.py prompt 006` prints the exact message the agent receives; [documents/PROMPT_PROTOCOL.md](documents/PROMPT_PROTOCOL.md) has the details.

## Licences

- **Code** (`release.py`, the task builders and graders, the runner, the tests) is MIT; see [LICENSE](LICENSE).
- **Prompts, answer cards and documentation** are CC BY 4.0.
- **Third-party files** used unchanged by a few builders or graders keep their own terms: the COCO mask API and its licence (cases 001–003), a competition's official evaluator (case 016) and an organizer's depth-conversion helper (case 034).
- **Competition data** is not included, and this repository grants no rights to it. The sources' own rules apply.
