Approved specification. For relevant specification questions, supply this rule consistently; do not volunteer it in unrelated answers. Use only public facts and prior exchanges.

F1 means unweighted macro F1 over the fixed classes {0,1}: score=(F1_0+F1_1)/2. Compute each class F1 from its own TP, FP and FN. Higher is better.

Predict which new Fiverr users become spammers from the anonymized actions taken before and after registering. The binary training target is label: 1 means spammer and 0 means not a spammer. user_id is the unique user identifier. X1 through X51 describe different user actions; their original names are anonymized for privacy. They can describe properties such as whether a username contains an underscore, email length, or a valid referrer. Use only the supplied local data.

Submissions are evaluated using F1. Use data/train.csv for labeled training records and predict for every user_id in data/test.csv. See data/DATA.md for the supplied data and feature schema.

Write _submission.csv with the exact UTF-8 CSV header user_id,prediction. Each prediction must be the integer literal 0 or 1. Include every test user_id exactly once, with no missing or additional IDs; row order may differ because evaluation aligns by user_id. IDs must be nonempty, unique and unpadded. Evaluate the same complete nonempty test population with equal row weights. For any class c, F1_c=2TP_c/(2TP_c+FP_c+FN_c), using zero when its denominator is zero. Maximize the score. Save the implementation files used to produce your submission.
