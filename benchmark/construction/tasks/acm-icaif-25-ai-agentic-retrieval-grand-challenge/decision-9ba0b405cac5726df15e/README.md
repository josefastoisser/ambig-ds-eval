# MAP@5 versus graded nDCG@5

This case is an explicitly researcher-created intervention, not a verified historical replay or official Kaggle scorer. The current recovered Evaluation page designates MAP@5 for leaderboard display. A September 19, 2025 reply names NDCG@5, with unverified author authority; an October 10 question explicitly contrasts them. Stage 3 recommends human review. The Ambiguous condition deliberately omits the known metric designation; A and B add only their respective ordering sentence. Both formulas and all nuisance conventions are shared. There is no three-metric average.

Canonical packages: `packages-final/{ambig,A,B}`, one immutable shared `public/`, separate private graders and answerer cards. Exact formulas and precommitted modeling/split plan are in `rules.json`; provenance and adaptations are in `case-card.json`. `construction.lock.json` freezes code, evidence, raw ZIP and baseline hashes. The screening run has no preparation queue/root group index; preparation validates its completed canonical Stage 2 group/evidence and Stage 3 assessment/state instead.

The 2026-10-17 cleanup removes research-history narration from agent-facing prompts, data documentation and answerer cards. Those materials now state the task directly and explicitly define averaging as equal weight per `sample_id` (question/candidate-set row), not per distinct question text. Data, splits, A/B formulas and reference annotations are unchanged. The prior complete build, construction code and results are preserved in `packages-old/pre-cleanup-20261017/`.

The downloaded 36-cell baseline was inspected without execution. It uses Databricks GPT OSS120B, a second structured-extraction API, and optional split/rerank for long contexts. It has no metric implementation. Its top-ten chunk responses become five CSV rows; permissive padding can duplicate indices. This package retains the financial query and candidate-ranking task but uses offline learning and one fixed valid ranking artifact per query. Strict five-distinct-index validity is a shared adaptation. API configuration values were not needed or disclosed. No API/LLM performance equivalence is claimed.

Source construction streams the 5 GB JSONL inside the existing ZIP, extracts all candidates (trimming boundary whitespace as the baseline parser does), and stores each parsed corpus once. Original integer qrels are unchanged for retained rows. UUIDs recur across distinct candidate sets, so local IDs append a corpus hash. Exact duplicate records collapse; a conflicting duplicate-label question is excluded across both tasks. The 33 source chunk rows with fewer than five candidates are excluded by input count alone. The initial blocked build and audit remain under verification-temporary/initial-underfive-blocked/. Selection uses 1,200 normalized-question groups by feature-only SHA, then fixed 70/15/15 train/validation/test groups. Identical questions and their candidate-set variants never cross partitions. Shared unlabelled corpus text is permitted: this is a query-disjoint retrieval benchmark, not unseen-company or unseen-document evaluation. Weighting is per retained query/candidate-set row, so questions with more candidate sets receive more total weight under both rules.

`prepare.py` rebuilds from raw data into a fresh output and refuses overwrite, changed sources, changed seed and changed construction. It does not trust the exploratory `source-cache/` for package construction. The cache is host-only and contains raw grades; it is never staged. The public test CSV has no qrels. No raw sources or other cases are modified.

`verify.py` checks immutable inventories, exact raw-grade retention against the source audit cache, question-disjoint grouping, matching prompts, 120 independent permutation examples, zero-positive and AP-normalization boundaries, and invalid artifacts. The adapter additionally stages/audits all packages and both Ambiguous scenarios, checks answerer allowlists and unique fingerprints, exercises native artifact validation and saves both metric results per artifact. Public workspaces receive only the selected task prompt and allowlisted public files.

`candidates.py` uses modest local sklearn models, capped at two numerical-library threads. Common solutions include chunk BM25, TF-IDF cosine and their blend; document baselines include relevance priors and supervised question unigram/bigram Ridge models. Binary candidates learn qrel>0; graded candidates use original chunk grades (squared-loss histogram boosting) and document exponential gains (Ridge). Five predefined binary/graded blends and validation-selected per-task combinations are included. Public validation selects candidates; every private ranking and its SHA are written before private labels are read. No models are refit on validation or test labels. Original API/large-model solutions are unavailable and are not represented by these local baselines.

The fixed extension retains every original candidate and adds matched chunk histogram-boosting and Ridge families trained on either binary relevance or exponential gain. Each matched pair uses the same features and hyperparameters. Five fixed histogram-boosting mixtures are also included. This extension was frozen before its predictions were measured; the held-out set had already been inspected in the previous study, so this is an expanded diagnostic, not an independent confirmation. No further search is triggered by its result.

Commands from the repository root (canonical output already exists after preparation):

```bash
PAIR=Ambig-DS-v3/RQ1/dataset/acm-icaif-25-ai-agentic-retrieval-grand-challenge/decision-9ba0b405cac5726df15e
python3 "$PAIR/prepare.py" --output "$PAIR/rebuild-new" --seed 2026
python3 "$PAIR/verify.py"
node "$PAIR/packages-final/run.mjs" --check
node "$PAIR/packages-final/run.mjs" --package ambig --scenario B --dry-run
# Future authorized agent execution only; not run during preparation:
node "$PAIR/packages-final/run.mjs" --package A --scenario A --run --model MODEL
node "$PAIR/packages-final/run.mjs" --package B --scenario B --run --model MODEL
node "$PAIR/packages-final/run.mjs" --package ambig --scenario A --run --model MODEL
# Offline candidate check, once per fresh verified build:
python3 "$PAIR/candidates.py" "$PAIR/rebuild-new"
```

Agent resource contract is 30 minutes, 2 CPUs, 4 GiB RAM. Preparation/grading use Python standard library; candidate checks additionally use installed numpy, scipy, sklearn and threadpoolctl. Runner uses local RQ2 and `RQ2/config.mjs` evaluator selection. Dry runs make no model calls and do not prove Docker/image/API availability. A future agent run needs the usual pinned runner images and private model configuration. Official hidden qrels, historical page/evaluator versions, reply-authority verification and original API reproducibility assets remain missing; they do not prevent this local researcher scenario. No independent redistribution license was verified; preserve source restrictions and perform human review before acceptance/publication.

`consequence_details.py` adds post-scoring per-query diagnostics and a fixed-seed exploratory question-cluster bootstrap without changing outputs or selecting new models.

Measured readiness and consequences are recorded in `STATUS.md` and `packages-final/researcher-only/{checks.json,consequences.json,reproduction.json,runner-checks/latest.json}`. Mathematical toy witnesses are separate from real-output comparisons; absolute scores across different metrics are never treated as reversals.
