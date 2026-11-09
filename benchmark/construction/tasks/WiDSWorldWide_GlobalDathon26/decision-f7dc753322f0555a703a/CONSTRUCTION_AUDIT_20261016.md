# Construction audit — 16 October 2026

**Classification: limited diagnostic.** The existing `packages-final/` is
retained unchanged and frozen by file hashes. This is a scientific-use assessment,
separate from the existing runner-readiness checks.

- All 221 labeled source rows reproduce exactly in the 172/49 local split;
  features and labels were not changed during preparation.
- All 69 eligible 72-hour labels are already positive in the original raw data.
  The censor-aware exclusion rule is supported by the saved host clarification.
- The exact feature–event relationship also occurs in the raw data. Full source
  trajectories and timestamps are unavailable, so upstream label construction
  cannot be independently certified; the correlation alone does not prove leakage.
- No source-supported relabeling or scorer correction was identified.
- The fixed 164-output bank was rescored under both rules: 328 canonical scores
  reproduce the previous results and an independent calculation exactly.

Retain this as a documented scoring-policy consequence, with its small-data,
72-hour eligibility and feature-provenance limitations. It does not establish
a general benefit for useful forecasting or end-to-end clarification.

Audit, reproduction command, frozen hashes and all numerical results:
[construction report](../../../../analysis/construction_audit_20261016/wids/REPORT.md).
