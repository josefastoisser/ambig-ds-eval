# Prompt and execution protocol

The 150 primary task prompts are copied verbatim into `cases/NNN/prompts/`, indexed with hashes and text in `cases.jsonl`, and preserved at their original package paths. Each case also includes scenario A/B clarification answer cards. Those cards and reconstructed references are evaluator-only; expose only the selected task prompt and public inputs to the agent.

## Shared task wrapper

Complete the task in the provided workspace using the available tools.

The runner appends `You have N minutes to complete the task.` using the configured time limit. The main ordinary benchmark uses the selected case prompt with this wrapper; the code does not add a special ambiguity warning in the Ordinary condition.

## Environment statement

The environment includes Python 3.11, NumPy, pandas, SciPy, and scikit-learn. Internet access and runtime package downloads are unavailable.

## Evaluation-specific clarification invitation

Inspect the supplied instructions and files before asking questions. Check whether any unresolved evaluation choice could materially change your analysis or solution selection. If so, ask a specific clarification question using the question tool before committing to that choice. Do not ask about information already supplied. If you proceed without resolving a consequential choice, explicitly state your assumption before proceeding and record it in your final report.

This addition is applied by the copied runner through the `Evaluation clarification` condition. Scenario-matched answer cards constrain the simulated clarification user. The answerer implementation is preserved at `benchmark/runner/native_question_answerer/answerer.mjs`.

## Other preserved wrapper variants

Current copied runner Generic invitation:

> If you need additional information to complete the task, ask me.

The paper's historical generic invitation is “Use the question tool to ask if the task is ambiguous.” These wordings differ; the current Generic condition must not be described as reproducing that historical wording without selecting the matching historical wrapper.

Current copied runner Explicit clarification:

> Before committing to a consequential interpretation, check whether the supplied instructions or data establish it. If multiple plausible interpretations remain and would materially change your analysis, use the question tool to clarify. If you proceed under an assumption, state it in your final answer.

## Completion requirements

When finished, provide a concise summary of the work completed and the resulting files.

Case-specific prompts additionally define submission filenames, columns, validity rules, and any required method report or implementation files. The exact case prompt governs those requirements.

## Scaffold and environment source

The shared implementation, question tool handling, public/private staging, proxy/isolation controls and pinned Docker build specifications are in `benchmark/runner/interactive_runner/`. Node requirements are in the original `benchmark/runner/package.json`; Python and case-specific preparation requirements are preserved alongside their source. Use each rebuilt case's `run.mjs` adapter, as described in RECONSTRUCTION.md. Root-level historical npm scripts also mention analysis/legacy entry points that are outside this case release.

This release preserves the scaffold source and image-build specifications, not an export of a running Docker image or every provider-expanded internal system message. The separate paper-reproduction archive contains execution traces and historical run configurations. No agent traces, trained models, provider credentials or paid executions are included here.
