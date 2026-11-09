# Legal retrieval: unmatched-citation penalties

This is a discussion-grounded scoring reconstruction with declared researcher
interventions, using 1,064 complete-reference queries from the public training
population. It is not a historical replay or the original English test benchmark.
A is documented per-query citation-set F1, including false-positive penalties.
B is a proposed incomplete-judgment rule, `2TP/(2TP+FN)`, ignoring unmatched
predictions; it is neither plain recall nor a claim of legal relevance.

The host's reply of 2026-01-26 confirms the penalty and reports a description
update. The earlier page wording is unavailable. All source discussions and the
later evaluator remain host-only. The ambiguous public instructions omit the
known scoring decision; this omission is an explicit researcher intervention.

The frozen split has 648 train / 185 validation / 231 test queries in 615 groups.
Every retained query keeps its entire original gold set. The 75 incomplete queries
and their exact missing citations are recorded in `researcher-only/data-audit.json`.
Original train languages are retained. The ten English source validation queries
are excluded from the main reconstruction.

The shared read-only SQLite FTS5 index contains all 175,933 law and 2,476,315
court source rows, with exact raw IDs, source row ordinals, complete texts and
explicit source-derived article/case links. Identical texts are stored once and
assembled in stable source order. Statute suffixes, including multiword book names,
are preserved without inventing numeric-ID translations. Bundles are retrieval
IDs, never fuzzy matching equivalences. No query/gold associations enter the DB.

The original caps remain 10,000 Unicode characters and 200 raw semicolon parts,
checked before normalization/deduplication in that order. Strict ID coverage and
shared validation apply under both scoring rules. Gold and predicted sets use
case-sensitive whitespace-only normalization.

## Readiness

Prepared, full-index byte reproduction, offline runner checks, four dry runs,
rule-distinguishing native grading, corpus/linkage audit and all 18 guard checks
passed. The exploratory two-way consequence gate passed, including broad-output
and common-solution controls. Independent human review and release/access review
remain pending; main-set acceptance has not been granted. Historical pre-question
wording remains unverified. No live agent/container run was performed.

## Commands

From any working directory, use this case's absolute path:

```sh
CASE=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/llm-agentic-legal-information-retrieval/decision-8625f7f5837fb93c1dad
python3 "$CASE/prepare.py" --output "$CASE/verification-temporary/new-build"
python3 "$CASE/verify.py"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run
python3 "$CASE/verify_guards.py"
python3 "$CASE/verify_reproduction.py"
python3 "$CASE/audit_corpus.py"
python3 "$CASE/consequences.py" --output "$CASE/verification-temporary/new-consequence-study"
node "$CASE/verify_real_outputs.mjs"
```

Preparation requires a fresh output and refuses changed source hashes, construction
materials, seed or group. Defaults locate the local frozen raw-data directory and
screening run within V3. It builds the full disk-backed index without downloads;
`--index-cache /path/to/corpus.sqlite` optionally reuses a source/hash-verified
build with an adjacent `index-build.json`. Reproduction deliberately uses no cache.
Only Python standard-library SQLite FTS5 is needed for construction/search/grading;
independent evaluator checks use locally installed pandas. Byte reproducibility
is verified with the recorded SQLite 3.49.1 runtime.

`adapter.mjs` generates `run.mjs`, importing the self-contained V3 RQ2 harness.
Ambiguous maps to native Ambiguous, A/B to Full. Ambiguous defaults to scenario A;
explicit B is separately fingerprinted. Resolved packages require matching scenarios.
All four cells stage identical public files, including an independent read-only
index clone. Native isolation, questions, recording and budgets remain with RQ2.
Every attempt stores both complete grader results privately in
evaluation-rules.json with artifact SHA, package and intended scenario. Invalid
artifacts have null scores, not numerical zeros. Answerer context contains the
selected approved rule and public facts only.

The same adapter exposes `--run`, condition/model and run/workspace-root options
for a separately authorized live experiment. No live agent run is part of this
preparation. Default run roots are under RQ2/.private/.

## Consequence analysis and status

The frozen bank is `candidate_bank.json`; `consequences.py` produces deterministic
citation extraction, text/title/focused FTS, train-only TF-IDF neighbor retrieval,
reciprocal-rank hybrids with generic source-bundle expansion, top-k
1/3/5/10/25/50/100/200, ratio stopping, popularity/random and maximal legal-output
controls. Public validation independently selects A and B and a strong common
hybrid. All test outputs and selections are hashed before test labels are opened.
Paired uncertainty resamples complete test-query groups. No caps are reduced and
null or negative findings are retained. These are exploratory results from
previously public and inspected labels, not untouched confirmatory evidence.

Final readiness and measured results are recorded in `readiness.json` and
`packages-final/researcher-only/`. Preparation, runner checks, consequences,
resource feasibility and independent human review are separate gates.

The initial development index omitted multiword statute suffixes and recovered
only 1,062 queries; its audit and hashes are retained under `index-build-temporary` as superseded
construction evidence and contribute no readiness result. Its unused development
database was removed after verification to free disk space. The corrected index
build and its audit are retained under `index-build-verified-temporary`.
Verification copies are explicitly temporary. After successful byte comparisons,
redundant large index copies from staging/reproduction were removed; their reports,
inventories and hashes remain. The canonical index, verified reuse cache, original
sources, all candidate predictions and all evaluation sidecars are preserved.
The cleanup record identifies exactly which identical copies were removed.

## Measured consequence results

The frozen 86-candidate study selected extraction under A and the largest legal
200-citation output under B using public validation only. The test matrix is:

| Frozen output | A score | B score |
| --- | ---: | ---: |
| A selection: extraction | 0.116712 | 0.116712 |
| B selection: largest legal output | 0.011120 | 0.389847 |
| Validation-selected common hybrid | 0.053731 | 0.274550 |

Paired gains across 231 queries / 128 groups: A +0.105591 (95% group bootstrap
CI 0.045998–0.170911); B +0.273135 (0.217318–0.331396). Both exceed the frozen
0.01 meaningful-gain threshold with positive lower bounds. Both selections also
beat the selected common hybrid under their own rule. A post-scoring diagnostic
found no frozen-bank candidate within 0.01 of both selections' respective test
scores; this diagnostic did not select models. All maximal outputs contain 200
citations, within the unchanged original character/part caps. Random and
popularity controls and every candidate's scores are retained.

The consequence gate passes for this exploratory reconstruction; it does not
establish historical ambiguity, legal correctness, or independent acceptance.
Index construction took 347.9 seconds (372.5 MiB peak RSS); the entire local
candidate study took 454.5 seconds (256.3 MiB peak RSS). Their sum is 13.4 minutes.
The study limited numerical threads to two; the live adapter enforces 2 CPUs /
4 GiB / 30 minutes. No live Docker resource test or paid agent run occurred.

## Access and review

### Researcher quality review, 18 October 2026

The [four-case audit](../../../review_ledger/quality_control_four_20261018/README.md)
independently recalculated all 86 saved candidates' validation/test set scores
and confirmed both selected gains. Repeat verification now accepts its existing
fixture directory. Full B and its answerer state only the approved scoring rule;
the researcher-proposed provenance remains here and in the case card. Data,
references, scoring formulas and candidate outputs are unchanged. The previous
build is preserved in `packages-old/pre-quality-review-20261018/`; the reviewed
revision was rebuilt from the hash-verified corpus cache. This supports an
exploratory agent pilot, not a claim of independent human acceptance.

LEXam attribution and CC BY 4.0 source details are in public DATA.md. The source
repository's Apache 2.0 license and full supplied rules are retained host-side.
The supplied competition terms describe noncommercial/academic use. Preparation
confers no broader redistribution rights; release/access review and independent
human review remain pending. This is retrieval evaluation, not legal advice or
independent human assessment of citation relevance. No downloads or paid calls.
