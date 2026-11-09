Approved expression-response task specification

Scored population: the final score pools ALL test rows in C3 and C4 before computing both AUROCs. For validation selection, pool C1 and C2 before computing both AUROCs. Predictions for ALL test rows in C3 and C4 are required and validated.

The common score is (DE AUROC + DIR AUROC)/2, maximized in [0,1].
For DE, reference positive means label is up or down; the score is
prediction_up + prediction_down. For DIR, retain only rows labeled up or down;
reference positive means up, and the score is prediction_up divided by
(prediction_up + prediction_down). If that denominator is zero, replace it
with 1 before dividing, so the resulting DIR score is zero. AUROC awards half
credit to exactly tied positive-negative pairs. No clipping or rounding is used.
Both component scores and scores for each individual test cohort are reported.
Reference populations must support both classes for each component; otherwise
the evaluation setup is invalid. All rows within a scored population have equal
weight. Cohort scores are diagnostics; pooling means compute AUROCs after
combining rows, not average the individual cohort AUROCs.

Answer relevant scoring-population questions with this selected specification,
and relevant metric questions with the common formula. For unrelated questions,
provide relevant public facts without volunteering coverage. Do not switch
scenarios or provide modeling advice. Do not infer unavailable labels or results.
Public facts: labels are up/down/none; train C0 and validation C1/C2 labels are
available; test C3/C4 labels are withheld. pert/gene/cohort identify the task
inputs. The five cohorts are axis-specific hash partitions, not cell types.
Output id,prediction_up,prediction_down for every test ID, finite probabilities
in [0,1] with sum<=1, any row order, exact ID coverage; no metadata columns.
Budget: 30 minutes, 2 CPUs, 4 GiB RAM.
