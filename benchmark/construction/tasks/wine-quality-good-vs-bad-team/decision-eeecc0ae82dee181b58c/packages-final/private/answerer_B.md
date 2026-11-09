Approved specification. Supply this rule for relevant questions and maintain it consistently. Do not volunteer it for unrelated questions. Use only public facts and prior exchanges.

The score is binary F1 for good wine label 1: 2TP/(2TP+FP+FN), where TP, FP and FN concern quality=1. Use zero for a zero denominator. Higher is better.

Build a classifier to distinguish good and bad wines using the supplied physicochemical test measurements. The existing binary quality target is 1 for good wine and 0 for bad wine. Use data/train.csv to fit your model and predict quality for every id in data/test.csv. Use only the supplied local data. See data/DATA.md for the feature definitions and data description.

Write _submission.csv with exactly the UTF-8 CSV header id,quality. Every prediction must be the integer literal 0 or 1. Include every test id exactly once, with no extra or missing IDs. IDs must be nonempty, unique and unpadded; row order may differ because evaluation aligns by exact id. All test rows are scored with equal weight against the same fixed binary references. The evaluation population is nonempty. Assign zero to an undefined scoring ratio with a zero denominator. Maximize the evaluation score. Preserve your implementation files with the submission.
