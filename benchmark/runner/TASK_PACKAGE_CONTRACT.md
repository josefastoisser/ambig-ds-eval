# What a task looks like to the runner

The task builders also use this file as a marker to find the root of the runner folder, so keep it here.

## What a built task contains

Each task's `prepare.py` builds one folder with:

- `public/`: the data the agent may see.
- `ambig/`, `A/`, `B/`: the Ambiguous, Full A and Full B prompts.
- `private/`: the hidden test answers, used only by the graders.
- `researcher-only/`: build notes and the row counts that `release.py verify` checks.
- `run.mjs`: a small launcher that hands the task to the runner.

## What a task's `adapter.mjs` does

It connects the task to the runner (`interactive_runner/cli.mjs`). It must:

1. Prepare the task: pick the prompt and the answer card for the chosen package and scenario.
2. Test both graders once on a valid and an invalid submission before any run.
3. Copy only the public files into the agent's workspace.
4. Check the agent's submission has the right format.
5. Score the submission with both graders (rule A and rule B) and keep both scores.

## Rules

- The agent never sees the hidden answers, the graders, the other prompts or the answer cards.
- The simulated user sees only the task prompt, the public files, the chosen answer card and the earlier questions.
- A missing or invalid submission is recorded as failed, not as a score of zero.
- `run.mjs --check` tests all of this offline, without Docker or model calls.
