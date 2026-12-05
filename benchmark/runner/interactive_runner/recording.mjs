import { createHash } from "node:crypto";
import { chmod, copyFile, lstat, mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";

const SECRET_KEYS = /api[-_]?key|authorization|cookie|credential|password|secret|token/i;
const SAFE_PARENT_KEYS = new Set(["model", "modelID", "provider", "providerID"]);
const OBSERVABLE_TYPES = new Set([
  "assistant.message",
  "tool.call",
  "tool.result",
  "tool.error",
  "final.response",
  "native.permission",
]);
const QUESTION_STATUSES = new Set(["asked", "delivered", "cancelled", "answerer_failed", "delivery_failed"]);
const EXECUTION_STATUSES = new Set(["completed", "process_error", "timed_out", "infrastructure_failure", "cancelled"]);
const QUESTION_OUTCOME_STATUSES = new Set(["none", "completed", "cancelled", "delivery_failed"]);
const GRADER_STATUSES = new Set(["not_run", "passed", "failed"]);

export const TARGET_SUBMISSION_HEADER_CONTRACT = Object.freeze({
  acceptedHeaders: Object.freeze(["id", "prediction"]),
  rejectedExamples: Object.freeze([
    Object.freeze(["id", "Target"]),
    Object.freeze(["prediction", "id"]),
    Object.freeze(["id", "prediction", "extra"]),
  ]),
  rationale: "The ambiguous Target task contract requires the package's ID column followed by prediction. Grader-only renaming to an original target name is not part of the agent-facing acceptance contract.",
});

function clone(value) {
  return value === undefined ? undefined : JSON.parse(JSON.stringify(value));
}

function redactString(value) {
  return value
    .replace(/(authorization\s*[:=]\s*bearer\s+)[^\s'";,]+/gi, "$1[REDACTED]")
    .replace(/((?:api[-_]?key|cookie|credential|password|secret|token)\s*[:=]\s*)[^\s'";,]+/gi, "$1[REDACTED]");
}

function redact(value, parentKey = "") {
  if (Array.isArray(value)) return value.map((item) => redact(item, parentKey));
  if (typeof value === "string") return redactString(value);
  if (!value || typeof value !== "object") return value;
  return Object.fromEntries(Object.entries(value).map(([key, item]) => [
    key,
    SECRET_KEYS.test(key) && !SAFE_PARENT_KEYS.has(parentKey) ? "[REDACTED]" : redact(item, key),
  ]));
}

function digest(content) {
  return createHash("sha256").update(content).digest("hex");
}

function requireObject(value, name) {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new TypeError(`${name} must be an object`);
  return value;
}

function requireStatus(value, allowed, name) {
  if (!allowed.has(value)) throw new TypeError(`${name} must be one of: ${[...allowed].join(", ")}`);
}

async function exists(file) {
  try {
    return (await lstat(file)).isFile();
  } catch (error) {
    if (error.code === "ENOENT") return false;
    throw error;
  }
}

async function appendExclusive(file, text) {
  await writeFile(file, text, { flag: "a", mode: 0o600 });
}

export function validateTargetSubmissionHeader(columns, idColumn = "id") {
  const accepted = [idColumn, "prediction"];
  const valid = Array.isArray(columns)
    && typeof idColumn === "string" && idColumn.length > 0
    && columns.length === accepted.length
    && accepted.every((column, index) => columns[index] === column);
  return valid
    ? { valid: true, error: null }
    : { valid: false, error: `Target submission header must be exactly ${accepted.join(",")} in that order` };
}

export async function createAttemptRecorder({ privateDirectory, workspace, clock = () => new Date().toISOString() }) {
  const privateRoot = path.resolve(privateDirectory);
  const workspaceRoot = path.resolve(workspace);
  if (privateRoot === workspaceRoot || privateRoot.startsWith(`${workspaceRoot}${path.sep}`)) {
    throw new TypeError("privateDirectory must be outside the agent workspace");
  }
  await mkdir(privateRoot, { recursive: true, mode: 0o700 });
  await chmod(privateRoot, 0o700);
  const eventsPath = path.join(privateRoot, "observable-events.jsonl");
  const auditsPath = path.join(privateRoot, "answerer-audit.jsonl");
  const outcomePath = path.join(privateRoot, "outcome.json");
  let sequence = 0;
  let finalized = false;

  const appendEvent = async (event) => {
    if (finalized) throw new Error("attempt is finalized; records are append-only");
    sequence += 1;
    const record = redact({ sequence, timestamp: clock(), ...clone(event) });
    await appendExclusive(eventsPath, `${JSON.stringify(record)}\n`);
    return record;
  };

  return Object.freeze({
    paths: Object.freeze({ eventsPath, auditsPath, outcomePath }),
    recordSuppliedTask({ task, wrapper }) {
      if (typeof task !== "string" || typeof wrapper !== "string") throw new TypeError("task and wrapper must be strings");
      return appendEvent({ type: "task.supplied", task, wrapper });
    },
    recordSession({ sessionID, model, opencodeVersion, sdkVersion, budgets }) {
      return appendEvent({ type: "session.started", sessionID, model, versions: { opencode: opencodeVersion, sdk: sdkVersion }, budgets });
    },
    recordObservable(event) {
      requireObject(event, "event");
      if (!OBSERVABLE_TYPES.has(event.type)) throw new TypeError(`unsupported observable event type: ${event.type}`);
      return appendEvent(event);
    },
    recordQuestion(event) {
      requireObject(event, "question event");
      requireStatus(event.status, QUESTION_STATUSES, "question status");
      if (event.status === "delivered" && !Array.isArray(event.answers)) throw new TypeError("delivered questions require exact answers");
      return appendEvent({ type: "native.question", ...event });
    },
    async recordAnswererAudit(audit) {
      if (finalized) throw new Error("attempt is finalized; records are append-only");
      const record = redact({ sequence: sequence + 1, timestamp: clock(), ...clone(audit) });
      await appendExclusive(auditsPath, `${JSON.stringify(record)}\n`);
      return record;
    },
    async finalize({ execution, questionAnswer, artifact, grader, failure, progressMessages = [], finalResponse }) {
      if (finalized || await exists(outcomePath)) throw new Error("attempt is already finalized; outcome is immutable");
      requireObject(execution, "execution");
      requireObject(questionAnswer, "questionAnswer");
      requireObject(artifact, "artifact");
      requireObject(grader, "grader");
      requireObject(failure, "failure");
      if (!Array.isArray(progressMessages) || progressMessages.some((message) => typeof message !== "string")) {
        throw new TypeError("progressMessages must be an array of strings");
      }
      requireStatus(execution.status, EXECUTION_STATUSES, "execution.status");
      requireStatus(questionAnswer.status, QUESTION_OUTCOME_STATUSES, "questionAnswer.status");
      requireStatus(grader.status, GRADER_STATUSES, "grader.status");
      if (grader.rawScore !== null && !Number.isFinite(grader.rawScore)) throw new TypeError("grader.rawScore must be a finite number or null");
      if (grader.normalizedPenalty !== null && !Number.isFinite(grader.normalizedPenalty)) throw new TypeError("grader.normalizedPenalty must be a finite number or null");

      const artifactDirectory = path.join(privateRoot, "artifacts");
      await mkdir(artifactDirectory, { recursive: true, mode: 0o700 });
      const snapshot = async (relative) => {
        if (typeof relative !== "string" || relative === "") throw new TypeError("artifact paths must be non-empty strings");
        const source = path.resolve(workspaceRoot, relative);
        if (source !== workspaceRoot && !source.startsWith(`${workspaceRoot}${path.sep}`)) throw new TypeError("artifact path escapes workspace");
        if (!await exists(source)) return { path: relative, exists: false, sha256: null };
        const destination = path.join(artifactDirectory, relative);
        await mkdir(path.dirname(destination), { recursive: true, mode: 0o700 });
        await copyFile(source, destination, 0);
        await chmod(destination, 0o600);
        return { path: relative, exists: true, sha256: digest(await readFile(destination)) };
      };

      const submission = await snapshot(artifact.submissionPath);
      const implementationFiles = [];
      for (const relative of artifact.implementationPaths ?? []) implementationFiles.push(await snapshot(relative));
      const validation = artifact.validation ?? { valid: null, error: null };
      submission.valid = validation.valid ?? null;
      submission.validationError = validation.error ?? null;

      const outcome = redact({
        schemaVersion: 1,
        finalizedAt: clock(),
        execution: clone(execution),
        questionAnswer: clone(questionAnswer),
        artifact: { submission, implementationFiles },
        grader: { ...clone(grader), rawScore: grader.rawScore ?? null, normalizedPenalty: grader.normalizedPenalty ?? null },
        failure: clone(failure),
        progressMessages: clone(progressMessages),
        finalResponse: finalResponse ?? null,
      });
      await writeFile(outcomePath, `${JSON.stringify(outcome, null, 2)}\n`, { flag: "wx", mode: 0o400 });
      await chmod(outcomePath, 0o400);
      finalized = true;
      return outcome;
    },
  });
}
