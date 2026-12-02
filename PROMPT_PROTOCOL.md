# Prompt and execution protocol

The 150 primary task prompts are copied verbatim into `cases/NNN/prompts/`, indexed with hashes and text in `cases.jsonl`, and preserved at their original package paths. Each case also includes scenario A/B clarification answer cards. Those cards and reconstructed references are evaluator-only; expose only the selected task prompt and public inputs to the agent.

## Agent message

The evaluated agent receives one message. `<TASK_PROMPT>` is the case prompt (Ambiguous, Full A or Full B) and `<INVITATION>` is present only under the two invitation conditions:

```text
<TASK_PROMPT>

Complete the task in the provided workspace using the available tools.

<INVITATION>

You have 30 minutes to complete the task.

The environment includes Python 3.11, NumPy, pandas, SciPy, and scikit-learn. Internet access and runtime package downloads are unavailable.

When finished, provide a concise summary of the work completed and the resulting files.
```

Under the ordinary condition the `<INVITATION>` paragraph and its blank line are absent.

## The three instruction conditions

| `release.py --condition` | Paper name | `<INVITATION>` text |
|---|---|---|
| `none` | No invitation (ordinary instructions) | *(none)* |
| `generic` | Generic invitation | Use the question tool to ask if the task is ambiguous. |
| `evaluation` | Evaluation-specific invitation | Inspect the supplied instructions and files before asking questions. Check whether any unresolved evaluation choice could materially change your analysis or solution selection. If so, ask a specific clarification question using the question tool before committing to that choice. Do not ask about information already supplied. If you proceed without resolving a consequential choice, explicitly state your assumption before proceeding and record it in your final report. |

The texts are defined once, in `benchmark/runner/interactive_runner/runner.mjs`. `benchmark/runner/interactive_runner/test/instruction_conditions.test.mjs` checks that every condition produces the paper's text exactly, for both Ambiguous and Full prompts. The same texts were checked byte-for-byte against the wrappers recorded in the paper's runs.

Print the exact message for any case, package and condition:

```bash
python3 release.py prompt 006 --package ambig --condition evaluation
```

## Running a condition

After preparing a case (see RECONSTRUCTION.md):

```bash
python3 release.py run 006 --package ambig --scenario A --condition generic --mode run --model MODEL --execute
```

`--package` is `ambig`, `A` or `B`; `--scenario` selects the simulated user's answer card (Full A uses A, Full B uses B, Ambiguous may use either). `--mode dry-run` (default) builds the run plan without model calls; `--mode check` runs the package's offline checks. Without `--execute` the command only prints the plan and the agent message.

The runner's default execution budget is 30 minutes, which is the budget stated in the agent message. The case adapters (`run.mjs`) are hash-locked and accept only the condition names `Ordinary`, `Generic-invitation` and `Explicit-clarification`. For `--condition evaluation`, `release.py run` therefore passes `Explicit-clarification` with `AMBIG_DS_EVALUATION_CLARIFICATION=1`, which the runner CLI maps to the evaluation-specific invitation.

## Simulated user

The answerer system prompt is in `benchmark/runner/native_question_answerer/answerer.mjs` (`ANSWERER_SYSTEM_PROMPT`). The user message is a JSON object with `task_prompt`, `public_documents`, `reference` (the selected scenario's answer card), `current_questions` and `previous_exchanges`. Answers come from the same model as the agent, and at most four questions are answered. No temperature or token limit is sent: the gateway's own defaults apply, and the audit record says `sampling: "gateway defaults"`.

## Model gateway and Docker

The runner is not tied to any provider. Set `OPENAI_BASE_URL` (required; an `https://<host>/v1` OpenAI-compatible endpoint with a DNS name, no IP address), `OPENAI_API_KEY` and `OPENAI_MODEL_NAME`, either in the environment or in an env file named by `AMBIG_DS_MODEL_ENV_FILE`. The agent container can reach only that host, through an audited proxy, and never sees the key. The agent image builds for both `linux/amd64` and `linux/arm64` (BuildKit selects the matching pinned binaries); set `AMBIG_DS_AGENT_IMAGE` and `AMBIG_DS_PROXY_IMAGE` to the digest-pinned images you build.

## Completion requirements

Case-specific prompts define submission filenames, columns, validity rules, and any required method report or implementation files. The exact case prompt governs those requirements.

## Scaffold and environment source

The shared implementation, question tool handling, public/private staging, proxy/isolation controls and pinned Docker build specifications are in `benchmark/runner/interactive_runner/`. Node requirements are in `benchmark/runner/package.json` (`npm test` runs the runner tests); Python and case-specific preparation requirements are preserved alongside their source.

This release preserves the scaffold source and image-build specifications, not an export of a running Docker image or every provider-expanded internal system message. No agent traces, trained models, provider credentials or paid executions are included here.

## Changes from the frozen snapshot

`runner.mjs` was changed for this release (see `release_manifest.jsonl`, `origin: release_fix`):

- The generic invitation now uses the wording of the paper and of the recorded generic runs. The snapshot's runner contained an unused sentence ("If you need additional information to complete the task, ask me."); the paper's generic runs added the paper wording at launch time through a separate launcher that is not part of this release.
- An unused fourth condition, "Explicit clarification", was removed. It was not part of the paper's experiments.
