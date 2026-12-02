# Case 022: BioReasoning Track C

Task ID: `ml-gen-x-bioreasoning-challenge-track-c/decision-4d708c1a0044e413d98d`. Source: `ml-gen-x-bioreasoning-challenge-track-c`.

## Prompts and grading

- [Ambiguous](prompts/ambiguous.md)
- [Full A](prompts/full_A.md)
- [Full B](prompts/full_B.md)
- Primary package: [`benchmark/construction/tasks/ml-gen-x-bioreasoning-challenge-track-c/decision-4d708c1a0044e413d98d/packages-final`](../../benchmark/construction/tasks/ml-gen-x-bioreasoning-challenge-track-c/decision-4d708c1a0044e413d98d/packages-final)
- Graders: `private/grade_A.py`, `private/grade_B.py`, `private/grader.py` inside that package.
- Clarification answer cards are in `private/answerer_A.md` and `private/answerer_B.md`; do not expose these or private labels to the evaluated agent.


## Obtain the data

See [DATA_ACCESS.md](../../documents/DATA_ACCESS.md), source `ml-gen-x-bioreasoning-challenge-track-c`. Original competition rules: https://www.kaggle.com/competitions/ml-gen-x-bioreasoning-challenge-track-c/rules . Access depends on the source host and your account; a rules page is not an access guarantee.

No observations, labels, images, prepared public datasets or private reference answers are included. The original deterministic builder is [`prepare.py`](../../benchmark/construction/tasks/ml-gen-x-bioreasoning-challenge-track-c/decision-4d708c1a0044e413d98d/prepare.py). Its supported options are `--screening-run, --raw-data, --source-repo, --output, --group-id, --seed`.

From the release root, inspect the exact command without executing it:

```bash
python3 release.py prepare 022 --plan
```

The retained code is copied without edits. Some builders require additional frozen source/evaluator metadata, extracted archive layouts or source-repository files. [RECONSTRUCTION.md](../../documents/RECONSTRUCTION.md) explains the preflight and missing-input manifest; it does not claim a new end-to-end rebuild was performed for this release.

Historical source READMEs/checks retain their original dates and statuses; the authoritative release membership is the 50 entries in `cases.jsonl`.
