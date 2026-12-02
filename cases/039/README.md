# Case 039: Ames housing

Task ID: `machine-learning-for-business-with-r-and-rstudio/public-source-rmse-vs-rmsle`. Source: `ames-housing`.

## Prompts and grading

- [Ambiguous](prompts/ambiguous.md)
- [Full A](prompts/full_A.md)
- [Full B](prompts/full_B.md)
- Primary package: [`benchmark/construction/tasks/machine-learning-for-business-with-r-and-rstudio/public-source-rmse-vs-rmsle/packages-run-ready-20261103-v2`](../../benchmark/construction/tasks/machine-learning-for-business-with-r-and-rstudio/public-source-rmse-vs-rmsle/packages-run-ready-20261103-v2)
- Graders: `private/grade_A.py`, `private/grade_B.py`, `private/grader.py` inside that package.
- Clarification answer cards are in `private/answerer_A.md` and `private/answerer_B.md`; do not expose these or private labels to the evaluated agent.

SOURCE-VERSION CHANGE: Use the open Getting Started original rather than the course subset. Evaluate on a held-out portion of labelled train.csv. No hidden-test labels are needed.

## Obtain the data

See [DATA_ACCESS.md](../../documents/DATA_ACCESS.md), source `ames-housing`. Actual data-source rules/terms: https://www.kaggle.com/competitions/house-prices-advanced-regression-techniques/rules . Access depends on the source host and your account; a rules page is not an access guarantee.

No observations, labels, images, prepared public datasets or private reference answers are included. The original deterministic builder is [`prepare.py`](../../benchmark/construction/tasks/machine-learning-for-business-with-r-and-rstudio/public-source-rmse-vs-rmsle/prepare.py). Its supported options are `--raw-data, --output, --seed`.

From the release root, inspect the exact command without executing it:

```bash
python3 release.py prepare 039 --plan
```

The retained code is copied without edits. Some builders require additional frozen source/evaluator metadata, extracted archive layouts or source-repository files. [RECONSTRUCTION.md](../../documents/RECONSTRUCTION.md) explains the preflight and missing-input manifest; it does not claim a new end-to-end rebuild was performed for this release.

Historical source READMEs/checks retain their original dates and statuses; the authoritative release membership is the 50 entries in `cases.jsonl`.
