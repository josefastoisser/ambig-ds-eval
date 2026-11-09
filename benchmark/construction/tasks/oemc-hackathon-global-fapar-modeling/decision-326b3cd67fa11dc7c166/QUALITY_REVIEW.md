# Quality criteria review — 2 November 2026

This is a researcher self-audit, not independent human acceptance. The exact screening group recommended preparation after human review and found insufficient evidence of genuine historical ambiguity.

| Criterion | Finding | Evidence / limitation |
| --- | --- | --- |
| Genuine ambiguity | Controlled intervention only; historical claim fails | Current Evaluation explicitly specifies MedAE. Ambiguous removes the sentence and formula. RMSE is discussion-grounded; historical page versions, launch instructions and evaluator configuration remain incomplete. Original metric-revealing sources are excluded from agent inputs. |
| Realistic downstream meaning | Supported mathematically; motivations proposed | MedAE measures typical absolute error; RMSE gives large errors quadratic influence. No verified stakeholder preference for RMSE is claimed. |
| Demonstrated consequences | Cross-scoring completed; main adaptation gate fails | Fixed ten-candidate bank, public validation selection, same 500 heldout references. Selected pair reverses but A's gain is small; both cluster-bootstrap intervals include zero. No holdout-based revisions. All nulls, non-reversals and descriptive winners retained. |
| Matched construction | Offline checks pass | Same public data, labels, rows, weights, contract, runtime and budget; only resolution differs. All station histories and identical-terrain groups isolated. No future-time claim. |
| Correct evaluation | Offline checks pass | Independent sklearn oracles, arithmetic even median, real prediction dual scores, invalid status separate from score, ID alignment, native staging/privacy/context audits and distinct scenario fingerprints. No score normalization. |
| Usable/reproducible | Technical preparation passes; human acceptance pending | Byte-identical rebuild; frozen sources/code/seed; preserved ZIP; Zenodo v1 checksums match and data is CC BY 4.0 with attribution. Fits/predictions take ~7.6 seconds. Live Docker/model access untested; no paid calls. Managed cleanup restriction handled by retaining verification fixtures. |

Admission decision: retain the package and its inconclusive consequence result for review/diagnostics. Do not count this as a confirmed historical ambiguity or a qualifying main adaptation example. Do not choose new splits or candidates to obtain admission. New research would require a separately versioned, justified protocol and disclosure of this holdout exposure.

The canonical BUILD is frozen at preparation time. Actual later status comes from READINESS.json and the evidence it links. The retained adapter's final dry-run `scientificReadiness` boolean mirrors technical `BUILD.ready`; despite that inherited field name, it does **not** mean historical fidelity, two-way consequence evidence, or human acceptance. This limitation is disclosed rather than rewriting the build referenced by fixed-prediction experiments. `--check` itself reports scientific readiness as requiring consequence and human review.
