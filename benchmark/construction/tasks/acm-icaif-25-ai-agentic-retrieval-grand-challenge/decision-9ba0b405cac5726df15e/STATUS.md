# Runnable local pilot — limited diagnostic

The cleaned packages are prepared and all four native runner contexts pass. No Docker, agent or paid model run was launched. This is a researcher intervention grounded in a real MAP-versus-nDCG question, not a verified historical replay or official Kaggle scoring implementation.

## What changed

Agent prompts, public DATA.md and answerer cards now state the task directly; research history stays in the researcher documentation. Averaging explicitly means equal weight per sample_id (one question/candidate-set row), including separate rows that share question text. A/B still differ from Ambiguous only by their metric designation.

All public data, sample predictions, private reference annotations, scoring code and the 1,200-question-group split are byte-identical to the previous build. The prior complete build, construction code and results remain in packages-old/pre-cleanup-20261017/. Canonical packages are packages-final/{ambig,A,B}.

## Construction and verification

The split has 3,601 training rows, 788 public-validation rows and 761 private-test rows. Identical normalized questions and their candidate-set variants stay in one partition; unlabelled corpus text may be shared. Every retained original relevance grade is unchanged. This evaluates query generalization, not new-company or new-document generalization.

Checks passed: source-grade retention; disjoint question groups; frozen asset hashes; exact matched prompts; 120 independent metric permutation examples; zero-positive/AP-denominator boundaries; seven invalid submission cases; all three packages and both Ambiguous scenarios; answerer isolation; native artifact validation; private dual scoring; four distinct fingerprints; rejection of mismatched resolved scenarios. A separate raw-source reconstruction checks reproducibility. See researcher-only/checks.json, runner-checks/latest.json, cleanup-preservation.json and reproduction.json.

## Fixed-candidate consequences

The frozen extension retains all ten original base outputs unchanged and adds matched histogram-boosting and Ridge learners for binary relevance versus exponential gain, plus five fixed histogram-boosting mixtures. Both validation-selected per-task combinations enter the common candidate bank. The resulting 21 named candidates produce 15 distinct output artifacts. Selection uses only public validation; every private prediction file is written and hashed before private labels are opened. The previously inspected held-out split makes this an expanded diagnostic, not an independent confirmation.

| Selection or fixed candidate | A: MAP@5 | B: graded nDCG@5 |
| --- | ---: | ---: |
| A-selected: hgb_binary | 0.44114725 | 0.46456330 |
| B-selected: hgb_binary | 0.44114725 | 0.46456330 |
| Matched HGB graded-gain model | 0.44236932 | 0.47130457 |
| Matched Ridge binary model | 0.43120711 | 0.45848908 |
| Matched Ridge graded-gain model | 0.43073295 | 0.46025320 |
| Shared held-out pool winner: hgb_blend_0.5 | 0.44440356 | 0.47291711 |

**Both rules select the same candidate on validation: Delta_A = 0 and Delta_B = 0.** Their bootstrap difference is exactly zero because their submitted predictions are identical; this is not proof that all future models or runs have zero effect. The shared held-out winner is a post-scoring diagnostic, not the selection rule.

Six of 105 distinct-output pairs strictly reverse. The matched Ridge binary/gain pair has Delta_A = +0.00047416 and Delta_B = +0.00176412. Exploratory question-cluster bootstrap 95% intervals are [-0.00318736, +0.00386696] and [-0.00233449, +0.00570736], respectively. Both include zero. Other reversals also have small margins; none is promoted by searching the held-out data. The matched HGB graded-gain model beats its binary counterpart under both rules.

The scoring policies can disagree, but the tested bank does not establish a robust benefit from rule-specific validation selection. Status: **limited diagnostic**, suitable for an exploratory agent run, not a strong addition to the consequential shortlist. Agent R/G have not been measured. Mathematical witnesses are separate from these actual-output tests.

## Runtime and remaining limits

The complete expanded candidate check took 142.50 seconds and peaked at 521,125,888 bytes (~497 MiB), with numerical libraries capped at two threads. Public inputs occupy ~504 MB. Native dry-run checks use 30 minutes, 2 CPUs and 4 GiB RAM. Actual container/API execution is untested.

Original historical page/scorer versions, official hidden qrels and reply-authority verification remain unavailable; they are not needed for this explicitly proposed local comparison. This offline learning adaptation is not equivalent to the original API prompt-optimization setup. Publication still requires human scientific and source-license review.

Build/check/run commands are in README.md; detailed outputs, hashes and the exploratory clustered bootstrap are in packages-final/researcher-only/.
