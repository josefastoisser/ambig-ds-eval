ICDAR redesign: timeline versus component dating
=================================================

The new identity is construction-timeline-components-20261022-564104. This is
ONE redesigned ICDAR task/family linked to thread 564104, not another independent
competition or clarification event. The entire original harmonic/arithmetic
folder decision-b18f6528b32217acd6aa and all previous results are preserved.

A = -mean(abs((10*C_true+D_true)-(10*C_pred+D_pred))).
B = -mean((abs(C_true-C_pred)/4 + abs(D_true-D_pred)/9)/2).
Both maximize, using exactly the same original integer outputs C=1..5, D=1..10.
A measures decade-bin distance, NOT exact-year error. B is researcher-designed.

The saved Data page specifies timeline MAE; Evaluation Metrics retains harmonic
MAE. The 28 February 2025 reply reports an update without establishing exact
historical version chronology or backend implementation. Its saved role remains
unknown. The 1998->1983/2003 example T=50->49/51 TIES under A at distance1; it is
not a reversal witness. Complete source versions, IDs, dates, quotes and hashes
are preserved. No natural-ambiguity or verified historical replay is claimed.

The ordinary ambiguous task deliberately omits source scoring pages/formulas,
discussion and links. Resolved A/B add only their rule to common instructions.
No prompt announces ambiguity or encourages questions. Cards contain approved
specifications/public facts only. References, manifests, alternate cards/prompts,
source debate, split membership and results never enter agent workspaces.

Assets, grouping and exposure
----------------------------

The existing archive has 731,117,011 bytes and SHA-256
3800c99a16308411ee1d93208134a80defdf174aa7bfeaced8af8077b116587f.
No new download was needed. The referenced downloads/active-candidates-20261022
receipt directory was absent and no receipt.json was recovered under downloads.
Archive size/hash, members, authentic joined labels and texts were independently
verified instead. No missing receipt or acquisition provenance is fabricated.

Evaluation is the complete 43,163-row released valid cohort. Its ID table and
original tuple references are byte-identical to the prior package. All 16 prior
training exclusions for byte-identical evaluation content remain excluded.
No boundary-only selection, resampling, invented years or reference repair occurs.
The remaining 180,145 source-training texts yield 143,901 train and 36,244 public
validation examples. Training-only normalized-content hashes determine splitting:
casefold/whitespace SHA256 groups, seed 2026, modulo 5 bucket 0 validation. Labels,
ordering, boundary location and presumed book IDs do not determine membership.

All 223,308 retained texts matched earlier byte hashes. The content audit found 57
normalized duplicate groups and no retained normalized train/evaluation overlap.
The archive has numeric-ID texts, four label CSVs and a sample CSV, with no
book/author mapping. A bounded training-only structured-header scan found no
candidate mapping. Numeric IDs and repeated-label runs are NOT treated as books.
Content groups do not establish book/author independence. Related-work, author,
edition and near-duplicate dependence has not been exhaustively excluded.

Released evaluation labels were public and used by prior construction, audits
and scoring fixtures. They are NOT a freshly untouched holdout. New selection
uses only internal public validation and freezes before new evaluation scores;
this cannot erase prior exposure. See EXPOSURE_AND_GROUPING.md. Missing book/
author groups and prior exposure block confirmatory criterion 3 claims even if
numerical gains pass. Paired content-group/chunk intervals and dependence
inflation sensitivities are exploratory, not book-level confidence intervals.

Public texts retain original bytes, IDs and separate ZIP members. No text
preprocessing or concatenation is performed in preparation. The local models
independently use the first 600 tokens per chunk as declared model preprocessing.
No external model, downloaded weights, API, screening or live agent was used.

Commands
--------

From the repository root:

```bash
CASE=Ambig-DS-v3/RQ1/dataset/icdar-2025-ColiE_Task2/construction-timeline-components-20261022-564104
python3 -B "$CASE/prepare.py" --output "$CASE/reproduction-new"
python3 -B "$CASE/verify.py" --output "$CASE/verification-new" --reproduce
node "$CASE/packages-final/run.mjs" --check
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run
python3 -B "$CASE/preserve.py" --output "$CASE/preservation-new.json"
python3 -B "$CASE/consequences.py" --select --output "$CASE/study-new"
python3 -B "$CASE/consequences.py" --evaluate --output "$CASE/study-new"
```

Use fresh case-local output paths. Default preparation refuses an existing
packages-final, changed sources/code, changed construction ID or seed. Scripts
resolve paths from their own location and have no sibling-case runtime imports.
The construction lock freezes sources, scientific choices, code, bank and audit.

The canonical package contains shared public data, ambig/A/B prompts and private
manifests, original references, dual graders, approved cards, provenance, BUILD
and the generated native run.mjs. Initial new-build bytes were archived under
history/initial-card-check before correcting only a B-card-check literal. A fresh
packages-native-card-v2 build was then copied to the new canonical path after
archive verification; PROMOTION.json records this. The old harmonic folder was
never written. Formulas, data and bank were unchanged by that check correction.

Preparation/graders use Python standard library and zlib; the adapter uses Node
24.14+ and local RQ2 modules/config. Verification and local classifiers use the
already installed numpy/scipy/sklearn. No dependency installation occurred.
The 1,800-second shared runtime budget is identical across conditions; actual
feature/model timings are recorded in study selection.json.

The adapter reuses native isolation, questions, recording, staging, fingerprints,
validation and artifact exports. Ambiguous defaults to A; resolved packages need
matching scenarios. It exposes condition/model/root options and defaults future
live attempts to RQ2/.private. No --run was executed. A separately authorized
future live command would be:

```bash
node "$CASE/packages-final/run.mjs" --package A --scenario A --run --model MODEL
```

Actual verification and study
-----------------------------

Independent Fraction checks cover all 2,500 pairs of valid tuples for both rules;
Bayes decoders are checked against exhaustive expected losses on 100 posteriors.
Invalid cases, complete cohort/tuple identity, every text hash, grouped splitting,
source-example tie and complete byte reproduction are tested. Artificial fixtures
are explicitly mathematical checks, never model results or consequence witnesses.
Reports are verification-metrics-20261022/checks.json and
verification/adapter-check.json. Native checks exercise ambig/A, ambig/B, A/A,
B/B, exact public allowlists/hashes, cards, distinct fingerprints, year-schema
rejection and artifact-hashed private dual scores. Invalid artifacts score null.
The preservation reports cover every file/result in the old decision folder.

The frozen bank contains genuine joint NB and log-loss SGD tuple classifiers,
joint/common ensembles, separate-century/decade specialists and both cross-model
hybrids. Ten saved posteriors each receive timeline lower-median, component
lower-median and joint-mode decoding: 30 candidates. The rule-specific medians
use the SAME posterior per model. Strong shared winners/hybrids are permitted;
no joint-model restriction is imposed to force reversals.

Select A and B separately on all internal validation examples. Save selections,
all candidate outputs and posterior hashes before scoring the complete exposed
evaluation cohort. Fit preprocessing on training only. Do not expand the bank,
change splits, search seeds or select boundary examples after results. Practical
margins were fixed at 0.1 decade bins and 0.005 normalized component units. Report
both gains with paired uncertainty; preserve null/common-winner/one-way results.
The study also reports assumed dependence inflations 10/100/1000, clearly not
recovered book clusters. Opposing gains are a hypothesis, not an admission rule
satisfied by different metric scales or a positive average R.

Chronological-nearness dating versus separate coarse/fine dating is the proposed
downstream contrast. No exact-year accuracy or measured retrieval-user benefit is
claimed. The original rules permit noncommercial research with competition
citation and forbid commercial use; additional redistribution permission was
not obtained. Human and release review remain separate gates.

PREPARATION_REPORT.json records final separate readiness statuses and actual
results. Complete selection/evaluation artifacts are in consequence-study-20261022.
The generated build consequences.json remains its immutable construction-time
pending snapshot; completed study results remain separate for rebuild fidelity.

Actual outcome (22 October 2026)
--------------------------------

Prepared: yes. Offline runner-checked: yes. Independent checks and byte rebuild:
passed. Exploratory consequence study completed: yes. Criterion 3/consequence
validation: no. Human-reviewed: no.

Both validation objectives selected common_ensemble__joint_mode from the frozen
30-candidate bank. On all 43,163 previously exposed evaluation tuples, it scored
A=-1.8565669671 decade-bin error score and B=-0.1366869644 component error score.
Both selection gains and paired intervals are exactly zero because the compared
predictions are identical. The common-winner/null outcome is retained; the bank
was not changed. This does not imply mathematical order equivalence of A and B.

Feature preparation took 136.17 seconds; joint NB fit/prediction took 2.28 seconds,
so that competent baseline used about 138.45 seconds on this host, within the
1,800-second budget. All model fits together took 121.43 seconds after shared
features. Host timing is not a Docker-memory benchmark.

The preservation check verified all 164 original files (4,613,497,456 bytes)
unchanged. The missing receipt, unknown source chronology, prior label exposure,
missing book/author grouping and research/release limits are recorded explicitly.
See PREPARATION_REPORT.json and the linked complete study artifacts.
