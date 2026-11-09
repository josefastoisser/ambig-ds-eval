# Uncertainty description clarification

The frozen candidate plan describes a session bootstrap within seven-day blocks.
The implementation samples **whole seven-day request-date blocks with replacement**,
retaining all test sessions in each sampled block. It does not independently
resample sessions inside each block. This is a paired block bootstrap for fixed
predictions and fixed validation selections. With only five held-out time blocks,
its intervals are descriptive; they do not cover fitting or selection uncertainty.
The candidate bank, split, selection and scoring are unchanged. The original
pre-scoring plan remains preserved in the study's `frozen_plan.json`.
