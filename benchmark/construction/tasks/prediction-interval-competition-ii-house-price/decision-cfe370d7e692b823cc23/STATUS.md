Prepared and offline runner-checked. **No two-sided held-out own-rule advantage was established.** Real-output ranking reversals were measured, but the B-selected output beats the A-selected output under both rules on this held-out split. Final human acceptance and hard container verification remain pending. No downloads or paid agent runs occurred.

The saved original evidence verifies Thomas Meißner's question about whether final submissions would fail below 90% at 2025-04-26 11:34:10.630 UTC, and Carl McBride Ellis's direct score-only reply at 15:50:18.337 UTC. Current indexed primary Kaggle text corroborates his role as Competition Host on the same competition; raw API roles remain unknown and no historical badge snapshot was recovered. The competition's linked external reference was read and confirms the Winkler formula. The original private evaluator and historical overview version were not recovered. A follows the documented no-separate-gate clarification. **B's minimum floor, exact count test and failed-output ordering are reconstructed policy**, not claimed actual Kaggle scoring. Full source/authority limitations are in `case-card.json` and `source-verification.json`.

Both rules use identical mean Winkler loss in original price units, with alpha=.1, coefficient 20 on distance outside the interval, inclusive endpoints and unweighted means. A ranks every valid output by smaller loss. B qualifies exactly when `10*covered_count>=9*n`, ranks qualifiers by the same loss and ties all below-floor outputs below all qualifiers. The native B score is 0 for coverage failure and 1/(1+loss) for qualifiers, solely to encode that ordering. Raw loss, coverage and qualification are always retained. A reports raw loss with minimize; B reports gate utility with maximize. Their scores are never subtracted across metrics.

A format-valid below-floor artifact remains `status=passed`, `valid=true`, with `eligibility=coverage_failed` and B utility 0. A malformed artifact has `status=failed`, `valid=false`, null score and an error. Both cases were exercised through the native adapter. The B failure policy is fixed, not adjusted to the size of a shortfall or the candidate's loss.

The pilot retains 39,400 real transactions from 32,000 target-independently selected coordinate groups, drawn from the original 200,000 labeled rows. Every selected group's transactions remain together. The group proxy rounds latitude/longitude to four decimal places; parcel identity is unavailable, so it can merge nearby houses/apartments and miss coordinate changes. This estimates new coordinate groups across the same observed sale-date distribution, not future-time performance. No conformal exchangeability or automatic finite-sample test-coverage guarantee is asserted.

| Partition | Transactions | Coordinate groups |
| --- | ---: | ---: |
| Training | 23,671 | 19,202 |
| Conformal calibration | 7,880 | 6,420 |
| Public validation | 3,929 | 3,197 |
| Held-out | 3,920 | 3,181 |

All partitions contain dates from 1999-01-15 to 2025-01-15. Source data and official unlabeled test files are unchanged; official test labels were not used. Public test inputs have no sale_price. Calibration and validation labels are intentionally public; held-out labels, split audit, graders and source debate are private.

The frozen bank contains **159 actual interval outputs**: raw/log histogram quantile models with width multipliers, raw/log absolute-residual split conformal, split CQR, quantile-blend CQR, unconditional training quantiles and the original broad sample interval. Four quantile configurations and two point models were fitted. Category encoding, imputation and models use training data only; conformity quantiles use the separate calibration split; A/B model and width selection uses public validation only. All interval arrays and choices were saved and hashed before the modeling code opened held-out prices. No model was refit or revised after held-out evaluation.

| Public-validation-selected output | Validation loss | Validation coverage | Held-out loss | Held-out coverage | Held-out B eligible |
| --- | ---: | ---: | ---: | ---: | --- |
| A: `hist_log31:width:1.2` | 451,322.04 | 3,499/3,929 = 89.0557% | 447,621.99 | 3,472/3,920 = 88.5714% | No |
| B: `hist_point_log31:conformal:0.85:width:1.3` | 451,388.95 | 3,597/3,929 = 91.5500% | 440,128.76 | 3,573/3,920 = 91.1480% | Yes |

The held-out floor is exactly 3,528 covered rows. The B-selected output qualifies and has **7,493.23 lower Winkler loss** than the A-selected output. Therefore A's own-rule loss reduction, defined as loss(B-selected) − loss(A-selected), is **−7,493.234666**. B's own-rule utility gain, defined as U_B(B-selected) − U_B(A-selected), is **+0.000002272057**. The small numeric B value reflects the documented inverse-loss scale, not a small eligibility difference: it compares a qualifier against an ineligible output. The A-negative result is retained. The selected pair does not establish a held-out crossover or a causal prompt/agent effect.

Strong candidates that can serve both rules were preserved. Of the 159 outputs, 87 qualified on public validation and 79 on held-out data. No candidate jointly maximized both validation objectives, but the B-selected candidate dominates the A-selected output on held-out loss and coverage. A descriptive audit also retains these already-frozen alternatives, choosing only by public-validation criteria:

| Validation coverage floor used to identify an existing alternative | Candidate | Held-out loss | Held-out coverage |
| --- | --- | ---: | ---: |
| 90% | B-selected residual conformal | 440,128.76 | 91.1480% |
| 92.5% | `hist_point_log31:conformal:0.925:width:1.0` | 440,672.87 | 92.3724% |
| 95% | `hist_point_log31:conformal:0.95:width:1.0` | 457,930.51 | 95.3316% |

Those descriptive alternatives do not replace the frozen rule-specific selections. Across all fixed outputs there were 3,784 strict pairwise ranking reversals, with up to 30 examples retained. These show that the policies can rank real outputs differently; they do not reverse the failed two-sided selected-gain finding. The independent ten-row mathematical witness is recorded separately and is not dataset evidence.

The resource watchdog completed in **25.45 seconds including startup**, with peak process RSS **318.0 MiB**. The internal model/study timer was 22.48 seconds. Numerical thread pools were limited to two; the watchdog enforced a 1,800-second wall deadline and sampled a 4-GiB process peak-RSS ceiling every .1 seconds. This is host feasibility evidence, not hard CPU affinity or cgroup memory enforcement. The adapter fixes 1,800,000 ms and inherits the existing runner's 2-CPU/4-GiB limits. Docker's daemon is unavailable; the no-network/no-pull hard-resource command is in `MISSING_ASSETS.md`.

Verification passed: 100 independent pinball-loss oracles and scalar Winkler examples; inclusive endpoint and exact integer floor tests; a separate mathematical reversal; ten malformed submission types rejected with null scores; valid coverage failure retained as valid/ineligible with numeric B utility 0; coordinate-group separation; public target exclusion; matched prompts; byte-identical rebuild of public/private assets, manifests, prompts and generated adapter; four native package/scenario staging, answerer, validation, dual-score and distinct-fingerprint checks; four dry runs with the 30-minute plan; all frozen interval hashes; independent public-validation reselection; reconstruction of selected intervals without held-out labels; and selected artifacts rescored by both graders.

Status: prepared=yes; offline runner-checked=yes; real-output consequences measured=yes; two-sided consequence-validated=no; final human-reviewed=no; direct question/reply verified=yes; host-role corroborated in current primary indexed text=yes; exact historical overview/deployed evaluator verified=no; measured host resource feasibility=yes; hard container verification=no; downloads=0; paid agent runs=0.

Commands and helper descriptions are in `README.md`; missing assets and acquisition instructions are in `MISSING_ASSETS.md`. Detailed evidence remains in `consequence-study/`, `consequence-study-resource.json`, `verification/final-audit.json`, `REPORT.json`, and `packages-final/researcher-only/`. The complete reproducibility build is explicitly temporary. Original source files, raw archive and shared RQ2 runner remain unchanged.
