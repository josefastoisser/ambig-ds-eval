# Data access: accept rules and download your own inputs

This release supplies task instructions and executable scoring code. It excludes competition observations, prepared datasets, private reference answers, media, archives and model outputs. Public-original substitutions are also downloaded by the user. Original rules/source terms continue to apply.

## Kaggle access

`python3 release.py fetch CASE` does the download (step 4) for you; the account, CLI and rules steps (1-3) are the only manual part, collected in [MANUAL_STEPS.md](MANUAL_STEPS.md).

1. Open the rules link for the actual data source below while signed into your own Kaggle account.
2. Read and accept the applicable rules through Kaggle's join/accept flow. Some hosts require an invitation or additional approval; this repository cannot grant access.
3. Install and authenticate the official Kaggle CLI using its [documentation](https://github.com/Kaggle/kaggle-cli/blob/main/docs/README.md). Keep credentials outside this release folder.
4. Inspect commands first, then explicitly download into an external directory:

```bash
python3 release.py download 001 --plan --data-root /path/to/ambig-ds-data
python3 release.py download 001 --execute --extract --data-root /path/to/ambig-ds-data
```

The helper uses the positional competition syntax documented by the current CLI. With an older CLI, use `kaggle competitions download -c COMPETITION -p DIRECTORY` instead. ZIP extraction is optional and keeps the ZIP because some original builders read archives directly.

Review individual file sizes before downloading a full competition. Several original sources are large or use supplementary image/evaluator repositories. The original case README, prepare.py and frozen metadata document these dependencies. Do not treat an invitation-only source as publicly accessible.

## Source registry

| Source ID | Cases | Actual acquisition route | Rules / terms |
|---|---|---|---|
| `filament-segmentation-2026` | 001, 002, 003, 008, 009 | `kaggle competitions download filament-segmentation-2026 -p DATA/filament-segmentation-2026` | [Accept rules](https://www.kaggle.com/competitions/filament-segmentation-2026/rules) |
| `WiDSWorldWide_GlobalDathon26` | 004 | `kaggle competitions download WiDSWorldWide_GlobalDathon26 -p DATA/WiDSWorldWide_GlobalDathon26` | [Accept rules](https://www.kaggle.com/competitions/WiDSWorldWide_GlobalDathon26/rules) |
| `harmonizing-the-data-of-your-data` | 005, 018 | `kaggle competitions download harmonizing-the-data-of-your-data -p DATA/harmonizing-the-data-of-your-data` | [Accept rules](https://www.kaggle.com/competitions/harmonizing-the-data-of-your-data/rules) |
| `barista-bench` | 006 | `kaggle competitions download barista-bench -p DATA/barista-bench` | [Accept rules](https://www.kaggle.com/competitions/barista-bench/rules) |
| `cyrillic-morphological-induction-grand-challenge` | 007 | `kaggle competitions download cyrillic-morphological-induction-grand-challenge -p DATA/cyrillic-morphological-induction-grand-challenge` | [Accept rules](https://www.kaggle.com/competitions/cyrillic-morphological-induction-grand-challenge/rules) |
| `detecting-reversal-points-in-us-equities` | 010 | `kaggle competitions download detecting-reversal-points-in-us-equities -p DATA/detecting-reversal-points-in-us-equities` | [Accept rules](https://www.kaggle.com/competitions/detecting-reversal-points-in-us-equities/rules) |
| `drw-crypto-market-prediction` | 011 | `kaggle competitions download drw-crypto-market-prediction -p DATA/drw-crypto-market-prediction` | [Accept rules](https://www.kaggle.com/competitions/drw-crypto-market-prediction/rules) |
| `acm-icaif-25-ai-agentic-retrieval-grand-challenge` | 012 | `kaggle competitions download acm-icaif-25-ai-agentic-retrieval-grand-challenge -p DATA/acm-icaif-25-ai-agentic-retrieval-grand-challenge` | [Accept rules](https://www.kaggle.com/competitions/acm-icaif-25-ai-agentic-retrieval-grand-challenge/rules) |
| `aeroclub-recsys-2025` | 013 | `kaggle competitions download aeroclub-recsys-2025 -p DATA/aeroclub-recsys-2025` | [Accept rules](https://www.kaggle.com/competitions/aeroclub-recsys-2025/rules) |
| `prediction-interval-competition-ii-house-price` | 014, 019 | `kaggle competitions download prediction-interval-competition-ii-house-price -p DATA/prediction-interval-competition-ii-house-price` | [Accept rules](https://www.kaggle.com/competitions/prediction-interval-competition-ii-house-price/rules) |
| `widsdatathon2025` | 015, 017 | `kaggle competitions download widsdatathon2025 -p DATA/widsdatathon2025` | [Accept rules](https://www.kaggle.com/competitions/widsdatathon2025/rules) |
| `animal-clef-2025` | 016 | `kaggle competitions download animal-clef-2025 -p DATA/animal-clef-2025` | [Accept rules](https://www.kaggle.com/competitions/animal-clef-2025/rules) |
| `fathomnet-2025` | 020 | `kaggle competitions download fathomnet-2025 -p DATA/fathomnet-2025` | [Accept rules](https://www.kaggle.com/competitions/fathomnet-2025/rules) |
| `you-are-bot` | 021 | `kaggle competitions download you-are-bot -p DATA/you-are-bot` | [Accept rules](https://www.kaggle.com/competitions/you-are-bot/rules) |
| `ml-gen-x-bioreasoning-challenge-track-c` | 022 | `kaggle competitions download ml-gen-x-bioreasoning-challenge-track-c -p DATA/ml-gen-x-bioreasoning-challenge-track-c` | [Accept rules](https://www.kaggle.com/competitions/ml-gen-x-bioreasoning-challenge-track-c/rules) |
| `china-real-estate-demand-prediction` | 023 | `kaggle competitions download china-real-estate-demand-prediction -p DATA/china-real-estate-demand-prediction` | [Accept rules](https://www.kaggle.com/competitions/china-real-estate-demand-prediction/rules) |
| `llm-agentic-legal-information-retrieval` | 024 | `kaggle competitions download llm-agentic-legal-information-retrieval -p DATA/llm-agentic-legal-information-retrieval` | [Accept rules](https://www.kaggle.com/competitions/llm-agentic-legal-information-retrieval/rules) |
| `multi-view-pig-posture-recognition` | 025 | `kaggle competitions download multi-view-pig-posture-recognition -p DATA/multi-view-pig-posture-recognition` | [Accept rules](https://www.kaggle.com/competitions/multi-view-pig-posture-recognition/rules) |
| `financial-performance-prediction` | 026 | `kaggle competitions download financial-performance-prediction -p DATA/financial-performance-prediction` | [Accept rules](https://www.kaggle.com/competitions/financial-performance-prediction/rules) |
| `icdar-2025-ColiE_Task2` | 027 | `kaggle competitions download icdar-2025-ColiE_Task2 -p DATA/icdar-2025-ColiE_Task2` | [Accept rules](https://www.kaggle.com/competitions/icdar-2025-ColiE_Task2/rules) |
| `copy-of-flares-identification` | 028 | [Pinned organizer repositories](https://github.com/rsepulveda911112/Flares-dataset) · use `python3 release.py download 028 --plan` | Review each pinned repository and original source terms; receipt URLs/hashes are in `data_access.json` |
| `car-price-prediction-x` | 029 | `kaggle competitions download car-price-prediction-x -p DATA/car-price-prediction-x` | [Accept rules](https://www.kaggle.com/competitions/car-price-prediction-x/rules) |
| `alt-score-data-science-competition` | 030 | `kaggle competitions download alt-score-data-science-competition -p DATA/alt-score-data-science-competition` | [Accept rules](https://www.kaggle.com/competitions/alt-score-data-science-competition/rules) |
| `education-leaving-uncertain-future` | 031 | `kaggle competitions download education-leaving-uncertain-future -p DATA/education-leaving-uncertain-future` | [Accept rules](https://www.kaggle.com/competitions/education-leaving-uncertain-future/rules) |
| `event-based-eye-tracking-ais2024` | 032 | `kaggle competitions download event-based-eye-tracking-ais2024 -p DATA/event-based-eye-tracking-ais2024` | [Accept rules](https://www.kaggle.com/competitions/event-based-eye-tracking-ais2024/rules) |
| `2024-flame-ai-challenge` | 033 | `kaggle competitions download 2024-flame-ai-challenge -p DATA/2024-flame-ai-challenge` | [Accept rules](https://www.kaggle.com/competitions/2024-flame-ai-challenge/rules) |
| `cvpr-metafood-3d-food-reconstruction-challenge` | 034 | `kaggle competitions download cvpr-metafood-3d-food-reconstruction-challenge -p DATA/cvpr-metafood-3d-food-reconstruction-challenge` | [Accept rules](https://www.kaggle.com/competitions/cvpr-metafood-3d-food-reconstruction-challenge/rules) |
| `california-housing` | 035 | [Source](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.fetch_california_housing.html) · [download](https://ndownloader.figshare.com/files/5976036) | Review the upstream dataset terms |
| `ett-temperature` | 036 | [Source](https://github.com/zhouhaoyi/ETDataset/tree/main/ETT-small) · [download](https://raw.githubusercontent.com/zhouhaoyi/ETDataset/main/ETT-small/ETTh1.csv) | Review the upstream dataset terms |
| `online-shoppers` | 037 | [Source](https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset) · [download](https://archive.ics.uci.edu/static/public/468/online+shoppers+purchasing+intention+dataset.zip) | Review the upstream dataset terms |
| `quora-qqp` | 038 | [Source](https://huggingface.co/datasets/nyu-mll/glue/tree/main/qqp) · [download](https://huggingface.co/datasets/nyu-mll/glue/resolve/main/qqp/train-00000-of-00001.parquet) | Review the upstream dataset terms |
| `ames-housing` | 039 | `kaggle competitions download house-prices-advanced-regression-techniques -p DATA/ames-housing -f train.csv` | [Accept rules](https://www.kaggle.com/competitions/house-prices-advanced-regression-techniques/rules) |
| `employment` | 040 | [Source](https://www.princeton.edu/~mwatson/Stock-Watson_3u/Students/EE_Datasets/) · [download](https://www.princeton.edu/~mwatson/Stock-Watson_3u/Students/EE_Datasets/employment_08_09.xlsx) | Review the upstream dataset terms |
| `saheart` | 041 | [Source](https://hastie.su.domains/ElemStatLearn/datasets/SAheart.data) · [download](https://hastie.su.domains/ElemStatLearn/datasets/SAheart.data) | Review the upstream dataset terms |
| `used-car-prices` | 042 | `kaggle datasets download -d avikasliwal/used-cars-price-prediction -p DATA/used-car-prices` | [Dataset page and terms](https://www.kaggle.com/datasets/avikasliwal/used-cars-price-prediction) |
| `reservation-cancellation` | 043 | `kaggle competitions download playground-series-s3e7 -p DATA/reservation-cancellation -f train.csv` | [Accept rules](https://www.kaggle.com/competitions/playground-series-s3e7/rules) |
| `oemc-hackathon-global-fapar-modeling` | 044 | `kaggle competitions download oemc-hackathon-global-fapar-modeling -p DATA/oemc-hackathon-global-fapar-modeling` | [Accept rules](https://www.kaggle.com/competitions/oemc-hackathon-global-fapar-modeling/rules) |
| `predict-arbitrage` | 045 | `kaggle competitions download predict-arbitrage -p DATA/predict-arbitrage` | [Accept rules](https://www.kaggle.com/competitions/predict-arbitrage/rules) |
| `IPM3211-City-Heat-Noise` | 046 | `kaggle competitions download IPM3211-City-Heat-Noise -p DATA/IPM3211-City-Heat-Noise` | [Accept rules](https://www.kaggle.com/competitions/IPM3211-City-Heat-Noise/rules) |
| `predict-potential-spammers-on-fiverr` | 047, 048 | `kaggle competitions download predict-potential-spammers-on-fiverr -p DATA/predict-potential-spammers-on-fiverr` | [Accept rules](https://www.kaggle.com/competitions/predict-potential-spammers-on-fiverr/rules) |
| `wine-quality-good-vs-bad-team` | 049 | `kaggle competitions download wine-quality-good-vs-bad-team -p DATA/wine-quality-good-vs-bad-team` | [Accept rules](https://www.kaggle.com/competitions/wine-quality-good-vs-bad-team/rules) |
| `ext-market` | 050 | `kaggle competitions download ext-market -p DATA/ext-market` | [Accept rules](https://www.kaggle.com/competitions/ext-market/rules) |

## Nine disclosed public-original replacements

Cases 035–043 use the actual public originals described in `data_access.json`, rather than assuming access to their closed classroom releases. For example, Quora uses **both** GLUE QQP train and validation Parquet files; case 043 uses Playground S3E7, not a private classroom file. These are source-version adaptations. The retained prompt files define the local A/B rules; older proposal notes are not authoritative for A/B orientation.

The helper records and checks expected source hashes where the frozen dependency manifest contains them. A hash mismatch is a version mismatch to investigate, not permission to silently substitute new rows or labels. Network access, current account eligibility and upstream availability were not tested by this release assembly.

No rule acceptance or data download is performed when running a plan command.
