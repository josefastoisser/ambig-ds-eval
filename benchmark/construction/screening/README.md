# Screening pipeline (paper Step 1)

The code and prompts that produced the candidate decision groups: collecting competitions and discussion threads, then three LLM stages (paper Steps 1.1-1.3). Step 1.4 (a human reviewer checks the sources and shortlists candidates) has no code.

| Paper step | File | What it does |
|---|---|---|
| Collection | [collect_kaggle.py](collect_kaggle.py) | Lists competitions launched in a date window and saves their pages, discussion threads and comments through the Kaggle API (needs your Kaggle credentials). |
| 1.1 Find evaluation questions | [prompts/01_screen_evaluation_questions.txt](prompts/01_screen_evaluation_questions.txt) | Stage 1 prompt: extract evaluation questions, with supporting quotations, from each thread. |
| 1.2 Group related questions | [prompts/02_group_evaluation_decisions.txt](prompts/02_group_evaluation_decisions.txt) | Stage 2 prompt: group questions of one competition by evaluation decision and period. |
| 1.3 Assess candidate cases | [prompts/03_assess_decision_group.txt](prompts/03_assess_decision_group.txt) | Stage 3 prompt: assess historical ambiguity, a mechanism by which the rules change the preferred output, and reconstruction feasibility. |
| Stages 1-3 runner | [screen_kaggle_v2.py](screen_kaggle_v2.py) | Runs the three stages with the prompts above, validates every model answer against its source quotations, and resumes safely. |
| Shortlist queue | [select_preparation_queue.py](select_preparation_queue.py) | Builds the preparation queue from finished stage-3 results. |

The prompts are also reproduced in the paper's prompt appendix (prompts 1-3). The agent that turned approved groups into task packages (Step 2) is described in [../TASK_PREPARATION_SKILL.md](../../../documents/TASK_PREPARATION_SKILL.md).

## Running it

The model endpoint is whatever you configure; nothing is built in.

```bash
export OPENAI_BASE_URL=https://<your-gateway>/v1   # OpenAI-compatible chat completions endpoint
export OPENAI_API_KEY=...
export OPENAI_MODEL_NAME=<model>                   # the paper used one model for all three stages

python3 collect_kaggle.py --start-date 2025-01-01 --end-date 2025-03-31 --group community --output ../../../../ambig-ds-screening/collected
python3 screen_kaggle_v2.py --input ../../../../ambig-ds-screening/collected --output ../../../../ambig-ds-screening/analysis --max-threads 20   # small pilot first
python3 select_preparation_queue.py --input ../../../../ambig-ds-screening/analysis
```

Add `--dry-run` to `screen_kaggle_v2.py` to prepare inputs without model calls. Keep collected data and results outside this folder.

## Saved output in this release

The three folders next to this file hold the saved stage-2 and stage-3 results for the competitions behind retained cases, 56 files in all. They are not examples: the case builders read and hash-check them (`prepare.py` validates them against each case's `screening.lock.json`), so they must stay. Saved model output for competitions that did not become retained cases is not included. The screening funnel in the paper (15,383 competitions checked, 3,854 threads screened, 400 candidate groups, 116 approved) was produced by this pipeline plus the human review of Step 1.4; its intermediate results are not part of this release.
