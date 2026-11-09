# FLARES partial-credit versus strict-credit reconstruction

Construction `document-flares-partial-credit-20261022`, originating in document observation `flares-strict-versus-partial-spans`. **Blocked: authentic labeled news, the actual organizer scorer and release/grouping/text-use provenance are missing. `packages-final` is not created.** This directory contains independent source/asset audits, a deterministic gated builder, matched instruction/answerer drafts, provisional mathematical graders, a native RQ2 adapter scaffold and a consequence-study protocol. No extractor was trained and no scientific scorer-equivalence or crossover result is claimed.

A maximizes pooled typed-span micro-F1 `2*(C + 0.5*P)/(N_pred + N_gold)`. B uses the **identical assignment, spans, denominator, aggregation and validity**, changing only partial credit to zero: `2*C/(N_pred + N_gold)`. Exact credit is 1 in both. B is a researcher-designed strict-priority replacement. The saved official Evaluation explicitly accepts partial matches and describes one-to-one matching; half-credit/pooled micro are prescribed by the brief and reported in prior source inspection. The actual template bytes/commit and historical leaderboard backend are not verified here. Do not claim historical ambiguity, a human question, or that the formula-image omission made the original rule ambiguous.

Labels follow the skill's authority policy: the current brief/active card retain A=partial, B=strict. **Old rank-26 A=strict maps to new B; old B=partial maps to new A.** Old sources remain unchanged. Since the complete actual scorer is absent, `A_authority.established=false` distinguishes its documented partial-match category from verified implementation identity. Related FLARES copies are one source family, not independent ambiguity events.

The ambiguous draft deliberately omits the known partial-credit policy, formula and organizer-scoring sources. This researcher omission is recorded privately in `case-card.json`. Ordinary instructions do not announce ambiguity or suggest asking. A/B supply only their respective weight. Common conventions in these drafts are **provisional**, not verified organizer semantics, and cannot enable preparation.

## Independently inventoried assets and releases

`assets.lock.json` binds two files under the original `downloads/active-candidates-20261022/payloads/copy-of-flares-identification/kaggle/` locations:

| Receipt source name | Bytes | Actual rows | Content |
|---|---:|---:|---|
| `5w1h_subtask_1_train.csv` | 441 | 6 | English “Input text” illustrations; last text/tag example is repeated |
| `archive/5w1h_subtask_1_train.csv` | 382 | 5 | Same first five illustrative rows |

Both are comma-separated UTF-8 `ID,TEXT,TAGS` CSVs with CRLF, no final newline; `TAGS` uses Python-list syntax in the saved examples. Their bytes/SHA256 match the successful 16:33 receipt and the 17:09 reuse receipt. The earlier failed SSL inventory receipt remains preserved. The acquisition's `acquired_verified` status verifies **823 downloaded bytes**, not an authentic train corpus. No newly downloaded assets or accepted terms occurred here. These files are not Spanish news, are not merged, are not training labels, and do not support an article split. Their illustrative offsets also cannot establish actual corpus offset semantics: inclusive-end validation fails on the last example, while half-open range validation does not. No correction is applied.

The saved requested copy and `flares_identification` pages describe 570 articles, approximately 19,322 annotations, 70/10/20. The saved sibling `flares-subtask-1-5w1hs-identification` page describes 190 articles, approximately 9,034 annotations, 70/30, and a different submission schema. These are verified **document claims**, not observed dataset counts. Neither corpus is present. There is no article/annotation inclusion mapping, pinned release/commit or established change chronology. A 2026 retrieval date does not make a release historically 2024. The prior review's organizer-page observation is secondary saved evidence, not a newly checked web page. No 190-for-570 substitution or invented source history occurs.

Repository filename inventory and scoped payload/evidence checks found no labeled FLARES news JSON or organizer scorer. A broad report-content scan was stopped, so it is not claimed exhaustive. Automatic approval review rejected listing `/Users/ofsr/Downloads` as outside the selected workspace; that directory was not searched and the inventory remains repository-scoped. See `audit/data-and-release-audit.json` for exact inspected bytes, example duplication, source IDs/dates and limitations.

## Missing gates and scoring prototype

See `MISSING_ASSETS.md` for exact requirements. Essential missing inputs are one authentic labeled release, organizer-linked `evaluation_metric_template_kaggle_subtask_1.py` at a pinned commit, release/570-versus190 reconciliation, parent-article/fragment and duplicate identities, source label/offset bindings, permitted newspaper-text research/release scope and a complete required inventory **strictly below 10,000,000,000 bytes**. Only 823 illustrative bytes are verified below that limit; the complete required corpus acquisition is not size-verified. The reported repository Apache-2.0 license has not been recovered as bytes and does not independently establish newspaper-text rights. An unlabeled official test file is not a substitute for supervised references.

`scoring-profile.provisional.json` makes assumptions inspectable: strict JSON, title-case labels matching the downloaded illustrations, Unicode code-point offsets without normalization, half-open valid spans with positive intersection, deterministic start/end/label ordering, global typed-exact pass before greedy same-type partial assignment, wrong-type pairs consume neither side, identical typed duplicates rejected, empty article lists accepted and zero pooled denominator mapped to zero. All of these nuisance choices are shared across A/B. The saved scorer inspection instead reports inclusive endpoint tests, unsafe `eval()`, greedy removal and undefined-empty risks. Actual sort/tie order, wrong-type consumption, offsets, raw label/schema mapping and duplicate behavior remain unresolved. **The prototype is not called an equivalent safe port of a recovered scorer.** No maximum-matching replacement, offset normalization or reference repair is silently introduced.

`grader.py` returns structured status, validity, raw score, metric, maximize direction and diagnostics. Normal grading blocks without `scoring-profile.reviewed.json`; merely pointing it at the provisional profile also blocks. Only explicit `--provisional-check` permits mathematical fixture checks. Both A/B entry points share this implementation and assignment. Invalid outputs produce null scores; missing/invalid references block separately. Empty/no-match safeguards are researcher choices awaiting source reconciliation. The prototype's ordinary full-profile empty-pool score is 0, not an assumed universal perfect=1 convention.

Submission drafts use `ID,TEXT,TAGS`, with exact IDs/text, safe strict-JSON tags, case-sensitive labels, integer in-text offsets and no typed duplicates. UTF-8/BOM, CSV-quoted newlines and row reordering are accepted. Python expressions/literals are rejected for submissions; trusted 382/441-byte source illustrations are audited with `ast.literal_eval`, never `eval`. No original source span, text or parser output is repaired or promoted to authentic labels.

## Reproduction commands

From this case directory:

```sh
python3 -B prepare.py --output packages-final
python3 -B scaffold.py --output instruction-drafts-fresh
python3 -B verify.py
node adapter.mjs --package ambig --scenario A --check
node adapter.mjs --package ambig --scenario B --dry-run
python3 -B consequences.py select --output consequence-validation-fresh
python3 -B consequences.py evaluate --output consequence-heldout-fresh
```

`prepare.py`, native `--check`/`--dry-run` and both consequence phases currently exit **2**, truthfully report blockers, and create no package/model output. `scaffold.py` creates only instruction/card/provisional-grader drafts in a fresh case-local path; `STATUS.json` says not prepared. `verify.py` performs independent checks and retains fresh `verification/offline-*` reports/fixtures; success is exit 0. Mathematical fixture files are not corpus data, real extractor predictions or consequence witnesses. `audit.py` refuses an existing audit; `verify.py` recomputes that audit and checks equality without overwriting it.

The conditional positive builder requires an independently reviewed `reviewed-inputs.lock.json`, authentic evidence/bridge hashes and explicit construction refreeze. `reviewed-inputs.required.template.json` is unfilled requirements, not evidence. It preserves this blocked version and refuses unsupported source/profile semantics, invented article IDs, source-reference changes, examples-as-training and missing competent-runtime evidence. If a valid release bridge is later reviewed, its source records, parent articles and exact-text duplicate components are grouped before a fixed seed-2026 hash split. All rows remain in one split; no boundary-based cohort, seed search or gold edit is permitted. Real offsets/text/span identities must match the selected release. A positive-path bridge/scorer port may need a new implementation version; the current positive path has not been executed.

The future package has one immutable public tree, identical train/validation/heldout texts, private references/graders/answerers, host-only manifests, original annotation evidence and a generated `run.mjs`. Public documentation must be reviewed separately and must not stage raw provenance/scorer debate. A measured competent-baseline budget is mandatory rather than an invented timeout. No competent runtime has been measured while authentic data is missing.

`adapter.mjs` imports the local RQ2 runner core, staging, answerer builder and artifact discovery. It maps ambig→Ambiguous and A/B→Full, defaults ambig to A, enforces matching resolved scenarios and extends private cell metadata/fingerprints by package/scenario and private hashes. Its positive-path offline check is written to compare shared public hashes, exact workspace allowlists, selected-scenario cards, distinct fingerprints, native artifact validation and actual private dual-score sidecars. Those **real-package** checks are blocked now. Current checks establish only syntax, gate handling and invalid scenario rejection. Neither `--run` nor external model/Docker execution occurred.

## Genuine-extractor consequence protocol

`candidate-bank.json` predeclares genuine supervised structured extraction, strong verified offline Spanish encoder models, a strong common ensemble and same-model posterior/boundary decoders. Exact offline model/tokenizer snapshots, executable model implementations and measured competent budgets are not available/frozen; this is a study protocol, not a completed credible fitted bank. `consequences.py` refuses both phases before fitting and also refuses to fall back to trivial/broad spans if the scientific gate later clears without a reviewed strong bank. It is not presented as an executable completed extractor experiment.

Required future study: train on authentic training articles; tune legitimate inclusion/boundary/structured decisions on public article-disjoint validation; select separately by A/B with fixed tie handling; freeze every output and both choices before heldout scores. Retain a common winner or failed validation separation as a null. Heldout, if opened, is evaluated once under both rules for identical outputs. Meaningful own-rule gains must exceed 0.01 absolute pooled F1 in **both** directions, with paired parent-article bootstrap (10,000 draws, seed2026) recomputing pooled counts, and both lower 95% bounds above that predeclared researcher diagnostic margin. Exact model-bank freezing and independent review precede that study; no retrospective change is permitted.

No broad-span flooding, arbitrary expansion/truncation, copied/perturbed gold, boundary-only samples, weakened common models or post-heldout bank changes are acceptable witnesses. Better shared boundary calibration can win both. Proposed partial-information recovery for human inspection versus exact-span records are unmeasured consuming priorities; no factual truthfulness, newsroom utility or other user benefit is inferred from overlap.

## Readiness and dependencies

`PREPARATION_REPORT.json` separates **prepared=false; runner_checked=false; consequence_validated=false; human_reviewed=false** from completed source/inventory/draft/prototype checks. Quality criterion 1 is a disclosed researcher reconstruction, criterion 2 proposed downstream priorities, criterion 3 unmeasured, criterion 4 real article matching/privacy blocked, criterion 5 organizer equivalence unresolved despite independent prototype arithmetic, and criterion 6 missing authentic access/rights/size/runtime/review. No dataset acceptance is claimed.

Python stdlib suffices for source auditing, preparation gates and prototype grading. Node uses built-ins and this V3 checkout's existing RQ2 modules, with evaluator selection through `RQ2/config.mjs`. No sibling task build or external checkout is a runtime dependency. Local versions/shared module hashes are in `dependencies.lock.json`; `construction.lock.json`, source locks, raw-asset lock and artifact inventory bind the retained work. Original sources/assets and previous task builds are preserved. No downloads, registration, terms acceptance, screening, external model APIs, fabricated experimental labels or live RQ2 occurred.
