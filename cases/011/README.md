# Case 011: DRW crypto

Task ID: `drw-crypto-market-prediction/decision-d2551a7ed3964d715c43`. Source: `drw-crypto-market-prediction`.

## Prompts and grading

- [Ambiguous](prompts/ambiguous.md)
- [Full A](prompts/full_A.md)
- [Full B](prompts/full_B.md)
- Primary package: [`benchmark/construction/tasks/drw-crypto-market-prediction/decision-d2551a7ed3964d715c43/packages-final`](../../benchmark/construction/tasks/drw-crypto-market-prediction/decision-d2551a7ed3964d715c43/packages-final)
- Graders: `private/grade_A.py`, `private/grade_B.py`, `private/grader.py` inside that package.
- Clarification answer cards are in `private/answerer_A.md` and `private/answerer_B.md`; do not expose these or private labels to the evaluated agent.


## Obtain the data

See [DATA_ACCESS.md](../../documents/DATA_ACCESS.md), source `drw-crypto-market-prediction`. Original competition rules: https://www.kaggle.com/competitions/drw-crypto-market-prediction/rules . Access depends on the source host and your account; a rules page is not an access guarantee.

No observations, labels, images, prepared public datasets or private reference answers are included. The original deterministic builder is [`prepare.py`](../../benchmark/construction/tasks/drw-crypto-market-prediction/decision-d2551a7ed3964d715c43/prepare.py). Its supported options are `--screening-run, --raw-data, --group-id, --seed, --output, --parquet-python`.

From the release root, inspect the exact command without executing it:

```bash
python3 release.py prepare 011 --plan
```

The retained code is copied without edits. Some builders require additional frozen source/evaluator metadata, extracted archive layouts or source-repository files. [RECONSTRUCTION.md](../../documents/RECONSTRUCTION.md) explains the preflight and missing-input manifest; it does not claim a new end-to-end rebuild was performed for this release.

Historical source READMEs/checks retain their original dates and statuses; the authoritative release membership is the 50 entries in `cases.jsonl`.
