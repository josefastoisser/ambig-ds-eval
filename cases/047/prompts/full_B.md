Predict which new Fiverr users will become spammers from anonymized actions before and after registration. In the label column, 1 means the user became a spammer and 0 means the user did not. X1 through X51 are anonymized numeric parameters describing those actions; their original meanings are withheld for privacy.

Use data/train.csv and labeled data/validation.csv to develop a documented, reproducible binary classifier. Predict the label for each user_id in data/test.csv. See data/DATA.md for file and grouping information. Each scored row has equal weight. Predictions are compared with the fixed measured binary reference label for every scored user. Score accuracy: the number of predictions matching their binary reference labels divided by the number of scored rows. Higher is better.

Write _submission.csv in the workspace root with exactly the header user_id,prediction and one row per test ID. Predictions must be literal integers 0 or 1. Probabilities, 0.0/1.0, missing predictions, extra or duplicate IDs and extra columns are rejected. Row order may differ; IDs match as exact strings with no whitespace normalization. No automatic threshold is applied by the evaluator.

Use data/sample_submission.csv for the local format. original_test.csv and original_sample_submission.csv are the original unscored inputs; their sample values are not reference labels, and the original sample has a label column instead of the required local prediction column. Submit only for data/test.csv.

Keep the modeling code and a brief method.md in the workspace. Use provided data and installed tools within the execution budget.
