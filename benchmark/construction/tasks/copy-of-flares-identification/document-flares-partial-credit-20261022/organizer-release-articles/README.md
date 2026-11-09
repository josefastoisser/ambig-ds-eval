# FLARES: source-article-grouped partial versus strict span scoring

**Prepared and offline runner-checked; not admitted to the main adaptation set.**
This is a document-grounded **researcher intervention**, not a recovered natural
historical ambiguity. Known partial credit is deliberately omitted from the
ambiguous prompt. A gives same-type partial matches weight0.5; B is our strict
weight0 alternative. All matching, inputs, references, validity rules, budgets
and tools are identical. The downloaded organizer evaluator establishes current
A semantics, not the historical leaderboard backend or identity to the saved
570-article competition copy.

`STATUS.json` records post-build readiness. `QUALITY_REPORT.json` contains the
criterion-by-criterion assessment, exact evidence paths and remaining limitations.
`packages-final/researcher-only/BUILD.json` is the immutable preparation snapshot;
its pre-verification flags are not rewritten after checks.

## Actual consequence result

The fixed15-candidate bank uses four genuine supervised per-type BILOU linear
extractors, three learned-inclusion decoding penalties per model, and a common
probability ensemble under the same three penalties. No gold-derived boundary
perturbations, broad-span witnesses or external model API calls were used.

| Validation-selected output | A: partial credit | B: strict credit |
| --- | ---: | ---: |
| A selection: `sgd_a0.0001_b1_p+1.0` | 0.458541006 | 0.353420933 |
| B selection: `sgd_a1e-05_b1_p+1.0` | 0.456018519 | 0.359259259 |
| Own-rule gain | **0.002522487** | **0.005838326** |

Both gains fall below the predeclared0.01 absolute-F1 diagnostic margin. The
protocol stopped **before predictive held-out scoring**. There is no held-out
crossover or confidence-interval claim, and no positive agent-R/G result.
Reference integrity/self-score tests are distinct from model-output held-out
evaluation. Keep this negative validation gate result.

This is a classical baseline bank, not a verified strong Spanish pretrained
bank. Nineteen of its24 heads reached the fixed40-iteration cap; convergence
warnings and per-head iterations are disclosed in `QUALITY_REPORT.json`.
Training and inference are genuine, but these results do not establish a model
ceiling. No BETO/MarIA checkpoint or PyTorch/Transformers installation was found
in the checked environments; the user confirmed no verified local checkpoint.
Do not change the frozen bank or choose a new split to obtain a crossover.

## Sources, coverage and article separation

* Organizer FLARES commit `06975548b24042e8a9b5b10a2a238ba3fc44a417`:
  `Ambig-DS-v3/downloads/flares-organizer-20261022T181124Z/`.
* RUN-AS original80-article release commit
  `4e7ac18dd64997096dadf2745860f8397e6227a0` and organizer170+20-article release
  commit `fc911318e282a957e6747a4464af76ca3b61db8a`:
  `Ambig-DS-v3/downloads/run-as-organizer-20261022T183224Z/`.
* Saved evidence: source ID `copy-of-flares-identification:page:2:Evaluation`,
  `RQ1/data/community-2024-corpus-20261020T075607Z/normalized/copy-of-flares-identification/task.json`.
  Saved family topic inventories contain no discussion threads; do not invent
  a human clarification event.

Both download receipts were independently hash/size-verified. Combined original
source payloads are7,949,809bytes, below10GB. All1,753 labeled FLARES fragments
and7,485 spans are accounted for and offset-verified. Training/trial IDs are
namespaced; original texts, boundaries, label values and annotation order are
preserved. Reliability attributes remain in raw sources, not extraction targets.

**1,630 fragments** have exact containment in real article TEXT or TITLE after
whitespace folding used only for matching. Every candidate parent and every
identical full-text alias is merged into conservative source-article components.
No fuzzy title matching or guessed parent IDs are used. The resulting101
observed components yield967train,312validation and351held-out fragments under
fixed seed2026 SHA256 buckets. All fragments sharing a parent or exact duplicate
stay together. This is article-disjoint within the source-covered cohort, not
an event-disjoint claim.

The remaining **123 fragments** have no verified parent. They are preserved
unaltered in `packages-final/researcher-only/quarantined-fragments.csv`, excluded
from ALL fitting/scoring partitions by a provenance-only rule. Membership,
source line IDs, original article record keys and multiple-parent matches remain
traceable in the private provenance files. They are not negative examples and
do not become independent articles merely because parent metadata is absent.

This release does not establish the inclusion relation between the saved
570-news/~19,322-annotation copy and the organizer190-news/~9,034-annotation
description. Actual labeled fragment counts are not article counts. Official
Subtask1 test rows are unlabeled; Subtask2 test texts do not match those rows and
were not repurposed as extraction references.

## Evaluation and independent checks

The safe port preserves stable(start,label) sorting, gold-first exact matching,
shortest same-type overlap matching, endpoint-contact acceptance and later
wrong-type matching. Both rules use `2*(exact + weight*partial)/(predicted+gold)`.
The original source can raise/divide by zero on empty/no-match cases. Both rules
explicitly extend these cases to finite zero. Strict JSON replaces executable
Python `eval`; complete IDs, valid offsets and duplicate typed-span rejection
are declared shared contract adaptations. No claim of historical byte-identical
backend behavior is made.

Completed checks:

* 1,503 matching cases against the actual downloaded organizer code;
* 3,006 independent Fraction-score checks and 38 invalid-format rejections;
* All 7,485 raw span/text offset bindings and every selected parent association;
* Native public staging, answerer allowlists, private-reference isolation,
  scenario fingerprints, artifact validation and both-score sidecars for
  ambig/A, ambig/B, fullA/A and fullB/B;
* All 29 package files reproduced byte-for-byte;
* 12 dry-run cells: Opus, DeepSeek Flash, Sol and Haiku × fullA/fullB/ambig.

The optional offline baseline fits and predicts validation inputs in about
10seconds on this host. All conditions have the same30-minute agent budget.
Host Python/package versions are recorded in `requirements-host.txt` and
`construction.lock.json`. The grader itself uses only Python stdlib.

## Commands from the repository root

```bash
FLARES_CASE='Ambig-DS-v3/RQ1/dataset/copy-of-flares-identification/document-flares-partial-credit-20261022/organizer-release-v3-articles'

# Check the existing canonical build; no Docker or model calls.
python3 -B "$FLARES_CASE/verify.py"
node "$FLARES_CASE/packages-final/run.mjs" --check

# Deterministically rebuild into a NEW path; never overwrite an existing build.
python3 -B "$FLARES_CASE/prepare.py" --output "$FLARES_CASE/packages-rebuild-review"

# Preview one native cell; all four models were already previewed offline.
node "$FLARES_CASE/packages-final/run.mjs" --package A --scenario A \
  --model openai_gpt6_sol --dry-run
```

Each grader accepts `--submission FILE --texts INPUTS_CSV --answer REFERENCE_CSV`
and optional `--validate-only`; it emits structured validity, score, metric,
direction, counts and errors. Use `packages-final/private/grade_A.py` or
`grade_B.py`. A valid artifact receives both scores in the private native
`evaluation-rules.json`. Invalid artifacts receive null scores, not numerical
penalties masquerading as performance.

The shared local RQ2 launchers accept the explicit nested task path
`copy-of-flares-identification/document-flares-partial-credit-20261022/organizer-release-v3-articles/packages-final`.
Do not use the old case-root adapter or assume it discovers this revision.
Live `--run` retains all native authentication/isolation/egress checks and needs
the existing pinned agent/proxy images. No paid run was launched here.

## Remaining limits and retained history

Docker Desktop's socket denied access. Automatic approval review also rejected
the narrowly scoped escalated image inspection because it cannot grant Docker
access. **Container isolation/dependency execution remains unverified**; offline
runner checks are not a completed live run. No security gate was disabled.

The repository licenses are recovered Apache-2.0 bytes; inherited newspaper-text
redistribution scope is not independently cleared. Keep this a local research
build and release code/rebuild instructions until that scope is reviewed.
Human review remains pending. Proposed inspection-versus-structured-record
priorities do not prove downstream utility, truthfulness or deployment gains.

The original blocked prototype and `organizer-release-v2` proxy study remain
intact. V2's own-rule validation gains0.007489669/0.001323298 also failed its gate.
V3 is justified by newly recovered article evidence, not a searched-for favorable
split. Some v3 held-out articles may contain fragments used in that earlier
validation study. This exposure is recorded before v3 fitting; do not describe
the result as pristine confirmatory evidence. Both studies preserve their
protocols, candidate outputs, models, checkpoints and null outcomes.
