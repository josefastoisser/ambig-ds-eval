# Case 028: Flares

Task ID: `copy-of-flares-identification/document-flares-partial-credit-20261022`. Source: `copy-of-flares-identification`.

## Prompts and grading

- [Ambiguous](prompts/ambiguous.md)
- [Full A](prompts/full_A.md)
- [Full B](prompts/full_B.md)
- Primary package: [`benchmark/construction/tasks/copy-of-flares-identification/document-flares-partial-credit-20261022/organizer-release-articles/packages-final`](../../benchmark/construction/tasks/copy-of-flares-identification/document-flares-partial-credit-20261022/organizer-release-articles/packages-final)
- Graders: `private/grade_A.py`, `private/grade_B.py`, `private/grader.py` inside that package.
- Clarification answer cards are in `private/answerer_A.md` and `private/answerer_B.md`; do not expose these or private labels to the evaluated agent.


## Obtain the data

See [DATA_ACCESS.md](../../documents/DATA_ACCESS.md), source `copy-of-flares-identification`. Original competition rules: https://www.kaggle.com/competitions/copy-of-flares-identification/rules . Access depends on the source host and your account; a rules page is not an access guarantee.

No observations, labels, images, prepared public datasets or private reference answers are included. The original deterministic builder is [`prepare.py`](../../benchmark/construction/tasks/copy-of-flares-identification/document-flares-partial-credit-20261022/organizer-release-articles/prepare.py). Its supported options are `--output, --raw-data`.

From the release root, inspect the exact command without executing it:

```bash
python3 release.py prepare 028 --plan
```

The retained code is copied without edits. Some builders require additional frozen source/evaluator metadata, extracted archive layouts or source-repository files. [RECONSTRUCTION.md](../../documents/RECONSTRUCTION.md) explains the preflight and missing-input manifest; it does not claim a new end-to-end rebuild was performed for this release.

Historical source READMEs/checks retain their original dates and statuses; the authoritative release membership is the 50 entries in `cases.jsonl`.

The retained revision additionally requires the pinned organizer FLARES and RUN-AS sources listed in `data_access.json`. The download helper uses those receipts; a Kaggle competition ZIP alone is insufficient.
