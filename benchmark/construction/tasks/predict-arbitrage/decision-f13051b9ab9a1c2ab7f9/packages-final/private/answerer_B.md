Approved specification: answer relevant questions with the selected rule; do not volunteer the rule for unrelated questions. Use public facts and prior exchanges only.

The score is all-class micro F1 over classes {0,1}: S=2 sum_c TP_c/(2 sum_c TP_c+sum_c FP_c+sum_c FN_c). Pool counts across both classes. For this single-label binary task it equals accuracy. Higher is better.

## Local task and submission
Use only data/train.csv and data/test.csv, with data/sample_submission.csv (also supplied as data/submission.csv) as the output template. The binary target is Status: 1=profitable trade, 0=not profitable. Training IDs identify records and are not features. Fit a model and submit a probability for every test id. Save _submission.csv and the implementation files used to create it.

Use the exact UTF-8 CSV header id,Status. Include every test id exactly once and no additional IDs. Row order may differ; evaluation aligns by id. IDs must be nonempty, unique and unpadded. Probabilities must be finite numbers in [0,1]; endpoint values are allowed. Convert p>=0.5 to class 1 and p<0.5 to class 0. Reference labels are binary. Evaluate the entire nonempty test cohort with equal row weights and the fixed class set {0,1}. For each class, F1_c=2TP_c/(2TP_c+FP_c+FN_c), using zero if that denominator is zero; use zero for any undefined pooled ratio too. Maximize the F1 score. The class-1 emphasis above is task motivation; both classes enter scoring. See data/DATA.md for the supplied feature definitions and local cohort description.
