# Cyrillic morphology: proposed row-weight pilot

Matched Ambiguous, Resolved A and Resolved B packages use identical public inputs, original annotations, submission contract and seed-2026 holdout. A is a proposed discussion-grounded reconstruction: transfer/completion/wug/unseen weights 1/2/3/4. The September 25 reply asserts stratum weighting; the September 27 participant probes supply the approximate mapping. Reply authority and a complete official evaluator remain unverified. A_authority.established is false.

B is an explicitly researcher-selected frequency-proxy objective: each evaluated row receives its supplied positive lemma_frequency directly. It is not an official Kaggle frequency rule or actual corpus-token probability. The opening question suggests frequency as a possible basis; it does not specify this objective. The later reply rejects direct frequency as the asserted competition rule. No transform, cap, inversion or within-lemma normalization is used.

Both rules use the same weights for normalized EM and the weighted mean of per-row code-point CER, with score 0.9*EM+0.1*(1-CER), maximizing. Weighting is per row: lemmas with more evaluated forms receive more total weight. Unicode, stress, original noisy references, empty-prediction deletion scoring and unclipped CER are held fixed. Empty references are rejected. All 33,773 rows are scored; no separate random scoring mask is introduced.

The existing verified classifier and prepared seed-2026 holdout are reused exactly: 13,111 transfer, 5,975 completion, 6,954 wug, 7,733 unseen. Dev is withheld; 500 selected N/V paradigms have one deliberate public SEV seed each, and 250 adjective paradigms are fully withheld. Namespaced IDs prevent train/dev collisions. Exact reference keys are absent from public observations. The raw ZIP is preserved and no downloads or models are launched.

blocked-audit-2026-10-10/ preserves every earlier case file and report, including the blocked construction lock. preservation-before.json freezes that snapshot and the sibling case. Screening and sources are unchanged. metric-protocol.json freezes formulas and six existing baseline CSV hashes before consequence measurement. prepare.py validates screening, construction, ZIP and exact holdout reproduction, then refuses existing outputs. adapter.mjs supplies RQ2 integration; grader.py uses unchanged verified metric_core.py; verify.py checks metrics, row weights and strict artifact validity. Python standard library and Node built-ins suffice.

Commands from the repository workspace:

```bash
case_dir=Ambig-DS-v3/RQ1/dataset/cyrillic-morphological-induction-grand-challenge/decision-a4b6b23c702351af4cb6
python3 "$case_dir/prepare.py" --output "$case_dir/packages-final" --seed 2026
node "$case_dir/packages-final/run.mjs" --check
python3 "$case_dir/consequences.py" "$case_dir/packages-final"
node "$case_dir/packages-final/run.mjs" --package ambig --scenario A --dry-run --model MODEL
node "$case_dir/packages-final/run.mjs" --package A --scenario A --run --condition Ordinary --model MODEL
node "$case_dir/packages-final/run.mjs" --package B --scenario B --run --condition Ordinary --model MODEL
node "$case_dir/packages-final/run.mjs" --package ambig --scenario B --run --condition Explicit-clarification --model MODEL
```

Preparation and consequence commands require fresh outputs; the canonical build already exists after preparation. For reproduction use a fresh output under verification-pilot/. Runner checks exercise all three packages and both ambiguous scenarios without Docker or model calls. Live commands require local RQ2 Docker/image/provider configuration; they have not been executed. Default run/workspace roots are RQ2/.private with explicit overrides supported. Each submitted artifact receives both private scores in evaluation-rules.json; the intended scenario determines the native score.

Read READINESS.json and verification-pilot/final-status.json for readiness, and packages-final/researcher-only/consequences.json for fixed-output scores, signed margins and ties. Prepared, runner-checked and consequence-validated do not imply human review, final scientific acceptance or historical fidelity.
