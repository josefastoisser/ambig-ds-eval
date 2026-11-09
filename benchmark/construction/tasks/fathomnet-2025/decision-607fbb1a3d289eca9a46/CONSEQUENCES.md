# Exploratory candidate-bank consequences

Public validation selected the following fixed candidates. Lower mean hierarchical loss is better. All401 test ROIs are scored, including80 from four unseen fitting classes. No test-driven changes to the population, bank, split or tie rule were made. Prior annotation inspection prevents an untouched confirmatory claim.

| Candidate | Validation A | Validation B | Held-out A | Held-out B |
|---|---:|---:|---:|---:|
| A-selected / validation-best shared | 5.853933 | 5.853933 | 6.216958 | 6.216958 |
| B-selected | 10.831461 | 4.985019 | 11.069825 | 5.309227 |
| Strong shared ensemble, original-only | 5.970037 | 5.970037 | 5.705736 | 5.705736 |
| Shared ensemble, B expected loss | 11.910112 | 4.985019 | 11.940150 | 4.877805 |
| Constant Animalia | 12.000000 | 5.097378 | 12.000000 | 4.947631 |
| Train majority | 8.513109 | 8.513109 | 8.458853 | 8.458853 |
| All unknown / blank | 12.000000 | 12.000000 | 12.000000 | 12.000000 |

A selects `logistic_0.1__expected_A`; B selects `logistic_1__backoff_extended_0.8`. The validation-best shared candidate is the same as A. Ties use fixed lexical candidate names: B has two public-validation co-winners.

| Own rule | Other selection loss minus own selection loss | Fixed utility gain | 95% group-bootstrap interval for loss reduction |
|---|---:|---:|---|
| A | 4.852868 | 0.404406 | [3.869471, 5.698610] |
| B | 0.907731 | 0.075644 | [0.608412, 1.174018] |

Bootstrap:5000 paired resamples of56 whole acquisition groups, seed2026, ROI-weighted means with all sampled group members retained. These conditional percentile intervals are exploratory and do not include model-selection uncertainty. Positive gains compare the two independently validation-selected outputs under the SAME own rule; differences between absolute A/B scores are not gains.

The selected B output makes333/401 outside-original predictions; it is valid under both rules, with the shared A12 penalty where applicable. Exact target accuracy is8.23% for A-selected and4.99% for B-selected. The coarse output is not evidence of better exact classification.

Important held-out limitations: constant Animalia beats the selected B output under B (4.947631 vs5.309227). The ensemble B decoder also beats it (4.877805), while the original-only ensemble beats selected A under A (5.705736 vs6.216958). They were retained rather than replacing the public-validation selections after test inspection. The taxonomy objective can reward very coarse predictions; strong common solutions remain credible. These bank-conditioned findings do not establish an unavoidable tradeoff for every possible solver.

Of157 candidate configurations,88 have unique test prediction vectors. Deduplicated comparison: 2401 reversals and 41 ties broken among3828 pairs. The raw6374 reversal count includes repeated vectors and is not the primary count. No independent significance claim is made for these dependent pairs.

Mathematical witness, separate from empirical results: for an Octopus rubescens reference, Octopus costs12 under A and1 under B; Ophiuroidea costs8 under both. Source distances match for all36,864 extended taxon pairs and are bounded0..12.

| Test class absent from fitting | ROIs | A-selected loss (A=B) | B-selected loss under A | B-selected loss under B |
|---|---:|---:|---:|---:|
| Delectopecten | 53 | 9.037736 | 10.943396 | 7.603774 |
| Gersemia juliepackardae | 11 | 7.636364 | 12.000000 | 6.000000 |
| Ptychogastria polaris | 2 | 9.000000 | 9.000000 | 9.000000 |
| Serpulidae | 14 | 8.142857 | 10.500000 | 6.571429 |

Across the80 unseen-target ROIs, selected A has mean8.6875 under either rule; selected B has10.9625 under A and7.2375 under B. These records were never removed. The full79-name taxonomy remains available; no broader equivalences or external taxa were invented.

Cheap bank feasibility: 69.01seconds end-to-end including imports and reporting; 704.25MiB peak RSS. Numerical thread limits2, forest n_jobs1, no hard host affinity. Feature extraction and model timings are retained in consequences.json. No downloads, new weights or paid agents. Native Docker execution remains unverified.

Evidence: consequence-study/candidate-bank.json, selection-before-private-scoring.json, predictions/{validation,test}/, consequences.json, consequence-study-resource.json, verification/selected-bank-analysis.json, integrity.json and native-selected.json. All628 public-validation/held-out dual scores were independently recomputed; selections and artifact hashes match the pre-private-scoring record.
