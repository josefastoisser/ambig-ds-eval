# Licensing and source terms

This repository has three kinds of content, each with its own terms.

## 1. Code: MIT

The code is released under the MIT licence in [LICENSE](../LICENSE). This covers `release.py`, the task builders and graders written for this benchmark, the screening pipeline (`benchmark/construction/screening/*.py`), the runner (`benchmark/runner/`), and the tests and helper scripts (`_release_tools/`). The runner's own notice is preserved at `benchmark/runner/LICENSE`.

## 2. Prompts, answer cards, case descriptions and documentation: CC BY 4.0

The task prompts (`cases/*/prompts/`), the simulated-user answer cards (`private/answerer_*.md` inside each package), the case README files, the task inventory, the skill and launch prompt (`benchmark/construction/TASK_PREPARATION_SKILL.md`), the screening prompts (`benchmark/construction/screening/prompts/`) and the top-level documentation are licensed under the [Creative Commons Attribution 4.0 International licence (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). You may copy, adapt and reuse them with attribution to the authors of the paper.

## 3. Third-party material: its own terms

The release also contains material written by others and kept unchanged for provenance, including captured competition rules and discussion pages, source documents, organiser and author contact details, and upstream dataset descriptions. These keep their original terms and are not relicensed by this repository. Nothing here grants any right to a competition dataset: every reader must obtain source data from the source under its own rules (see [DATA_ACCESS.md](DATA_ACCESS.md)). Archived source READMEs keep their original status statements; they are not a new claim of organiser authority or redistribution permission.

Personal contact details found in archived third-party pages are retained only as provenance; they are not an invitation to contact anyone.
