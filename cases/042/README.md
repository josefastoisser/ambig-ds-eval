# Case 042: Used-car prices

Task ID: `bootcamp-challenge-1-used-cars-price-prediction/public-source-rmse-vs-mae`. Source: `used-car-prices`.

## Prompts and grading

- [Ambiguous](prompts/ambiguous.md)
- [Full A](prompts/full_A.md)
- [Full B](prompts/full_B.md)
- Primary package: [`benchmark/construction/tasks/bootcamp-challenge-1-used-cars-price-prediction/public-source-rmse-vs-mae/packages-run-ready-20261103-v2`](../../benchmark/construction/tasks/bootcamp-challenge-1-used-cars-price-prediction/public-source-rmse-vs-mae/packages-run-ready-20261103-v2)
- Graders: `private/grade_A.py`, `private/grade_B.py`, `private/grader.py` inside that package.
- Clarification answer cards are in `private/answerer_A.md` and `private/answerer_B.md`; do not expose these or private labels to the evaluated agent.

SOURCE-VERSION CHANGE: Use the public upstream release; matching columns support provenance but do not prove exact equivalence to the classroom split. Prefer original train-data.csv; CARTE preprocessing/target scale would need auditing before substitution.

## Obtain the data

See [DATA_ACCESS.md](../../documents/DATA_ACCESS.md), source `used-car-prices`. Actual data-source rules/terms: https://www.kaggle.com/datasets/avikasliwal/used-cars-price-prediction . Access depends on the source host and your account; a rules page is not an access guarantee.

No observations, labels, images, prepared public datasets or private reference answers are included. The original deterministic builder is [`prepare.py`](../../benchmark/construction/tasks/bootcamp-challenge-1-used-cars-price-prediction/public-source-rmse-vs-mae/prepare.py). Its supported options are `--raw-data, --output, --seed`.

From the release root, inspect the exact command without executing it:

```bash
python3 release.py prepare 042 --plan
```

The retained code is copied without edits. Some builders require additional frozen source/evaluator metadata, extracted archive layouts or source-repository files. [RECONSTRUCTION.md](../../documents/RECONSTRUCTION.md) explains the preflight and missing-input manifest; it does not claim a new end-to-end rebuild was performed for this release.

Historical source READMEs/checks retain their original dates and statuses; the authoritative release membership is the 50 entries in `cases.jsonl`.
