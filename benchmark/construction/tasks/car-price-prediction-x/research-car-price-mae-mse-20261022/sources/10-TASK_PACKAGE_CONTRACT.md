# New task adapter contract

Each `RQ1/dataset/<competition>__<decision>/prepare.py` builds shared `public/`,
condition folders `ambig/`, `A/`, `B/`, `private/`, `researcher-only/`, and a thin
`run.mjs`. The dataset creation skill defines the evidence and scientific gates.

The runner core is a library, not a generic loader for arbitrary manifestations.
Use local `RQ2/interactive_runner/{cli,execution,package}.mjs`; existing examples
are `scripts/run_structured.mjs` (recursive assets/structured outputs) and
`scripts/run_sinch.mjs` (tabular outputs). Resolve imports relative to the V3 root
found by walking upwards from the adapter, not a machine-specific absolute path.
Import `evaluatorPython` from `RQ2/config.mjs` for host Python selection.

## Adapter interface

Expose `--package ambig|A|B`, `--scenario A|B` (Ambiguous defaults to A),
`--check|--dry-run|--run`, `--condition`, `--model`, `--runs-root`, and
`--workspace-root`. Resolved A/B require their matching scenario. Map `ambig` to
native `Ambiguous` and A/B to native `Full`; store package/scenario separately in
cell IDs, control metadata and fingerprints. The native `Custom` track is a
transport label, not the ambiguity type.

Call `executeCLI` with an injected ready task catalog and operations factory.
Reuse `createTaskOperations` and override only the task-dependent hooks:

| Hook | Responsibility |
| --- | --- |
| `preparePackage` | Check frozen input hashes; return public source, selected prompt, approved answerer card, minimal public schema, private/excluded paths. |
| `preflightEvaluator` | Exercise actual graders on independently checked valid and invalid artifacts. |
| `stageWorkspace` | Use `stagePublicWorkspace`; copy any additional allowlisted assets; record hashes of every staged input. |
| `preflightPackage` | Check task-specific schema, IDs, held-out inputs and sample format. |
| `createFingerprint` | Extend the core fingerprint with condition/scenario, answerer card, private grader/reference hashes and adapter hash. |
| `validateArtifact` | Validate the actual prediction format and identify implementation files for private export. |
| `gradeArtifact` | Score the same artifact with both A/B graders; choose the intended scenario's score for the native outcome. |

Do not expose manifests, private labels/graders, alternate prompts, discussions,
or answerer cards in `workspace/data/`. The answerer receives the selected card,
public task facts and prior exchanges only; grading labels and debate sources
are excluded. Reuse the native answerer context builder and verify its contents.

## Grading and logs

Each grader accepts a prediction file and fixed private annotations. Agree and
document one task-local CLI such as `--submission FILE --answer FILE`, emitting
one JSON object with `status`, `rawScore`, `metric`, `direction`, `diagnostics`,
and `error`. Scores must be finite or null; invalid submissions get a separate
failure status. Specify whether an implementation emits `passed/failed` or
`valid/invalid` and normalize it in the adapter; do not infer it from a score.

Native `gradeArtifact` returns `status: passed|failed`, `rawScore`, `metric`,
`direction: maximize|minimize`, `diagnostics`, and `error`. Preserve **both** full
grader results plus package/scenario and artifact hash in a researcher-only
`evaluation-rules.json` in the attempt directory; include `ruleScores` in native
diagnostics if useful. The final native score is from the specified scenario.
This dual-score sidecar is a contract for newly built tasks, not a feature
retroactively added to old task attempts by this migration.

Keep A and B scores separate. Do not subtract scores from different metrics or
claim consequences from absolute score differences; test ranking reversals on
fixed annotations and outputs. Missing/invalid artifacts are not numerical zeros.

`--check` must stage all three conditions, compare public data hashes, audit
leakage and answerer context, distinguish package/scenario fingerprints, and
exercise both graders without Docker or model calls. Do not assume perfect=1
or sample=0 for every metric. The adapter needs these checks before it is ready
for live experiments.
