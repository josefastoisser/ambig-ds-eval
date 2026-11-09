# Missing assets and unexecuted acquisition commands

**No advertised public file is missing.** The local CRC-verified ZIP contains `train.csv`, `dev.csv`, `wug_seeds.csv`, `test_features.csv` and `sample_submission.csv`. Downloading those files again would not establish an alternative weighting objective.

| Asset | Observed status | Effect |
| --- | --- | --- |
| Original test `form_vvz` answers and per-row stratum labels | Not in the ZIP; exact official filenames unknown | Needed for an original-test replay. Public labeled train/dev support a separately labeled local holdout. Do not infer hidden references from reported copied forms. |
| Authoritative evaluator defining weights, strata and CER conventions | Not recovered | A remains a proposed reconstruction. Current common metric choices are explicitly researcher-defined. Missing authority alone does not preclude a supported local case. |
| Dated pre-question Evaluation/data documentation | Not recovered | Historical membership of alternatives remains uncertain; not automatically a reconstruction blocker. |
| Alternative weighting objective and operational rule | Frozen for the proposed pilot in metric-protocol.json | B directly weights each evaluated row by its supplied positive lemma_frequency. This is the researcher-selected frequency-proxy objective requested on 2026-10-14; it is not an official rule or actual corpus-token probability. The earlier scientific blocker is superseded for this labeled pilot, and preserved in blocked-audit-2026-10-10/. |
| Original participant Final A `var_complete_poe` and Final B `sub_final_v4` prediction artifacts | Not locally available; exact filenames unknown | Optional for fixed-output consequences after both rules are frozen. Local modest baselines can instead be used. These pipeline names are unrelated to this case's rule A/B labels. |
| Linked participant solution repository | GitHub page and raw README checks failed | Code was not inspected; do not call it official or claim it supplies a frequency-weight rule. |

The following commands are **instructions only and were not executed**. Current positional syntax and file/path options were checked against the [official Kaggle CLI reference](https://github.com/Kaggle/kaggle-cli/blob/main/skills/references/competitions.md). A configured authenticated client and any required competition access are separate prerequisites.

Inspect available competition files:

```bash
kaggle competitions files cyrillic-morphological-induction-grand-challenge
```

If a public file is later missing or an updated public release must be inspected, download only into a **new** directory, preserving the current ZIP. Example for one file:

```bash
kaggle competitions download cyrillic-morphological-induction-grand-challenge \
  --file train.csv \
  --path /Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/downloads/cyrillic-morphological-induction-grand-challenge-retrieval-new
```

Repeat with the advertised filename only if needed. Do not use `--force` against the current folder, and do not use `--unzip`, which the current CLI documents as deleting the downloaded archive.

There is no verified public acquisition command for unreleased test answers, private evaluator source or historical snapshots. Obtain any such assets through an authorized source handoff and record their original filenames, dates, license and hashes. None was requested from another person or downloaded in this work.

The linked community repository is `https://github.com/hamidhosen42/Cyrillic-Morphological-Induction-Grand-Challenge-2026`. A future separately authorized inspection may try:

```bash
git clone --filter=blob:none --no-checkout \
  https://github.com/hamidhosen42/Cyrillic-Morphological-Induction-Grand-Challenge-2026.git \
  /Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/cyrillic-morphological-induction-grand-challenge/decision-a4b6b23c702351af4cb6/verification-temporary/community-source-new
```

Availability was not established; this may fail. A participant's metric implementation would provide reconstruction evidence, not automatically an official scoring rule or historical proof. The current pilot freezes the identity frequency function before measurement: strictly positive finite supplied values, per-row weighting, normalized by total row weight, with no transform, cap, inversion or within-lemma division. More evaluated forms give a lemma more total weight. All inspected values are positive and finite. Rows, annotations and shared component conventions are identical under both rules. Historical authority, the original evaluator and private test labels remain unavailable; human review and final inclusion are pending.
