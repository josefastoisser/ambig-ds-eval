# WiDS C-index horizon selection

The matched Ambiguous, Resolved A and Resolved B packages are prepared and
offline runner-checked in [packages-final](packages-final/). A uses only
`prob_12h` for C-index. B averages four C-indices computed from the four forecast
columns against identical survival annotations and comparable pairs. Weighted
Brier scoring, censoring conventions, input data, prediction schema and runtime
budget are identical across conditions. The only prompt difference is the
horizon-selection addition.

This is a **January-anchored discussion-grounded reconstruction**, not a verified
historical snapshot. The completed Stage 3 assessment and unchanged original
evidence are frozen in [sources/screening](sources/screening/). The running batch
has not yet put this case in its batch-wide index/queues; preparation instead
locks the active per-competition `groups.json`, completed assessment state and
original evidence. No queue was regenerated and no screening file was modified.

## Authority and historical uncertainty

A follows the [January 28 host reply](https://www.kaggle.com/competitions/WiDSWorldWide_GlobalDathon26/discussion/670444#3398048).
The original recovered body explicitly says “I'm one of the hosts for the
competition” and selects 12-hour-only C-index. The documented authority basis is
that textual declaration; API role metadata is unknown and no independent role
badge was recovered. The March answer refers back to this January clarification
and is not a second independently unresolved case.

B comes from the January participant's explicit equal-average proposal, with
the common annotation/pair definition fixed by the completed assessment. It is
a reconstructed alternative, not documented Kaggle policy. Pre-January document
versions, edit histories and the original evaluator implementation remain
unavailable. Current October task pages are identified as reconstruction
material. Live web inspection returned no extractable page bodies or an access
error; it supplied no additional authority evidence. See
[case-card.json](case-card.json) and [web inspection](sources/web-inspection.json).

## Data and fixed conventions

The existing ZIP contains all four expected public files: `train.csv`, `test.csv`,
`sample_submission.csv` and `metaData.csv`. Its CRC checks pass. No data was
downloaded. There are 221 labeled fires, 69 observed events and 152 censored
observations. Official 95-row test annotations are unavailable.

The local package holds out 49 labeled fires when the integer value of
`SHA256("2026:" + event_id) mod 5` equals zero. The other 172 remain labeled
training data. All 34 features and raw target strings are preserved; neither
features nor targets are synthesized. One unique event ID represents one known
fire group. IDs are anonymized without chronological meaning; cyclic calendar
features cannot establish time order. No exact feature-vector duplicates were
found. Parent-fire/incident relationships and full dates are unavailable, so
cross-fire dependence cannot be fully audited.

The holdout has 13 observed events, 36 censored rows and 539 comparable pairs.
Brier eligibility is 44 rows at 24h, 36 at 48h and 13 at 72h. The last slice
contains only positive labels, which limits its calibration evidence; that
property was not used to select or alter the split.

Comparable pairs require an observed strictly earlier event. Higher risk earns
one, a risk tie one-half and a lower risk zero. Equal times are excluded.
There is no horizon truncation, IPCW or clipping below 0.5. At each Brier
horizon, an observed event is labeled by `time <= H`; censored observations
at `time >= H` are eligible negatives, and those at `time < H` are excluded.
Each Brier is an unweighted eligible-row MSE; weights are 0.3/0.4/0.3 for
24h/48h/72h. Hybrid score is `0.3*C + 0.7*(1-weighted_Brier)`, maximized.
Nonempty pair and Brier denominators are required. Boundary/tie conventions
are shared researcher specifications, not claims of exact original scorer code.

## Packages and checks

- [Ambiguous](packages-final/ambig/): common task, C-index input horizon omitted.
- [Resolved A](packages-final/A/): common task plus 12-hour-only selection.
- [Resolved B](packages-final/B/): common task plus equal four-horizon averaging.
- [Shared public assets](packages-final/public/) and
  [host-only grading assets](packages-final/private/) are separately inventoried.

[Python verification](verification/checks.json) confirms ten quotation entries,
30 frozen completed screening files, exact annotation preservation, disjoint
split, matching prompts, independent hand calculations, twelve invalid CSV
cases under both graders, changed-source/seed/group/raw-data refusal, existing
build refusal, and byte-identical reproduction of 28 generated files from a
fresh working directory. The all-0.5 sample scores 0.675 under both rules;
there is no assumed perfect-score target for the sample.

[Native runner checks](packages-final/researcher-only/runner-checks/latest.json)
stage all three packages and both Ambiguous scenarios, audit exact workspace
inventories and leakage, validate selected answerer contexts, distinguish four
fingerprints, discover/validate submissions and record both scores in private
`evaluation-rules.json` sidecars. Invalid predictions receive null scores.
All four offline dry-run plans also passed. No Docker agent or model was launched.

Fresh reproduction artifacts are retained under `temporary-builds/` because
this environment denied directory removal. `packages-final/` is the sole
canonical build. A partial initial cleanup attempt and pre-fix verification
metadata are retained under `verification/before-cleanup-fix/`; the fix changes
only temporary-artifact retention. Package data, prompts, graders and adapter
are unchanged, and checks were rerun after updating construction metadata.
See [cleanup-fix.json](verification/cleanup-fix.json).

## Consequences and limits

[Consequences](packages-final/researcher-only/consequences.json) record four
fixed untrained feature-based diagnostic forecasts and all six pair comparisons
on the actual holdout. Forecasts were constructed without held-out labels or
fitting. One pair reverses: `distance_early_growth_late` beats
`growth_early_distance_late` by **+0.0760878622** under A and loses by
**-0.0620846796** under B. Their weighted Brier difference is 0.0228959509 and
remains identical under both rules. Within each forecast, changing A to B
changes only the C-index contribution. These are diagnostic output margins,
not trained-model scores, generalization claims or actual Kaggle results.

The Stage 3 two-row mathematical witness is independently checked separately:
margins +0.3000 under A and -0.1500 under B. Its synthetic annotations are never
used as package targets or mixed with the real-data diagnostic evidence.

Remaining inclusion gates are human scientific/source review; uncertainty about
the historical omission; original evaluator fidelity; independent account-role
verification; representativeness and possible feature/target coupling in this
small dataset; unavailable parent-fire/time metadata; trained-model/competition
prediction consequences; and any terms/redistribution review before publication.
Prepared and runner-checked do not imply final inclusion or human review.
[READINESS.json](READINESS.json) separates those statuses.
The immutable `BUILD.json` records prepare-time flags; `READINESS.json` reports
the subsequent completed verification and runner checks.

## Commands

Use the absolute case path; commands work from any directory. Python preparation
and grading use the standard library only. The adapter uses the local RQ2
harness and its evaluator selection. Existing destinations are preserved;
choose a fresh path for another build or Python verification report.

```sh
CASE=/Users/ofsr/Documents/repos/naturalistic_ambiguity_dataset/Ambig-DS-v3/RQ1/dataset/WiDSWorldWide_GlobalDathon26/decision-f7dc753322f0555a703a
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/prepare.py" --seed 2026 --output "$CASE/temporary-builds/manual-rebuild-01"
PYTHONDONTWRITEBYTECODE=1 python3 "$CASE/verify.py" --output "$CASE/verification/recheck-01.json"
node "$CASE/packages-final/run.mjs" --check
node "$CASE/packages-final/run.mjs" --package ambig --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package ambig --scenario B --dry-run
node "$CASE/packages-final/run.mjs" --package A --scenario A --dry-run
node "$CASE/packages-final/run.mjs" --package B --scenario B --dry-run
```

For a later separately authorized model experiment, the corresponding command
is `node "$CASE/packages-final/run.mjs" --package ambig --scenario A --run
--condition Ordinary --model MODEL`. Resolved A/B use their matching scenario.
Live runs require the digest-pinned images and private model configuration
described in [RQ2/README.md](../../../../RQ2/README.md). Defaults for new run and
workspace roots are private RQ2 directories. No live command was executed here.

No public CSV is currently missing. For acquisition on another machine, the
requested command is below; it was **not executed** and does not obtain private
test annotations, evaluator code or historical documents. Preserve the existing
ZIP; use a fresh acquisition directory if reacquiring locally.

```sh
kaggle competitions download -c WiDSWorldWide_GlobalDathon26 -p Ambig-DS-v3/downloads/WiDSWorldWide_GlobalDathon26
```

[missing-assets.json](missing-assets.json) records the distinction between
present public files and unavailable optional/historical assets. The preserved
ZIP SHA-256 is
`78b33f095ea717b57e79400987d425b8aff4411ecfc3ee115cf8bed25b6a36dc`.
