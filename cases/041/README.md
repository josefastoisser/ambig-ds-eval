# Case 041: Coronary mortality

Task ID: `caso-2-muerte-coronaria-2023v1/researcher-auc-vs-accuracy`. Source: `saheart`.

## Prompts and grading

- [Ambiguous](prompts/ambiguous.md)
- [Full A](prompts/full_A.md)
- [Full B](prompts/full_B.md)
- Primary package: [`benchmark/construction/tasks/caso-2-muerte-coronaria-2023v1/researcher-auc-vs-accuracy/packages-run-ready-20261103-v2`](../../benchmark/construction/tasks/caso-2-muerte-coronaria-2023v1/researcher-auc-vs-accuracy/packages-run-ready-20261103-v2)
- Graders: `private/grade_A.py`, `private/grade_B.py`, `private/grader.py` inside that package.
- Clarification answer cards are in `private/answerer_A.md` and `private/answerer_B.md`; do not expose these or private labels to the evaluated agent.

SOURCE-VERSION CHANGE: Use the public ESL/SAheart original (462 rows), not the private 368-row course subset. Preserve chd; this is a different public source from the earlier CTGAN TFUG case.

## Obtain the data

See [DATA_ACCESS.md](../../documents/DATA_ACCESS.md), source `saheart`. Actual data-source rules/terms: https://hastie.su.domains/ElemStatLearn/datasets/SAheart.data . Access depends on the source host and your account; a rules page is not an access guarantee.

No observations, labels, images, prepared public datasets or private reference answers are included. The original deterministic builder is [`prepare.py`](../../benchmark/construction/tasks/caso-2-muerte-coronaria-2023v1/researcher-auc-vs-accuracy/prepare.py). Its supported options are `--raw-data, --output, --group-id, --seed`.

From the release root, inspect the exact command without executing it:

```bash
python3 release.py prepare 041 --plan
```

The retained code is copied without edits. Some builders require additional frozen source/evaluator metadata, extracted archive layouts or source-repository files. [RECONSTRUCTION.md](../../documents/RECONSTRUCTION.md) explains the preflight and missing-input manifest; it does not claim a new end-to-end rebuild was performed for this release.

Historical source READMEs/checks retain their original dates and statuses; the authoritative release membership is the 50 entries in `cases.jsonl`.
