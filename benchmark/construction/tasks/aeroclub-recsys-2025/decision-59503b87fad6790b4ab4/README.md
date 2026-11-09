# Aeroclub: which flight-search sessions count?

**Canonical package:** [`packages-final/`](packages-final/). Prepared and checked in all four native package/scenario contexts. Ready for an exploratory agent pilot. **Limited consequence diagnostic; not a demonstrated two-way performance trade-off.** Current machine-readable status is [`READINESS.json`](READINESS.json); the frozen case card records the earlier construction decision, not final readiness.

## Task and evaluation choice

Rank all flight options in each business-travel search session. Exactly one was chosen by the traveler. A hit means that option appears in the top three.

- **A:** average hits only over sessions with **more than 10** options.
- **B:** average hits over **all** sessions.
- **Ambiguous:** describes HitRate@3 and the shared submission contract, omitting only this coverage rule. A/B add the corresponding coverage sentence. The answerer gets the matching specification and public facts.

Current recovered official documentation establishes A. A participant asked another participant whether small sessions had been excluded from his local validation. B is the discussed all-session alternative. This is a **documented metric-omission intervention**, not a verified replay of historically ambiguous official instructions. Provenance stays in researcher files, outside agent prompts and answerer cards.

## Data and construction

Raw downloads are unchanged. All 105,539 training sessions were audited for a common request time and exactly one positive option; the source has 18,145,372 option rows. Session IDs were sampled by fixed hash, independently of targets/results, from chronological date ranges. Every selected session retains all its original options and every feature except the Pandas serialization index. CSV replaces Parquet to avoid an agent-side reader dependency.

| Split | Sessions | Option rows | 1–3 options | 4–10 options | >10 options |
|---|---:|---:|---:|---:|---:|
| Train | 3,000 | 544,128 | 175 | 275 | 2,550 |
| Public validation | 1,000 | 196,844 | 66 | 106 | 828 |
| Private test | 1,000 | 137,785 | 61 | 85 | 854 |

Train ends August 24, validation spans August 25–September 26, test spans September 27–October 29, 2024. Sessions and option IDs do not cross splits. The agent receives labeled train/validation and unlabeled test, factual feature documentation and an ordered submission template. Public inputs total about 364 MiB. Submission `Id,ranker_id,selected` contains a complete 1..N rank permutation per session in test row order.

## Measured consequences

The frozen bank contains 23 distinct prediction files: price/time/policy heuristics, four gradient-boosting training policies, and size-gated hybrids combining the learned models. Both rules can select any candidate. All validation choices and test predictions were written and hashed before opening private labels.

| Selection on public validation | Test A | Test B |
|---|---:|---:|
| A-selected: shared option-weighted boosting | 0.375878 | 0.453 |
| B-selected: session-weighted model for small sessions, option-weighted model for large | 0.375878 | 0.458 |

**ΔA = 0; ΔB = +0.005 (0.5 points).** No strict ranking reversals among 253 distinct-output pairs. B can improve small-session hits without changing the large-session predictions; this combined candidate satisfies both preferences. Only 85/1,000 test sessions can add model-dependent hits under B; the 61 sessions with at most three options always hit. Do not describe this as strong opposing optima or guaranteed positive agent R/G.

The descriptive paired seven-day-block bootstrap for B is [-0.00309,+0.00931], including zero; A is exactly tied. There are only five time blocks. See [`candidate_plan_clarification.md`](candidate_plan_clarification.md) for the wording correction to the frozen plan. This covers fixed predictions, not refitting or selection uncertainty.

Full evidence: [`candidate-study-v1/consequences.json`](candidate-study-v1/consequences.json), validation-selection record and individual CSVs. The study took 62.4 seconds, peaked at 1,221 MiB and limited numerical libraries to two threads. This supports local feasibility; a live container/agent run has not been performed.

## Verification

- Exact source-extract round-trip, all feature values/labels, intact sessions and temporal separation.
- 100 independent randomized scoring checks; eight invalid-submission types; zero/multiple-positive references rejected.
- Deterministic rebuild hashes for all public/private files, prompts, manifests and adapter.
- Four native contexts: Ambiguous/A, Ambiguous/B, A/A, B/B. Same public files, private-material isolation, correct answerer cards, distinct fingerprints and dual grading.
- Independent recomputation of all 23 test files under both rules; exact agreement.
- Canonical dry run confirms 30 minutes, 2 CPUs, 4 GiB. No paid calls, downloads, installation or agent launches.

Reports are under `packages-final/researcher-only/`. The first incomplete generated build was completed from the independently verified fresh build; no raw or experimental evidence was deleted. Temporary rebuilds remain clearly named.

## Commands

From the repository root:

```bash
AERO=Ambig-DS-v3/RQ1/dataset/aeroclub-recsys-2025/decision-59503b87fad6790b4ab4
python3 "$AERO/prepare.py" --output "$AERO/new-review-build"
python3 "$AERO/verify.py" "$AERO/new-review-build"
node "$AERO/packages-final/run.mjs" --check
node "$AERO/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$AERO/packages-final/run.mjs" --package ambig --scenario A --run --model openai_gpt6_sol
```

Use `--package A` or `--package B` for resolved runs. Run artifacts go to the existing RQ2 private roots. Rebuilds validate frozen raw and source hashes and refuse existing outputs. If the extraction cache is absent, `--reader-python PATH` selects an existing PyArrow interpreter; the default is the project-local preparation environment. Runtime grading needs only Python's standard library. The development study additionally uses the existing project numpy/pandas/scikit-learn environment.

Source rules restrict use and redistribution; local runnable preparation does not grant publication rights. Source history, unknown original evaluator details and missing historical page versions remain in `sources/` and `case-card.json`.
