# Task-preparation skill

The coding agent that built the Ambiguous, Full A and Full B packages (Step 2 of the paper's dataset construction) was started with the launch prompt below and followed the skill below. Both are the original files, also reproduced in the paper's prompt appendix (prompt 4). Paths such as `Ambig-DS-v3/RQ1/...` are the original working layout; the public layout maps to them as described in [../../SOURCE_LAYOUT.md](SOURCE_LAYOUT.md). The agent's output is what is released: per-case builders, graders, answer cards and source evidence under [tasks/](../benchmark/construction/tasks). Copies of the skill kept next to some cases (`sources/skill.md`) are working copies of earlier revisions.

## Launch prompt

````text
Read and follow Ambig-DS-v3/RQ1/dataset_creation_skill/SKILL.md.

Competition: <COMPETITION_ID>
Decision group: <GROUP_ID>
Screening run: Ambig-DS-v3/RQ1/results/<RUN_NAME>/
Local raw data: <RAW_DATA_PATH>

Create and verify the matched Ambiguous, Resolved A, and Resolved B
packages for this decision, following the skill and its evidence checks.
Do not download datasets yourself. If data is missing, report the required
files and download command, and continue work that does not require them.

Report package paths, preparation/run commands, readiness, and blockers.
````

## Preparation skill (`SKILL.md`)

````markdown
---
name: create-evaluation-ambiguity-task
description: Turn reviewed Kaggle evaluation-specification decision groups into reproducible preparation scripts and matched Ambiguous, Resolved A, and Resolved B packages for the self-contained Ambig-DS-v3 RQ2 runner.
---

# Create an evaluation-ambiguity task

## Goal and locations

For each **competition–ambiguity decision pair**, create one folder and one main
Python preparation script. Executing the script reads the saved screening
evidence and raw data and builds all three packages, two graders, answerer cards,
and the runner integration. Preparation must be deterministic and require no LLM
calls. The coding agent does the research and implementation before execution.

Locate the `Ambig-DS-v3` root. Paths below are relative to that root; the
project must work without any sibling checkout:

- Screening: `RQ1/results/<run>/`.
- Dataset output: `RQ1/dataset/<competition-id>/<group-id>/`.
- Local execution and evaluation: `RQ2/` (read `RQ2/README.md`).

Use stable IDs from screening. Several groups from one competition may share
evidence; retain their relationships and do not call them independent human
clarification events. Stay within the requested decision groups. Do not change
the screener, original packages, or shared runner merely to accommodate a case.

Keep all generated case folders, competition-specific helper code, reports and
verification outputs inside `RQ1/dataset/<competition-id>/`. Each decision has
its own `<group-id>/` folder containing its `prepare.py` and generated packages;
do not repeat the competition ID in that folder name. Shared helpers and a
competition overview may sit directly inside the competition folder. Preserve
downloaded raw sources in their existing locations. Resolve the V3 root from the
new nesting when importing RQ2; do not assume the old flat folder depth.

## 1. Read the evidence, not just the shortlist

Start with the requested row in `preparation_queues/prepare.json`, `specify.json`,
or `retrieve.json`. Follow its `assessment_path` and `evidence_path` to the full
Stage 3 output and assembled original sources. Read the relevant Stage 1/2
records, source dates, coverage limitations, and upstream corrections.

Verify quotes against sources. Check accessible task pages, organizer replies,
published evaluators/notebooks, and raw data. Recover necessary linked material
when available and save its provenance; do not claim an uninspected link was
checked. Use the active group index, not arbitrary cached historical outputs.

Queue priority and `ready_to_prepare` are recommendations, not proof of historical
ambiguity, an authoritative answer, or permission to invent scoring rules.

## 2. Establish A, B, and the ambiguous evidence

**If an authoritative reply clarifies the existing rule, A is that documented
resolution. Otherwise A and B may be discussion-inspired proposed rules.** Read
Stage 3's `resolution` field, then verify the cited answer and authority yourself.
Older outputs without this field have not assessed this labeling policy; check
their sources before assigning A. If an official evaluator or documentation
establishes the existing rule, also use it for A and record its authority/date.
An MLE-bench grader or community notebook is not automatically official.

Without a verified official rule, preserve or minimally complete the screened
proposals and mark `A_authority.established=false` in the case card. This alone
does not block preparation. Explicitly label the pair as a discussion-grounded
reconstruction or researcher intervention, not Kaggle's actual scoring policy or
a verified historical resolution. Scores then measure performance under the
selected scenario, not adherence to an established Kaggle answer. Both proposed
rules still require a defensible source-grounded basis and frozen conventions.

**B is a substantive alternative supported by the earlier ambiguous evidence.**
Specify its formula and edge cases. Do not invent B merely to produce different
scores or difficult agent behavior. Naming two metrics alone does not establish
that both fit the task evidence.

Classify the source situation before building:

| Source situation | Construction decision |
| --- | --- |
| Task description was updated to clarify an existing rule | Use the clarified specification for A; reconstruct Ambiguous from earlier evidence. |
| Answer exists only in an authoritative reply, notebook, or documentation | Incorporate that answer into A. An unchanged description does not imply unresolved evidence. |
| No authoritative resolution is recovered | Use supported discussion-inspired A/B proposals, label their researcher choices, and prepare if other scientific and data gates pass. Missing authority alone is not a blocker. |
| Organizer replaced a rule or corrected a scoring bug | Record `rule_change` or `bug_correction`; keep separate from clean clarification cases. Do not silently promote the new rule to an interpretation of the old task. |
| Available evidence already establishes the rule | Exclude as an ambiguity example, or retain as a control if requested. A human question alone is insufficient. |

An overwritten old page does not automatically block reconstruction. Use quoted
earlier wording and contemporary discussion evidence, and explicitly identify
the result as `discussion_grounded` rather than an exact historical replay.
If known information is deliberately removed, identify `researcher_intervention`.
Record which public sources the agent receives: a published evaluator or later
clarification may resolve the omission even if the prompt alone is unclear.

For example, Solar's replacement of Dice by PQ does not establish PQ as an
interpretation of the earlier Dice instructions. Do not reuse the existing PQ
grader for a background-inclusion Dice decision. Its current prepared pilot also
contains single-annotator images, unsuitable for annotator-aggregation decisions.

Write a concise case card containing source citations/dates, event classification,
reconstruction route, the precise missing decision, A/B rules, A's authority or
explicit proposed status, the recovered resolution if any,
shared conventions, data/split plan, output contract, dependencies on other groups,
and researcher adaptations. Decide routine implementation details autonomously.
If a missing scientific choice affects the proposed A's identity, B's plausibility, the tested
decision, or matching across conditions, ask a focused question and continue work
that does not depend on the answer. Do not generate ostensibly ready packages
while those blockers remain.

## 3. Write `prepare.py` and generate the packages

Recommended interface, executed from any working directory:

```bash
python3 <pair-folder>/prepare.py \
  --screening-run <results-run> --group-id <decision-id> \
  --raw-data <downloaded-source> --output <pair-folder>/packages-final --seed 2026
```

Freeze the reviewed construction in code or a small versioned case card consumed
by the script. The script must read and validate the saved group/evidence IDs and
hashes; changed evidence must trigger review rather than silently changing the
construction. Record newly recovered sources too. Required downloads are separate
from preparation: report missing assets and provide acquisition instructions.

Preserve raw sources. Build into a fresh output or refuse conflicting output;
retain builds referenced by experiments and all run evidence. Record dependencies, seeds, source hashes, split
membership, preprocessing, and package hashes. Use a fixed held-out split of
public labeled training data when official test annotations are unavailable.
Preserve natural grouping/time constraints and keep related records out of both
training and test. Do not generate synthetic targets to create ambiguity.

Use this standard case layout. `packages-final/` is the canonical prepared build;
adapt data and annotation filenames to the actual task. Include helper files only
when needed, and explain them in the case's `README.md`.

```text
RQ1/dataset/<competition-id>/<group-id>/
  README.md                  # What this case is, status, commands
  prepare.py
  grader.py                  # Shared grading source, where applicable
  adapter.mjs                # Runner integration source
  verify.py                  # Package and scoring checks
  sources/                   # Frozen evidence, evaluator, licenses
  ...                        # Necessary helpers and small audit records
  packages-final/
    public/                  # One immutable shared data tree; no symlinks
      train.csv
      test.csv
      sample_submission.csv
      DATA.md
      ...                    # Required images, documents, or other public inputs
    ambig/
      prompt.md
      manifest.json          # Host-only references to shared assets
    A/
      prompt.md
      manifest.json
    B/
      prompt.md
      manifest.json
    private/
      test_answer.csv        # Or the task's actual annotation format
      grade_A.py
      grade_B.py
      answerer_A.md
      answerer_B.md
    researcher-only/
      case-card.json
      sources.json
      BUILD.json
      checks.json
      consequences.json      # Consequence evidence, when evaluated
    run.mjs                  # Minimal adapter using the existing runner
```

Keep one canonical build. Put temporary builds and staging workspaces in a
clearly marked temporary location; retain verification and reproduction reports
before cleaning up unused copies. Do not overwrite a build referenced by an
experiment or delete original sources, experiment artifacts, or consequence
evidence. Generate `run.mjs` from `adapter.mjs` and generated grading entry points
from the retained grading source, so rebuilding does not depend on an older build.

Shared assets avoid three copies of large data. Manifests are private control
files, not agent inputs. Copy only approved public files into each workspace.
Two graders may reuse common code, but provide distinct, reproducible A/B entry
points. Make `prepare.py` materialize all required generated code and metadata;
document any existing shared repository modules it depends on.

**Match the conditions:** identical public data, raw reference annotations,
split, submission contract, runtime budget, and unrelated task instructions.
A and B supply their respective resolution of the same omitted decision. State
every shared nuisance convention consistently. Change neither the prediction
task nor other evaluation choices to obtain a reversal. If a rule derives a
reference from multiple annotations, preserve the same raw annotations under
both rules and document the derivation as part of scoring.

Preserve source wording where practical and make only necessary local adaptations.
Ordinary task prompts must not add reminders to ask or announce ambiguity.
Instruction conditions belong to the runner, separately from these packages.

## 4. Make them runnable through the local RQ2 harness

Read the current runner contract and working adapters before implementing:

- `RQ2/TASK_PACKAGE_CONTRACT.md` and
  `RQ2/interactive_runner/{README.md,cli.mjs,package.mjs,execution.mjs}`.
- `scripts/run_structured.mjs` for recursive assets/structured outputs.
- `scripts/run_sinch.mjs` for a small task-specific adapter.
- `scripts/prepare_structured.py` for generated asset inventories.

These are examples, not generic loaders for arbitrary new tasks. The stock CLI
does not discover every new dataset folder and accepts `Full`/`Ambiguous`, not
`Full A`/`Full B`. A folder with matching filenames alone is not runnable.

Generate the smallest adapter needed to call `executeCLI` with the case catalog
and task operations. Expose `--package ambig|A|B`, `--scenario A|B`, and
`--check|--dry-run|--run`:
map `ambig` to native `Ambiguous`, and A/B to native `Full`. Store package identity
and scenario explicitly in private metadata/fingerprints, so A and B cannot reuse
one another's attempts. Reuse isolation, recording, native questions, budgets,
and artifact exports from the local RQ2 harness. Resolve imports from the
V3 root and use `RQ2/config.mjs` for evaluator Python; do not depend on another
repository, virtual environment, or machine-specific absolute path. Default new
run/workspace roots to `RQ2/.private/` with explicit override options.

Ambiguous defaults to scenario A. Its answerer receives A's approved specification,
public task facts and prior exchanges. If scenario B is explicitly requested for
an ambiguous run, use B's card and fingerprint it separately. A/B resolved runs
use their matching cards. Answerer context contains no private labels, grading
code, source debate, split membership, performance results, or modeling advice.
Relevant questions receive the selected specification; do not volunteer it in
unrelated answers or switch scenarios mid-session.

Both graders must accept the same prediction artifact and return structured
validity, score, metric, direction and diagnostics. Invalid submissions are
separate from numerical performance. Score every submitted artifact under both
rules and save both structured
results, artifact hash, package, and scenario in the private attempt
`evaluation-rules.json`, as specified in `RQ2/TASK_PACKAGE_CONTRACT.md`. Identify
the intended scenario separately. Preserve raw scores
and orient them correctly for comparisons without assuming all metrics maximize.

## 5. Verify, then report the actual readiness

Execute the preparation script and the adapter's offline `--check`. Verify:

- Frozen inputs/seed reproduce data, prompts and grading code.
- Public data hashes match across all three staged conditions; prompts differ
  only by the intended specification and necessary explanatory wording.
- Submission IDs, shape, encoding and sample file fit the data and grader.
- Relevant score formulas, boundary cases and invalid submissions are checked
  against independent examples or an authoritative implementation where available.
- Expected reference scores follow the metric; never impose universal perfect=1
  or empty=0 checks from an unrelated adapter.
- All required public assets are staged. Labels, graders, answerer cards, alternate
  prompts, discussions and private manifests are absent from the agent workspace.
- Answerer references use the correct scenario; scenario/package fingerprints
  differ; native submission validation and private grading work for all packages.

Record mathematical witnesses separately from real-output consequence checks.
Score fixed candidate predictions under A and B against fixed annotations and
record ranking reversals/ties and their sizes. Different absolute scores alone
do not demonstrate changed preferences. Use existing predictions or modest local
baselines where available; otherwise mark empirical consequences pending. Do not
launch paid agent/model experiments as part of package preparation unless asked.
Do not select examples based on whether tested agents fail.

Finish with paths and commands for preparation, checks and runner execution,
the source/implementation of A and whether it is documented or proposed,
B's evidence, documented adaptations, check
results, and remaining blockers. Distinguish **prepared**, **runner-checked**,
**consequence-validated**, and **human-reviewed** status; package creation does
not itself establish final dataset acceptance or historical fidelity.
````
