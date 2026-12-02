# Case 038: Quora duplicate questions

Task ID: `hse-nn-data-analysis-course-nlp-competition/researcher-accuracy-vs-logloss`. Source: `quora-qqp`.

## Prompts and grading

- [Ambiguous](prompts/ambiguous.md)
- [Full A](prompts/full_A.md)
- [Full B](prompts/full_B.md)
- Primary package: [`benchmark/construction/tasks/hse-nn-data-analysis-course-nlp-competition/researcher-accuracy-vs-logloss/packages-run-ready-20261103-v2`](../../benchmark/construction/tasks/hse-nn-data-analysis-course-nlp-competition/researcher-accuracy-vs-logloss/packages-run-ready-20261103-v2)
- Graders: `private/grade_A.py`, `private/grade_B.py`, `private/grader.py` inside that package.
- Clarification answer cards are in `private/answerer_A.md` and `private/answerer_B.md`; do not expose these or private labels to the evaluated agent.

SOURCE-VERSION CHANGE: Use the publicly released GLUE QQP version. This is a disclosed source-version/local-split adaptation, not a byte-identical claim about the private classroom copy.

## Obtain the data

See [DATA_ACCESS.md](../../documents/DATA_ACCESS.md), source `quora-qqp`. Actual data-source rules/terms: https://huggingface.co/datasets/nyu-mll/glue/tree/main/qqp . Access depends on the source host and your account; a rules page is not an access guarantee.

No observations, labels, images, prepared public datasets or private reference answers are included. The original deterministic builder is [`prepare.py`](../../benchmark/construction/tasks/hse-nn-data-analysis-course-nlp-competition/researcher-accuracy-vs-logloss/prepare.py). Its supported options are `--raw-data, --output, --seed, --group-id`.

From the release root, inspect the exact command without executing it:

```bash
python3 release.py prepare 038 --plan
```

The retained code is copied without edits. Some builders require additional frozen source/evaluator metadata, extracted archive layouts or source-repository files. [RECONSTRUCTION.md](../../documents/RECONSTRUCTION.md) explains the preflight and missing-input manifest; it does not claim a new end-to-end rebuild was performed for this release.

Historical source READMEs/checks retain their original dates and statuses; the authoritative release membership is the 50 entries in `cases.jsonl`.
