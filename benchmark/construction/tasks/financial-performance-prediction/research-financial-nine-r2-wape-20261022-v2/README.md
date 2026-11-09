# Financial nine-target R2 / WAPE research variant

This is a **private-local, exploratory, runnable research variant**, not an
official historical evaluator. A is the mean of nine target-wise R2 scores;
B is the mean of nine target-wise WAPE ratios. WAPE replaces MAPE by explicit
user authorization. The original `financial-nine-r2-versus-mape-20261022` case
is preserved with its unresolved MAPE-at-zero block. No epsilon, row deletion,
target deletion, label repair, currency conversion or synthetic labels are used.

All 1,624 labeled source records and nine original label strings are retained.
The fixed history-signature split has 981 training, 315 validation and 328
heldout records. Equal historical vectors stay together. This is a proxy grouping,
not verified company identity or temporal independence. The same 170 Q1–Q10
predictors and all public assets are available in every condition; contemporaneous
Q0 metadata and Id are excluded from modeling by one common stated policy.

The 17-policy local bank was fixed before scoring. Public validation selected
different target-wise compositions. Heldout own-rule gains were **A −0.005984
R2; B +0.007664 WAPE**, with proxy-group 95% intervals **A [−0.014721, 0.000127]**
and **B [0.002054, 0.010885]**. This **does not meet** the frozen main-set two-way
consequence criteria. Do not reselect models, partitions or thresholds using these
heldout results. See `study/consequences.json` and its selection/protocol locks.
This study took approximately 38 seconds and 352 MB peak RSS on this host; the
agent execution budget is fixed at 30 minutes in all conditions.

From the repository root, check or plan without model calls:

```bash
python3 Ambig-DS-v3/RQ1/dataset/financial-performance-prediction/research-financial-nine-r2-wape-20261022-v2/verify.py
node Ambig-DS-v3/RQ1/dataset/financial-performance-prediction/research-financial-nine-r2-wape-20261022-v2/packages-ready/run.mjs --check
node Ambig-DS-v3/RQ1/dataset/financial-performance-prediction/research-financial-nine-r2-wape-20261022-v2/packages-ready/run.mjs --package A --dry-run
```

Rebuild into a new case-local directory; the canonical build is never overwritten:

```bash
python3 Ambig-DS-v3/RQ1/dataset/financial-performance-prediction/research-financial-nine-r2-wape-20261022-v2/prepare.py --output Ambig-DS-v3/RQ1/dataset/financial-performance-prediction/research-financial-nine-r2-wape-20261022-v2/rebuilt-review
```

For a later authorized model run, use `packages-ready/run.mjs --run` with
`--package A --scenario A`, `--package B --scenario B`, or
`--package ambig --scenario A`, plus `--model MODEL`. The common native RQ2
runner requires configured model access and digest-pinned Docker agent/proxy
images. **No live model or container preflight has been performed here.** Offline
four-context checks are reported separately. Both numeric grades and the artifact
SHA256 are retained privately for every submission; invalid artifacts have null
scores. The answerer receives only its selected specification and public facts.

Raw scores and orientations are preserved. Frozen analysis losses are
`1 - mean_target_R2` and `mean_target_WAPE`, perfect loss zero, with no clipping
or result-dependent rescaling. Report both metric-specific gains.

`case-card.json`, frozen source IDs/quotes, `construction.lock.json` and
`sources/revision-authorization.json` document the source conflict, omitted
information and all researcher interventions. The historical evidence explicitly
mentions R2 and MAPE; **it does not propose this WAPE revision**. No standalone
redistribution license, company identity map, or observation-as-of chronology
has been recovered. User authorization covers private local preparation/staging,
not a third-party license or public release. No investment, lending, default or
causal deployment benefit is demonstrated. Human review and release review remain
separate from package run readiness.

`CURRENT_BUILD.json` identifies `packages-ready/` as the sole canonical build. The initial `packages-final/` and `packages-reviewed/` directories are preserved intermediate builds and are not current run targets. Host policy prevented directory removal/renaming; no original case or experiment was altered.
