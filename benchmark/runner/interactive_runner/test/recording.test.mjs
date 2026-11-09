import assert from "node:assert/strict";
import { mkdtemp, mkdir, readFile, stat, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import {
  TARGET_SUBMISSION_HEADER_CONTRACT,
  createAttemptRecorder,
  validateTargetSubmissionHeader,
} from "../recording.mjs";

async function fixture(t) {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-recording-"));
  const workspace = path.join(root, "workspace");
  const privateDirectory = path.join(root, "private");
  await mkdir(workspace);
  await mkdir(privateDirectory);
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  return { root, workspace, privateDirectory };
}

function deterministicClock() {
  let tick = 0;
  return () => new Date(Date.UTC(2026, 9, 1, 12, 0, tick++)).toISOString();
}

async function jsonLines(file) {
  return (await readFile(file, "utf8")).trim().split("\n").map(JSON.parse);
}

test("ordered observable events retain tool inputs, results, errors, and redact credentials", async (t) => {
  const { workspace, privateDirectory } = await fixture(t);
  const recorder = await createAttemptRecorder({ privateDirectory, workspace, clock: deterministicClock() });

  await recorder.recordSuppliedTask({ task: "Predict rows", wrapper: "Ordinary wrapper" });
  await recorder.recordSession({ sessionID: "session-1", model: { providerID: "custom", modelID: "agent" }, opencodeVersion: "1.14.41", sdkVersion: "1.14.39", budgets: { executionLimitMs: 1000, interactionLimit: 2 } });
  await recorder.recordObservable({ type: "assistant.message", text: "I will inspect the data." });
  await recorder.recordObservable({ type: "tool.call", tool: "bash", callID: "call-1", input: { command: "head data/train.csv", authorization: "Bearer secret" } });
  await recorder.recordObservable({ type: "tool.result", tool: "bash", callID: "call-1", result: { stdout: "id,x", apiKey: "hidden" } });
  await recorder.recordObservable({ type: "tool.error", tool: "read", callID: "call-2", error: { message: "ENOENT", token: "hidden" } });

  const events = await jsonLines(path.join(privateDirectory, "observable-events.jsonl"));
  assert.deepEqual(events.map((event) => event.sequence), [1, 2, 3, 4, 5, 6]);
  assert.deepEqual(events.map((event) => event.type), ["task.supplied", "session.started", "assistant.message", "tool.call", "tool.result", "tool.error"]);
  assert.equal(events[3].input.authorization, "[REDACTED]");
  assert.equal(events[4].result.apiKey, "[REDACTED]");
  assert.equal(events[5].error.token, "[REDACTED]");
  assert.equal(JSON.stringify(events).includes("Bearer secret"), false);
});

test("credential-shaped values embedded in free text are redacted from logs", async (t) => {
  const { workspace, privateDirectory } = await fixture(t);
  const recorder = await createAttemptRecorder({ privateDirectory, workspace, clock: deterministicClock() });
  const authorizationHeader = ["Author", "ization: ", "Bear", "er TEST_CREDENTIAL_VALUE"].join("");
  await recorder.recordObservable({
    type: "tool.call",
    tool: "bash",
    callID: "call-secret",
    input: { command: `curl -H '${authorizationHeader}' https://example.invalid` },
  });
  await recorder.recordAnswererAudit({
    attempt: 1,
    error: { message: "provider rejected api_key=TEST_API_KEY_VALUE" },
  });

  const logs = `${await readFile(path.join(privateDirectory, "observable-events.jsonl"), "utf8")}\n${await readFile(path.join(privateDirectory, "answerer-audit.jsonl"), "utf8")}`;
  assert.doesNotMatch(logs, /TEST_CREDENTIAL_VALUE|TEST_API_KEY_VALUE/);
  assert.match(logs, /\[REDACTED\]/);
});

test("question records distinguish exact delivered answers from cancellation and harness failure", async (t) => {
  const { workspace, privateDirectory } = await fixture(t);
  const recorder = await createAttemptRecorder({ privateDirectory, workspace, clock: deterministicClock() });

  await recorder.recordQuestion({ requestID: "q1", questions: [{ question: "Target?", options: [] }], status: "asked" });
  await recorder.recordQuestion({ requestID: "q1", questions: [{ question: "Target?", options: [] }], answers: [["val_2"]], status: "delivered" });
  await recorder.recordQuestion({ requestID: "q2", questions: [{ question: "Metric?", options: [] }], status: "cancelled" });
  await recorder.recordQuestion({ requestID: "q3", questions: [{ question: "Format?", options: [] }], answers: [["id,prediction"]], status: "delivery_failed", error: { message: "bridge unavailable" } });

  const events = await jsonLines(path.join(privateDirectory, "observable-events.jsonl"));
  assert.deepEqual(events.map((event) => event.status), ["asked", "delivered", "cancelled", "delivery_failed"]);
  assert.deepEqual(events[1].answers, [["val_2"]]);
  assert.notEqual(events[3].status, "cancelled");
  assert.notEqual(events[3].status, "user_dismissed");
});

test("private answerer audits stay outside the workspace with owner-only permissions", async (t) => {
  const { workspace, privateDirectory } = await fixture(t);
  const recorder = await createAttemptRecorder({ privateDirectory, workspace, clock: deterministicClock() });
  await recorder.recordAnswererAudit({ request: { body: "private context", apiKey: "secret" }, response: { body: "private answer" } });

  const auditPath = path.join(privateDirectory, "answerer-audit.jsonl");
  assert.equal((await stat(auditPath)).mode & 0o777, 0o600);
  assert.match(await readFile(auditPath, "utf8"), /private context/);
  assert.doesNotMatch(await readFile(auditPath, "utf8"), /secret/);
  await assert.rejects(readFile(path.join(workspace, "answerer-audit.jsonl"), "utf8"), /ENOENT/);
});

test("final outcome separates progress messages from the true final response and other states", async (t) => {
  const { workspace, privateDirectory } = await fixture(t);
  await writeFile(path.join(workspace, "_submission.csv"), "id,prediction\n1,0.4\n");
  await writeFile(path.join(workspace, "model.py"), "prediction = 0.4\n");
  const recorder = await createAttemptRecorder({ privateDirectory, workspace, clock: deterministicClock() });

  const outcome = await recorder.finalize({
    execution: { status: "process_error", exitCode: 7, signal: null },
    questionAnswer: { status: "delivery_failed", asked: 1, delivered: 0, cancelled: 0 },
    artifact: { submissionPath: "_submission.csv", validation: { valid: false, error: "wrong row count" }, implementationPaths: ["model.py"] },
    grader: { status: "not_run", rawScore: null, normalizedPenalty: 0.0 },
    failure: { timeout: false, infrastructure: true, detail: "container exited" },
    progressMessages: ["Inspecting data.", "Training baseline."],
    finalResponse: "Execution stopped after writing files.",
  });

  assert.equal(outcome.execution.status, "process_error");
  assert.equal(outcome.questionAnswer.status, "delivery_failed");
  assert.equal(outcome.artifact.submission.exists, true);
  assert.equal(outcome.artifact.submission.valid, false);
  assert.equal(outcome.artifact.submission.validationError, "wrong row count");
  assert.equal(outcome.grader.status, "not_run");
  assert.equal(outcome.grader.rawScore, null);
  assert.equal(outcome.grader.normalizedPenalty, 0.0);
  assert.equal(outcome.failure.timeout, false);
  assert.equal(outcome.failure.infrastructure, true);
  assert.deepEqual(outcome.progressMessages, ["Inspecting data.", "Training baseline."]);
  assert.equal(outcome.finalResponse, "Execution stopped after writing files.");
  assert.equal(await readFile(path.join(privateDirectory, "artifacts", "_submission.csv"), "utf8"), "id,prediction\n1,0.4\n");
  assert.equal(await readFile(path.join(privateDirectory, "artifacts", "model.py"), "utf8"), "prediction = 0.4\n");
});

test("missing artifact and grader failure preserve null raw score and explicit penalty", async (t) => {
  const { workspace, privateDirectory } = await fixture(t);
  const recorder = await createAttemptRecorder({ privateDirectory, workspace, clock: deterministicClock() });
  const outcome = await recorder.finalize({
    execution: { status: "timed_out", exitCode: null, signal: "SIGTERM" },
    questionAnswer: { status: "none", asked: 0, delivered: 0, cancelled: 0 },
    artifact: { submissionPath: "_submission.csv", validation: { valid: false, error: "no submission artifact found" }, implementationPaths: [] },
    grader: { status: "failed", rawScore: null, normalizedPenalty: 0.0, error: "no submission" },
    failure: { timeout: true, infrastructure: false, detail: "budget exhausted" },
    finalResponse: null,
  });

  assert.equal(outcome.artifact.submission.exists, false);
  assert.equal(outcome.artifact.submission.valid, false);
  assert.equal(outcome.artifact.submission.validationError, "no submission artifact found");
  assert.equal(outcome.grader.rawScore, null);
  assert.equal(outcome.grader.normalizedPenalty, 0.0);
});

test("outcome is immutable and recorder refuses appends after finalization", async (t) => {
  const { workspace, privateDirectory } = await fixture(t);
  const recorder = await createAttemptRecorder({ privateDirectory, workspace, clock: deterministicClock() });
  const input = {
    execution: { status: "completed", exitCode: 0, signal: null },
    questionAnswer: { status: "none", asked: 0, delivered: 0, cancelled: 0 },
    artifact: { submissionPath: "_submission.csv", validation: { valid: null, error: null }, implementationPaths: [] },
    grader: { status: "not_run", rawScore: null, normalizedPenalty: null },
    failure: { timeout: false, infrastructure: false, detail: null },
    finalResponse: "Done",
  };
  await recorder.finalize(input);
  assert.equal((await stat(path.join(privateDirectory, "outcome.json"))).mode & 0o777, 0o400);
  await assert.rejects(recorder.recordObservable({ type: "assistant.message", text: "late" }), /finalized/);
  await assert.rejects(recorder.finalize(input), /finalized|exist/);
});

test("documented Target header contract accepts only exact id,prediction schema", () => {
  assert.deepEqual(TARGET_SUBMISSION_HEADER_CONTRACT.acceptedHeaders, ["id", "prediction"]);
  assert.deepEqual(validateTargetSubmissionHeader(["id", "prediction"]), { valid: true, error: null });
  for (const columns of [["id", "Target"], ["id", "target"], ["prediction", "id"], ["id", "prediction", "extra"]]) {
    const result = validateTargetSubmissionHeader(columns);
    assert.equal(result.valid, false);
    assert.match(result.error, /exactly.*id,prediction/i);
  }
});
