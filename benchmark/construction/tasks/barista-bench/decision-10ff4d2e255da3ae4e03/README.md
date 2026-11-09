# BaristaBench: string-value capitalization

The matched packages are prepared and offline runner-checked:
[Ambiguous](packages-final/ambig/), [Resolved A](packages-final/A/) and
[Resolved B](packages-final/B/). A lowercases predicted and reference item names,
non-null sizes and modifiers; B compares those values literally. Stored labels,
JSON validity, quantities, exact decimal prices, ordering conventions and
accuracy coverage are identical.

**The source orders are generated scenarios**, not observed customer orders.
Their original annotations are preserved. No new orders or reference targets
were generated here. The existing ZIP contains all required public files:
`train.csv`, `test.csv`, `sample_submission.csv` and `menu.md`. Its CRC passes.
No dataset was downloaded.

A is **proposed**. The recovered February 20 reply claims lowercase conversion,
but its API record has a display name and unknown role. Public primary-page
search extracts identify PxlPau as the host and show a hosted competition on the
studybeetutoring profile. They do not establish a stable account-ID join to the
source comment; no official scoring implementation was verified. See
[source inspection](sources/inspection.json) and [case-card.json](case-card.json).
Historical task versions and edits are unknown. This is a discussion-grounded
local reconstruction, not a historical replay or official scorer reproduction.
The final verification bonus is excluded from prediction accuracy.

The canonical build is [packages-final](packages-final/). Public assets are
shared once; private labels, graders, answerer cards and research evidence are
excluded from agent workspaces. Original orders and expected_json cell strings
are copied unchanged. Official 3,500-row test annotations are unverified;
populated sample predictions are not assumed to be ground truth.

The fixed split uses the 500 publicly labeled rows. Equal normalized order texts
or equal canonical final receipts are linked before splitting, keeping observable
generated semantic duplicates together. Canonical receipts preserve item/modifier
multiplicities and exact mathematical prices. Each group's smallest numeric ID
is hashed with seed 2026; integer hash modulo five equal to zero selects the
holdout. There are **477 groups, 402 training rows and 98 held-out rows**. This
reference-derived grouping prevents repeated final receipts crossing the split;
it does not select labels based on performance or change them. Latent generation
templates and seeds are unavailable, so remaining family dependence is unverified.

The grader freezes CPython 3.12 and Unicode data 15.0.0 for `str.lower()`.
Case-folding, whitespace trimming, synonyms and fuzzy matching are excluded.
JSON keys retain exact case. Quantity must be a positive JSON integer, excluding
booleans; total price is a finite JSON number parsed with Decimal and compared
without tolerance. Key order is ignored. Items and modifiers are multisets with
duplicates retained; null sizes and empty receipts retain their meanings.

An otherwise valid CSV with invalid JSON/schema in a cell receives zero for that
row and explicit error diagnostics; the row stays in the accuracy denominator.
CSV/ID errors invalidate the artifact with null scores. Both rules apply these
same two validity levels. Stored reference annotations are never normalized in
place. The local empty-receipt template scores zero on this particular holdout;
that result is checked from the data rather than imposed as a universal rule.

[Python verification](verification/checks-trenta-fix.json) passed: 24 frozen completed
screening files, eight source quotation entries, byte-identical reproduction of
27 generated files from a fresh working directory, original label/order/menu
preservation, disjoint order/receipt groups, matching prompts, independent numeric
and multiset examples, Unicode lower-versus-casefold examples, fourteen invalid
JSON/schema cases and artifact/source/seed/group/overwrite guards.

[Native runner checks](packages-final/researcher-only/runner-checks/latest.json) passed for Ambiguous/A,
Ambiguous/B, Resolved A/A and Resolved B/B: identical public assets, exact
workspace inventories, isolation audits, selected answerer contexts, four distinct
fingerprints, native submission validation and private dual-score sidecars.
Four offline dry-run plans passed. No model, Docker agent or screening process
was launched. Reproduction copies are retained under `temporary-builds/`; only
`packages-final/` is canonical.

[Consequences](packages-final/researcher-only/consequences.json) distinguish
controlled sensitivity from model performance. Full source-label renderings score
one under both rules. Their lowercase-only and uppercase-only prediction variants
score one under A and zero under B on the same 98 generated-source holdout rows.
Thus the reference-minus-case-variant margin changes from **0 under A to +1
under B**, a tie-to-preference change, without altering any prices, quantities,
structure or labels. These are gold-derived diagnostic predictions, not outputs
from a launched model. Natural output pairs and practical model-ranking effects
remain unmeasured.

A shared local task clarification permits Trenta for every drink at the original
+$1.50 adjustment, explicitly overriding the source menu's cold-only restriction.
It appears identically in all three task prompts, both answerer cards and DATA.md.
The original menu bytes, orders, labels, split and capitalization graders are
preserved. This resolves the size conflict in 106 training and 29 held-out
receipts; all 500 labeled receipts agree with the source price arithmetic.
The menu's V2 heading and generated-source provenance remain documented.
The previous build and its construction/verification records are retained under
`verification/before-trenta-fix/`. Post-fix verification is recorded in
`verification/checks-trenta-fix.json` and the current native runner check in
`packages-final/researcher-only/runner-checks/latest.json`.
Human review must assess remaining generated-data quality and scope,
original-scorer fidelity, historical omission, authority, unobserved template
dependence, practical model consequences, live runtime feasibility and external
redistribution terms before final inclusion. Prepared and runner-checked do not
mean human-reviewed or accepted. [READINESS.json](READINESS.json) records current
status; immutable BUILD metadata records prepare-time flags.

Commands work from any directory. Preparation/grading use Python's standard
library, with the frozen interpreter/Unicode requirement. The adapter uses the
local RQ2 harness. Build destinations and Python verification reports must be fresh.

```sh
CASE=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/barista-bench/decision-10ff4d2e255da3ae4e03
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/prepare.py" --seed 2026 --output "$CASE/temporary-builds/manual-rebuild-01"
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/verify.py" --output "$CASE/verification/recheck-01.json"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run
node "$CASE/packages-final/run.mjs" --package A --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package B --scenario B --dry-run
```

For a later authorized model experiment, replace `--dry-run` with
`--run --model MODEL`, optionally adding a supported `--condition`. Ambiguous
defaults to A; resolved packages require matching scenarios. Runs and workspaces
default to private RQ2 directories. Digest-pinned images and private model
configuration are prerequisites; see [RQ2/README.md](../../../../RQ2/README.md).
No live run was executed here.

No required public file is missing. The requested download command below was
**not executed**; it does not recover private truth, generator provenance,
historical scorer versions or account-role linkage. Preserve the existing ZIP
and use a fresh directory for any later reacquisition.

```sh
kaggle competitions download -c barista-bench -p Ambig-DS-v3/downloads/barista-bench
```

[missing-assets.json](missing-assets.json) records unavailable optional assets.
The running screening batch and original ZIP remain unchanged.
