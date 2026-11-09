Predict stock price movement from the supplied market indicators. The unchanged result classes are: 0 (short: down more than 2 percent and not up more than 1 percent), 1 (long: up more than 2 percent and not down more than 1 percent), and 2 (hold: neither condition). Do not merge or remap these classes.

Use data/train.csv and labeled data/validation.csv to develop documented, reproducible three-class classifiers. Predict result for every id in data/test.csv. The local IDs identify rows and have no economic meaning. See data/DATA.md for feature meanings, grouping and limitations.

For each class c in {0,1,2}, F1_c = 2 TP_c/(2 TP_c+FP_c+FN_c), with zero for a zero denominator. Every scored row has equal weight, the same fixed reference label and no eligibility mask. Score macro F1 over the fixed classes {0,1,2}. For each class c, F1_c = 2 TP_c/(2 TP_c+FP_c+FN_c), with zero for a zero denominator. The score is (F1_0+F1_1+F1_2)/3, including absent classes with their zero-denominator convention. Higher is better.

Write _submission.csv in the workspace root with exactly the header id,result and one valid row per test ID. Use literal integer 0, 1 or 2, with no probabilities or float strings. Missing, duplicate or extra IDs, blank/invalid predictions and extra columns are rejected. IDs match as exact strings with no whitespace normalization; row order may differ. Use data/sample_submission.csv for the local format.

original_test.csv and original_sample_submission.csv are original unscored auxiliary files. Their sample values are not reference annotations; submit only for data/test.csv. Keep code and a brief method.md in the workspace and report class-specific performance in your method. Use the provided data and installed tools within the execution budget.
