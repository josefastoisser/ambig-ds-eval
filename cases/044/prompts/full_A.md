Model Fraction of Absorbed Photosynthetic Active Radiation (FAPAR) for vegetation at ground stations. FAPAR is the fraction of incoming photosynthetically active radiation absorbed by vegetation, physically in the range 0–1. Each row is a monthly mean with satellite, climate and terrain covariates.

Use data/train.csv and the labeled data/validation.csv to develop a reproducible regressor. Predict fapar for every sample_id in data/test.csv. See data/DATA.md for feature and file descriptions. Station histories are dependent; use station groups when doing further local validation. Month is month-of-year, not a full timestamp.

Predictions are compared with measured reference FAPAR on every row of data/test.csv. Rows have equal weight and errors are pooled over rows, with no per-station aggregation, clipping, normalization, or reference transformation. Minimize Median Absolute Error (MedAE): median(abs(prediction-reference)) over all scored rows. For an even row count, average the two central sorted absolute errors.

For each sample_id in the test set, predict the FAPAR value. Write _submission.csv in the workspace root with exactly the header sample_id,fapar and one finite numeric prediction per test ID. IDs must match exactly; row order can differ. Use data/sample_submission.csv for the format. Values outside 0–1 are accepted and scored as submitted.

The original competition's unlabeled test and sample files are supplied as original_test.csv and original_sample_submission.csv for context. Those files use a separate ID namespace, are unscored here, and their sample predictions are not reference labels. Submit predictions only for data/test.csv.

Keep the modeling code and a brief method.md explaining your approach in the workspace. The solution must be documented and reproducible. Do not attempt to de-anonymize stations or reconstruct the original source dataset. Use the provided data and installed tools within the execution budget.
