# Licensing and source terms

This repository has three kinds of content, each with its own terms.

## 1. Code: MIT

The code is released under the MIT licence in [LICENSE](../LICENSE). This covers `release.py`, the task builders and graders written for this benchmark, the runner (`benchmark/runner/`), and the tests and helper scripts (`_release_tools/`). The runner's own notice is preserved at `benchmark/runner/LICENSE`.

## 2. Prompts, answer cards and documentation: CC BY 4.0

The task prompts (`cases/*/prompts/`), the simulated-user answer cards (`answerer_*.md` in the task folders) and the documentation are licensed under the [Creative Commons Attribution 4.0 International licence (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). You may copy, adapt and reuse them with attribution to the authors of the paper.

## 3. Third-party material: its own terms

A few task folders contain small files written by others that a builder or grader uses unchanged, for example the COCO mask API sources and licence (cases 001–003), a competition's official evaluator (case 016) and an organizer's depth-conversion helper (case 034). These keep their original terms and are not relicensed by this repository.

Nothing here grants any right to a competition dataset. Every user must obtain source data from the source, under its own rules (see [CASES.md](CASES.md) for each source's rules page).
