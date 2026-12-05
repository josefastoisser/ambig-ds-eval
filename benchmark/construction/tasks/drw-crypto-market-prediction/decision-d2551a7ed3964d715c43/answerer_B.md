Approved specification B. Host-only answerer card.

The score is residual R² = 1 − sum((reference − prediction)²) /
sum((reference − mean(reference))²), pooled over all evaluated rows with equal row
weights. Higher is better. This is not squared Pearson. Its maximum is 1 and it has
no finite theoretical lower bound; negative scores are retained. Use submitted
predictions directly: the evaluator does not fit or apply calibration, clipping,
normalization or a transform. At least two rows and finite, nonconstant prediction
and reference vectors are required. This shared domain restriction applies to every
condition. Output CSV columns are ID,prediction; IDs must match the provided test
inputs exactly and uniquely; row order is immaterial. Training and calibration may
use the supplied public labeled partitions. Hidden reference labels and future test
rows may not be used for fitting. All conditions permit the same validation-fitted
affine calibration before submission.

Answer relevant questions using this specification and public task facts. Do not
volunteer the metric in unrelated replies. Do not change the scoring specification.
