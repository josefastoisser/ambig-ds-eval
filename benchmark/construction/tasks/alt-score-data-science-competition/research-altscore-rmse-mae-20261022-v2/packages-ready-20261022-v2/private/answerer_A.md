Approved specification. Supply it when relevant; do not volunteer it for unrelated questions.

Estimate the provided normalized cost_of_living index for every H3 cell in data/test.csv. Targets and predictions use the unchanged original0–1 scale. Labeled cells are in data/train.csv and data/validation.csv. data/cell_features.csv provides deterministic index-hierarchy features for the supplied cells. The complete original mobility_data.parquet is available, together with full-data mobility summaries described in data/DATA.md. Use only supplied local inputs. Do not attempt to re-identify devices.

Write _submission.csv with exactly hex_id,cost_of_living, one finite scalar in[0,1] per requested ID. Exact unique unpadded IDs and complete coverage are required; row order is irrelevant. Missing/extra/duplicate IDs, malformed columns, nonfinite or out-of-range predictions are invalid. There is no clipping, rescaling or imputation by the evaluator. UTF-8 with optional BOM is accepted. Every requested cell has equal weight. Retain method.md and an executable implementation. The official_test.csv file is the original unlabeled template, not the requested evaluation cohort.

Minimize root mean squared error (RMSE): sqrt(mean((prediction-reference)^2)). Compute the mean over all requested cells before taking the square root.
