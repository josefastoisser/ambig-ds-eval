# Preparation prerequisites

All 50 primary prompt sets, A/B grading entry points, clarification cards and preparation source files are included. Data is deliberately absent. This table describes **additional locked construction materials beyond the ordinary external dataset inputs**; it does not claim that the other builders were executed or that all upstream data sources remain accessible.

The 13 cases below have missing locked historical materials in a fresh code-only checkout. Each exact path is listed in `preparation_dependencies.json`; the unmodified builders retain their checks. Data-bearing intermediate files were intentionally omitted. If you hold a copy, put it at `../ambig-ds-locked-inputs/NNN/<path below>` (NNN is the case number); `release.py prepare` copies it into the working tree and stops only if a file is still missing. Some must be regenerated from permitted downloads using the included research code, rather than downloaded directly as original competition files.

| Case | Name | Missing locked material files |
|---|---|---|
| [007](../cases/007/README.md) | Cyrillic | 1 |
| [008](../cases/008/README.md) | Solar merge/separate | 1 |
| [009](../cases/009/README.md) | Solar union/majority | 1 |
| [016](../cases/016/README.md) | AnimalCLEF aggregation | 1 |
| [018](../cases/018/README.md) | Proteomics numeric credit | 1 |
| [022](../cases/022/README.md) | BioReasoning Track C | 3 |
| [023](../cases/023/README.md) | China real-estate demand | 1 |
| [026](../cases/026/README.md) | Financial | 2 |
| [027](../cases/027/README.md) | ICDAR | 1 |
| [029](../cases/029/README.md) | Car-price | 2 |
| [030](../cases/030/README.md) | AltScore | 3 |
| [032](../cases/032/README.md) | Eye Tracking | 1 |
| [034](../cases/034/README.md) | Metafood | 1 |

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

### 027: ICDAR

- `audit/content-groups.jsonl` — not captured by the original frozen source snapshot.

### 029: Car-price

- `audit/data-audit.json` — JSON includes observations/annotations/previews.
- `audit/proposed-split-membership.csv` — externally sourced or generated data/output payload.

### 030: AltScore

- `feature-cache-v2/cell_features.csv` — externally sourced or generated data/output payload.
- `feature-cache-v2/mobility_grid_context.csv` — externally sourced or generated data/output payload.
- `feature-cache-v2/split-membership.json` — observation-bearing JSON or per-row label/reference file.

### 032: Eye Tracking

- `local-data-inventory.json` — source-data inventory includes derived per-item observations.

### 034: Metafood

- `sources/local-inventory.json` — source-data inventory includes derived per-item observations.
