# Preparation prerequisites

All 50 primary prompt sets, A/B grading entry points, clarification cards and preparation source files are included. Data is deliberately absent. This table describes **additional locked construction materials beyond the ordinary external dataset inputs**; it does not claim that the other builders were executed or that all upstream data sources remain accessible.

The 14 cases below have missing locked historical materials in a fresh code-only checkout. Each exact path and expected hash is listed in `preparation_dependencies.json`; the unmodified builders retain their checks. Data-bearing intermediate files were intentionally omitted. Some must be regenerated from permitted downloads using the included research code, rather than downloaded directly as original competition files.

| Case | Name | Missing locked material files |
|---|---|---|
| [007](cases/007/README.md) | Cyrillic | 1 |
| [008](cases/008/README.md) | Solar merge/separate | 1 |
| [009](cases/009/README.md) | Solar union/majority | 1 |
| [016](cases/016/README.md) | AnimalCLEF aggregation | 1 |
| [018](cases/018/README.md) | Proteomics numeric credit | 1 |
| [022](cases/022/README.md) | BioReasoning Track C | 3 |
| [023](cases/023/README.md) | China real-estate demand | 1 |
| [026](cases/026/README.md) | Financial | 36 |
| [027](cases/027/README.md) | ICDAR | 1 |
| [028](cases/028/README.md) | Flares | 1 |
| [029](cases/029/README.md) | Car-price | 25 |
| [030](cases/030/README.md) | AltScore | 3 |
| [032](cases/032/README.md) | Eye Tracking | 1 |
| [034](cases/034/README.md) | Metafood | 5 |

## Exact missing material paths

### 007: Cyrillic

- `inspection-final/diagnostic-split.json` — observation-bearing JSON or per-row label/reference file.

### 008: Solar merge/separate

- `sources/data-inspection.json` — observation-bearing JSON or per-row label/reference file.

### 009: Solar union/majority

- `sources/data-inspection.json` — observation-bearing JSON or per-row label/reference file.

### 016: AnimalCLEF aggregation

- `sources/balanced-accuracy.ipynb` — externally sourced or generated data/output payload.

### 018: Proteomics numeric credit

- `preparation-inputs/split.json` — JSON includes observations/annotations/previews.

### 022: BioReasoning Track C

- `preparation-inputs/checks.json` — JSON includes observations/annotations/previews.
- `preparation-inputs/split.json` — JSON includes observations/annotations/previews.
- `sources/case-card.json` — JSON includes observations/annotations/previews.

### 023: China real-estate demand

- `preparation-inputs/split.json` — JSON includes observations/annotations/previews.

### 026: Financial

- `sources/frozen/benchmark/acquisition_receipts/active-candidates-20261022/runs/20261022T163329529471Z/receipt.json` — not captured by the original frozen source snapshot.
- `sources/frozen/benchmark/acquisition_receipts/active-candidates-20261022/runs/20261022T170955909567Z/receipt.json` — not captured by the original frozen source snapshot.
- `study/predictions/heldout/common_ensemble.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/extra_trees_10.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/extra_trees_3.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/extra_trees_signedlog.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/hgb_absolute.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/hgb_squared.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/past4_mean.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/past4_median.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/q1_persistence.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/q4_persistence.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/ridge_1.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/ridge_100.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/ridge_residual_10.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/train_mean.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/train_median.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/validation_targetwise_A.csv` — run/cache/observation/credential directory.
- `study/predictions/heldout/validation_targetwise_B.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/common_ensemble.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/extra_trees_10.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/extra_trees_3.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/extra_trees_signedlog.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/hgb_absolute.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/hgb_squared.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/past4_mean.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/past4_median.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/q1_persistence.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/q4_persistence.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/ridge_1.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/ridge_100.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/ridge_residual_10.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/train_mean.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/train_median.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/validation_targetwise_A.csv` — run/cache/observation/credential directory.
- `study/predictions/validation/validation_targetwise_B.csv` — run/cache/observation/credential directory.

### 027: ICDAR

- `audit/content-groups.jsonl` — not captured by the original frozen source snapshot.

### 028: Flares

- `verification/article-source-audit.json` — not captured by the original frozen source snapshot.

### 029: Car-price

- `audit/data-audit.json` — JSON includes observations/annotations/previews.
- `audit/duplicate-groups.json` — JSON includes observations/annotations/previews.
- `audit/official-unlabeled-overlaps.json` — JSON includes observations/annotations/previews.
- `audit/prior-blocked-data-audit.json` — JSON includes observations/annotations/previews.
- `audit/proposed-split-membership.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/common_ensemble_mean-heldout.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/common_ensemble_mean-validation.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/common_ensemble_median-heldout.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/common_ensemble_median-validation.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/conditional_mean-heldout.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/conditional_mean-validation.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/conditional_median-heldout.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/conditional_median-validation.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/extra_trees_L1-heldout.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/extra_trees_L1-validation.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/extra_trees_L2-heldout.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/extra_trees_L2-validation.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/gbr_L1-heldout.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/gbr_L1-validation.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/gbr_L2-heldout.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/gbr_L2-validation.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/hgb_L1-heldout.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/hgb_L1-validation.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/hgb_L2-heldout.csv` — externally sourced or generated data/output payload.
- `reused-v2-study/selection/hgb_L2-validation.csv` — externally sourced or generated data/output payload.

### 030: AltScore

- `feature-cache-v2/cell_features.csv` — externally sourced or generated data/output payload.
- `feature-cache-v2/mobility_grid_context.csv` — externally sourced or generated data/output payload.
- `feature-cache-v2/split-membership.json` — observation-bearing JSON or per-row label/reference file.

### 032: Eye Tracking

- `local-data-inventory.json` — source-data inventory includes derived per-item observations.

### 034: Metafood

- `sources/archive-files/MTF_Challenge-20240418T205428Z-001/MTF_Challenge/source-files/eval/sample_solution.csv` — externally sourced or generated data/output payload.
- `sources/archive-files/MTF_Challenge/MTF_Challenge/source-files/eval/sample_solution.csv` — externally sourced or generated data/output payload.
- `sources/archive-files/ground_truth_scaled/test.mlp` — not code, prompt, documentation or construction metadata.
- `sources/archive-files/phase_2_data_and_scripts/example_transform/transform_commented.json` — unassessable JSON.
- `sources/local-inventory.json` — source-data inventory includes derived per-item observations.
