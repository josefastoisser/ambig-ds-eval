# Dataset quality criteria

Working acceptance checklist. A shortlisted or runnable case does not automatically pass every criterion.

1. **Genuine ambiguity.** A and B are defensible given everything the agent can access. Support this with task/discussion evidence; label researcher omissions and reconstructions. A human question alone is insufficient.

2. **Realistic downstream meaning.** Explain how A and B reflect different user priorities, acceptance requirements or output contracts. Distinguish documented uses from plausible motivations we propose.

3. **Demonstrated consequences.** From a fixed, credible candidate bank, select using A and B on public validation. Include strong solutions that might satisfy both rules. For the main adaptation set, require meaningful held-out gains in **both directions**: A's selection wins under A; B's wins under B. Check uncertainty. Positive average R alone is insufficient.

4. **Matched construction.** Conditions share data, references, splits, tools and budgets; only the tested specification changes. Prevent data/answer leakage. Ordinary instructions must not announce ambiguity.

5. **Correct evaluation.** Independently verify graders and shared conventions. Score each output under both rules; separate failures from scores. Fix normalization before agent results. Answerers consistently supply the selected scenario.

6. **Usable and reproducible.** A competent baseline fits the budget; preparation and runner checks pass. Record sources, versions and edits. Require obtainable data, a permitted release/rebuild route, and researcher review.

**Selection policy:** agent R/G are outcomes, not admission requirements. Preserve null/negative results and disclose prior pilot exposure.

**Separate diagnostics:** substantial eligibility/output-contract penalties can qualify separately without two-way gains. Reporting-unit-only cases remain outside the current paper's substantive-rule definition unless that scope is revised.
