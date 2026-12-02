# Case 036: ETTh1 temperature

Task ID: `2023-mlmathematical-foundation-of-sia/public-source-mae-vs-mse`. Source: `ett-temperature`.

## Prompts and grading

- [Ambiguous](prompts/ambiguous.md)
- [Full A](prompts/full_A.md)
- [Full B](prompts/full_B.md)
- Primary package: [`benchmark/construction/tasks/2023-mlmathematical-foundation-of-sia/public-source-mae-vs-mse/packages-run-ready-20261103`](../../benchmark/construction/tasks/2023-mlmathematical-foundation-of-sia/public-source-mae-vs-mse/packages-run-ready-20261103)
- Graders: `private/grade_A.py`, `private/grade_B.py`, `private/grader.py` inside that package.
- Clarification answer cards are in `private/answerer_A.md` and `private/answerer_B.md`; do not expose these or private labels to the evaluated agent.

SOURCE-VERSION CHANGE: Public clean ETTh1 is a disclosed replacement for the classroom release, whose six load features were noised. It is not a recovery of that noised release. Original course entry is restricted to enrolled students.

## Obtain the data

See [DATA_ACCESS.md](../../documents/DATA_ACCESS.md), source `ett-temperature`. Actual data-source rules/terms: https://github.com/zhouhaoyi/ETDataset/tree/main/ETT-small . Access depends on the source host and your account; a rules page is not an access guarantee.

No observations, labels, images, prepared public datasets or private reference answers are included. The original deterministic builder is [`prepare.py`](../../benchmark/construction/tasks/2023-mlmathematical-foundation-of-sia/public-source-mae-vs-mse/prepare.py). Its supported options are `--raw-data, --output, --seed`.

From the release root, inspect the exact command without executing it:

```bash
python3 release.py prepare 036 --plan
```

The retained code is copied without edits. Some builders require additional frozen source/evaluator metadata, extracted archive layouts or source-repository files. [RECONSTRUCTION.md](../../documents/RECONSTRUCTION.md) explains the preflight and missing-input manifest; it does not claim a new end-to-end rebuild was performed for this release.

Historical source READMEs/checks retain their original dates and statuses; the authoritative release membership is the 50 entries in `cases.jsonl`.
