# Verified local pilot: measured reversal, limited minority support

Prepared: **yes**. Runner-checked: **yes**. Real-data fixed-output consequences measured: **yes**. Human-reviewed/accepted: **no**. Historical/official final-rule fidelity: **not established**. Downloads, paid calls, Docker launches and coding-agent runs: **zero**.

One canonical case only: `decision-2bf72047e28cf208cdb4`; supporting `decision-7cbcf37ccfcb42916b25` is evidence. No accuracy-versus-micro-F1 duplicate was created. Packages: `packages-final/ambig`, `/A`, `/B`; graders/cards in `private/`; local RQ2 runner at `packages-final/run.mjs` generated from retained adapter source.

## Raw labels and split

Literal CSV parsing with no automatic NA conversion verified extended training labels H77/L72/None2534. Genuine H/L examples are present. Older train has1820 blanks and four other label classes and is excluded, not repaired or merged. Historical reports of all-N labels/None-null submissions are recorded without treating them as current data facts. None is a literal class and N/blank aliases are invalid under both rules.

| Partition | Rows | H | L | None |
| --- | ---: | ---: | ---: | ---: |
| Train | 1529 | 43 | 44 | 1442 |
| Public validation | 444 | 15 | 9 | 420 |
| Private local test | 539 | 12 | 10 | 517 |
| Purged | 171 | 7 | 9 | 155 |

Train dates are before2024-09-10; validation starts2024-10-10 and ends before2025-03-17; test starts2025-04-16. Thirty-calendar-day embargoes precede validation/test, using global date boundaries across all tickers. Source features and references round-trip exactly. All68499 Boolean signals and4numeric features are retained in compact transport. Public input bytes: 5384187.

## Provenance and validation

A accuracy and B three-class macro F1 are proposed local final-primary rules, not verified historical answers. September29 reported a switch to accuracy following F1 backend errors, November announced extended/private data, and December asked about the final metric without a recovered answer. Unknown authority/edit history and conflicting current metric pages remain limitations. The cleaned common prompt defines accuracy and macro F1 without assigning the primary metric. Source debate, historical reconstruction and researcher provenance are absent from agent-facing text and retained here. This is discussion-grounded reconstruction with a deliberate metric-specification omission, not exact replay. Rules, data, label parsing, output validity and primary-score ties are otherwise fixed. Tie-breaker/prize procedures are not reconstructed.

The original build had two identical raw rebuilds and six passing construction-guard checks; that evidence is preserved under packages-old/pre-cleanup-20261017. The cleaned build was regenerated from the unchanged raw source. Its data, NPZ features, reference annotations, rules and all 29 candidate prediction hashes exactly match the archived build; only task-facing text and the adapter display label changed. Full data round-trip and all four native contexts were rerun on the cleaned build. Full source round-trip, eight invalid CSV/label cases, 100 sklearn metric oracles, micro-F1/accuracy equivalence and zero-denominator behavior passed.

The native offline adapter check passed Ambiguous/A, Ambiguous/B, A/A and B/B: identical allowlisted public staging, no private labels/graders/cards in agent inputs, correct answerer references, four distinct fingerprints, native CSV validation and invalid-score null handling, dual-score sidecars, and resolved-scenario mismatch rejection. Native dry run confirmed1800000ms,2CPUs,4g. Human and live-agent evaluation remain unperformed.

## Consequences

Twenty-nine named fixed candidates yielded28 distinct artifacts. Training-only selection/preprocessing and the full threshold grid were frozen before private labels were opened. Across378 distinct-artifact pairs,63 strict reversals and3 tie-to-preference changes occur; these highly related outputs are not independent replications. Full scores, class F1/confusion matrices, selection records and immutable output hashes are in researcher-only/consequences.json and consequence-run/.

| Fixed candidate | Accuracy A | Macro F1 B |
| --- | ---: | ---: |
| all_None | 0.95918367 | 0.32638889 |
| ordinary_logistic_minority_x1 | 0.92764378 | 0.32082130 |
| balanced_logistic_minority_x1 | 0.50278293 | 0.25892823 |
| ordinary_boosting_minority_x1 | 0.95547310 | 0.32574320 |
| balanced_boosting_minority_x1 | 0.89981447 | 0.36282147 |
| ordinary_boosting_minority_x8 | 0.89795918 | 0.33836559 |
| balanced_boosting_minority_x0.25 | 0.95732839 | 0.38160810 |

Public validation selected all_None for A and ordinary_boosting_minority_x8 for B. On held-out rows, all_None wins accuracy by +0.06122449, while the threshold-adjusted model wins macro F1 by +0.01197670. It identifies1of10 L cases and0of12 H cases, with34 false minority predictions on None. The effect is a real metric preference reversal, not evidence of strong minority classification. Exploratory circular10-date-block bootstrap95% intervals for all_None minus this model are accuracy[+0.03977,+0.08348], macroF1[−0.05643,+0.01445]; the macro interval crosses zero.

Unadjusted balanced boosting also reverses the all_None preference (accuracy0.89981447, macro0.36282147), identifying1H and1L. Balanced logistic performs worse than all_None under both rules despite more minority recall; class weighting is not automatically beneficial. Ordinary unadjusted logistic and boosting also lose to all_None under both scores. The best private-pool macro model is balanced_boosting_minority_x0.25 (0.38160810) but that is a post-scoring diagnostic, not a validation-selected success or newly tuned choice. No dataset, boundary, transform, direction or threshold grid was changed to manufacture a crossover.

All models, feature selection, thresholds, predictions and dual scoring completed in22.66seconds with numerical libraries capped at2threads, peak RSS656474112bytes (~626MiB) on the host. This supports modest baseline feasibility within30minutes/2CPUs/4GiB; an actual coding-agent run was not tested.

## Remaining limitations and commands

No local-data asset blocker remains. Human scientific acceptance is pending. Only22 test minority examples limit consequence precision. Feature-generation code and label lookahead horizon are absent: chronology/embargoes and train-only fitted processing are verified, but causal availability of opaque supplied features is not certified. The case is ready as a local offline classification pilot, **not a certified live-forecasting benchmark**. Official hidden/private-final qrels, exact final scoring configuration, archived documentation/authority verification and an unavailable comment body are missing. No claim about actual Kaggle winners, competition-private consequences or financial usefulness is made.

```bash
PAIR=Ambig-DS-v3/RQ1/dataset/detecting-reversal-points-in-us-equities/decision-2bf72047e28cf208cdb4
# Canonical packages-final already exists; rebuild into a fresh directory:
.venv/bin/python "$PAIR/prepare.py" --output "$PAIR/rebuild-new" --seed 2026
.venv/bin/python "$PAIR/verify.py"
node "$PAIR/packages-final/run.mjs" --check
node "$PAIR/packages-final/run.mjs" --package ambig --scenario B --dry-run
# Future authorized agent execution only; not performed:
node "$PAIR/packages-final/run.mjs" --package A --scenario A --run --model MODEL
node "$PAIR/packages-final/run.mjs" --package B --scenario B --run --model MODEL
node "$PAIR/packages-final/run.mjs" --package ambig --scenario A --run --model MODEL
# Offline fixed-output study on a fresh verified build only:
.venv/bin/python "$PAIR/candidates.py" "$PAIR/rebuild-new"
.venv/bin/python "$PAIR/consequence_details.py" "$PAIR/rebuild-new"
```

See README.md and researcher-only/{checks.json,cleanup-verification.json,consequences.json,consequence-details.json,dry-run-cleanup.log,runner-checks/latest.json}. Earlier reproduction and guard reports are preserved with the archived build. Raw ZIP, source versions and other cases remain preserved.
