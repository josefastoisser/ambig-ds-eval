# Education Leaving — blocked at use and grouping preflight

**No matched packages are ready.** Authentic local CSVs and the requested metric
definitions are verified, but applicable research/staging/rebuild rights and
person/school/cohort provenance remain unresolved. The supplied brief explicitly
requires an honest blocked report when these gates remain open. No raw CSV has
been copied into a package, and no model has been fitted.

The source defines `leaving=1` as **already dropped out**. This construction is
observed leaving-status classification. Feature timestamps are absent; it does
not establish prospective dropout prediction, an intervention benefit, a causal
counseling effect, or a delinquency outcome.

The source-grounded stable construction ID hashes the competition, decision,
source IDs, and requested rules. This is a **researcher-designed document-conflict
reconstruction with a known-rule omission**, not an authenticated historical
Kaggle backend or observed human clarification. Accuracy has repeated source
support. Positive-class F1 and its zero-denominator behavior are declared
researcher specifications.

## Completed preflight

- Both CSV hashes match the original Kaggle acquisition receipt and subsequent
  verified reuse receipt. Required inventory is exactly `train.csv` and
  `test.csv`: **15,090 bytes**, below 10 GB. A sample submission is mentioned in
  prose but absent from the authenticated inventory; it is not a missing data
  prerequisite for a researcher-defined local format.
- Semicolon-delimited training data has **441 rows: 409 zeros and 32 ones**
  (7.26% leaving prevalence). The official test has **48 unlabeled rows**.
  No labels, rows, class proportions, or demographic categories were changed.
- There are **72 repeated feature-profile groups**, containing 193 training
  rows; nine groups contain conflicting labels. Profile equality does not prove
  repeated-person identity. No person linkage, school/cohort fields, or dated
  observations establish a grouping-safe holdout.
- Independent accuracy and F1 components pass **256 exhaustive four-record
  binary truth/prediction cases**, explicit edge cases, reordered IDs, valid CLI
  checks, and **16 invalid-format/cohort cases**. Invalid outputs have null
  scores under both rules. These tests use synthetic fixtures only.
- The aggregate audit reproduces byte-for-byte from another working directory.
  Existing-output, changed-source, and blocked-preparation guards pass.

See [EVIDENCE_REVIEW.md](EVIDENCE_REVIEW.md) for the exact terms, source dates,
timing and duplication findings, and actionable missing evidence.

## Frozen grading components

Both components accept the same comma-delimited `predictions.csv`, with exact
header `id,leaving`, the same reference IDs and binary labels, and arbitrary row
order. `leaving` must be literal `0` or `1`; probabilities and float spellings
are invalid. UTF-8 with an optional BOM is accepted. Missing/extra/duplicate IDs,
extra columns, blank/ragged rows, and noncanonical numeric IDs are rejected.

- **A:** `correct/n`, maximize.
- **B:** `2TP/(2TP+FP+FN)`, maximize, positive `leaving=1`; zero denominator gives
  zero by researcher convention. A perfect all-negative prediction consequently
  has A=1 and B=0.

`grading/grade_A.py` and `grading/grade_B.py` compute their metrics independently;
they share only strict parsing and cohort validation. They are unstaged
components, not private entry points in an operational package.

## Reproduce safely

From the repository root, Python 3.10+ standard library only:

```bash
python3 Ambig-DS-v3/RQ1/dataset/education-leaving-uncertain-future/construction-8738e2a3f411345f318e/prepare.py \
  --audit-only \
  --output Ambig-DS-v3/RQ1/dataset/education-leaving-uncertain-future/construction-8738e2a3f411345f318e/verification-temporary/fresh-audit

python3 Ambig-DS-v3/RQ1/dataset/education-leaving-uncertain-future/construction-8738e2a3f411345f318e/verify.py \
  --output Ambig-DS-v3/RQ1/dataset/education-leaving-uncertain-future/construction-8738e2a3f411345f318e/verification-temporary/fresh-check
```

Outputs must be fresh. Scripts also work from another directory when invoked
with absolute paths. `prepare.py` without `--audit-only` validates inputs and
exits **2**, reports the blockers, and creates no package output. A successful
audit exits 0 while recording `status=blocked`. It does not fit models, accept
terms, access the network, run screening, or call models/APIs.

Original CSVs remain referenced in place by `sources/lock.json`. Small source
documents/receipts are frozen in `sources/`; no original CSV is copied there.
`investigation/preflight.json`, `case-card.json`, `READINESS.json`, and
`verification.json` record actual results. `verification-temporary/checked/`
retains reproduction reports, deliberately changed snapshot fixtures, and
synthetic grading fixtures, clearly separate from authentic data.

## Next gated work

The unexecuted [consequence plan](consequence-plan.json) predeclares regularized
logistic, boosted-tree, extra-tree and SVM models; fit-only sigmoid calibration;
shared probability ensembles and cross-fitted stacking; and validation-selected
threshold policies for both rules. All model/policy choices and predictions must
be frozen before held-out scoring. Practical margins are predeclared as at least
2 percentage points in accuracy and 5 points in F1, with paired, appropriately
grouped simultaneous uncertainty supporting both. Common winners and null or
negative results must remain in the record. A group-design addendum is necessary
before fitting; independent rows or feature profiles cannot be silently called
independent people/cohorts.

After the use and grouping gates pass, implement the actual matched builder,
private answerer cards, and native RQ2 adapter. Verify all four package/scenario
combinations, fingerprints, staging isolation, answerer context and genuine
private dual grades. The proposed baseline budget is 30 minutes, two CPU cores,
and 4 GiB; **no baseline runtime has been measured**. Audit runtime is not a
baseline benchmark.

The four readiness statuses are all false: **prepared**, **runner-checked**,
**consequence-validated**, and **human-reviewed**. Consequences are unassessed,
not an empirical null. No `packages-final/`, native adapter or answerers are
presented as ready. No downloads, terms acceptance, screening or paid/live agent
experiments were performed.
