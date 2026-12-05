import assert from "node:assert/strict";
import { mkdtemp, mkdir, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import { createRunFingerprint } from "../package.mjs";
import { createAttemptRecorder } from "../recording.mjs";
import { executeRunsCheck } from "../smoke_checks.mjs";

async function fixture(t) {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-pre-smoke-"));
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  for (const name of ["package", "workspace", "private"]) await mkdir(path.join(root, name));
  await writeFile(path.join(root, "package", "task.md"), "task\n");
  return root;
}

async function fingerprint(root) {
  return createRunFingerprint({
    taskID: "task-1",
    packageRoot: path.join(root, "package"),
    model: { providerID: "custom", modelID: "agent-model" },
    agentImage: `agent@sha256:${"a".repeat(64)}`,
    opencodeVersion: "1.14.41",
    taskVariant: "Ambiguous",
    instructionCondition: "Ordinary",
    taskPrompt: "task",
    wrapper: "wrapper",
    settings: { executionLimitMs: 1000, interactionLimit: 2, answererModel: "answerer" },
  });
}

test("pre-smoke pipeline gates the agent on the exact fingerprint and preserves process-error artifacts", async (t) => {
  const root = await fixture(t);
  const workspace = path.join(root, "workspace");
  const privateDirectory = path.join(root, "private");
  const runFingerprint = await fingerprint(root);
  const recorder = await createAttemptRecorder({ privateDirectory, workspace });
  const calls = [];

  const outcome = await executeRunsCheck({
    policy: { privateDirectory },
    fingerprint: runFingerprint,
    recorder,
    command: ["node", "/runtime/agent.mjs"],
    artifact: { submissionPath: "_submission.csv", implementationPaths: ["model.py"], validation: { valid: true, error: null } },
    runProbe: async ({ fingerprint: received }) => {
      calls.push(["probe", received.sha256]);
      return { ok: true, reportPath: path.join(privateDirectory, "isolation-probe.json") };
    },
    runAgentAndExport: async ({ fingerprint: received, reportPath }) => {
      calls.push(["agent", received.sha256, reportPath]);
      await writeFile(path.join(workspace, "_submission.csv"), "id,prediction\n1,0.4\n");
      await writeFile(path.join(workspace, "model.py"), "prediction = 0.4\n");
      return { exitCode: 7, signal: null, timedOut: false, cleanup: "exited" };
    },
  });

  assert.deepEqual(calls, [
    ["probe", runFingerprint.sha256],
    ["agent", runFingerprint.sha256, path.join(privateDirectory, "isolation-probe.json")],
  ]);
  assert.equal(outcome.execution.status, "process_error");
  assert.equal(outcome.artifact.submission.exists, true);
  assert.equal(await readFile(path.join(privateDirectory, "artifacts", "_submission.csv"), "utf8"), "id,prediction\n1,0.4\n");
});

test("pre-smoke pipeline fails closed before spawning when the gate report is mismatched", async (t) => {
  const root = await fixture(t);
  const workspace = path.join(root, "workspace");
  const privateDirectory = path.join(root, "private");
  const runFingerprint = await fingerprint(root);
  const recorder = await createAttemptRecorder({ privateDirectory, workspace });
  let gateInvoked = false;

  await assert.rejects(executeRunsCheck({
    policy: { privateDirectory },
    fingerprint: runFingerprint,
    recorder,
    command: ["node", "/runtime/agent.mjs"],
    artifact: { submissionPath: "_submission.csv", implementationPaths: [] },
    runProbe: async () => ({ ok: true, reportPath: path.join(privateDirectory, "isolation-probe.json") }),
    runAgentAndExport: async () => { gateInvoked = true; throw new Error("isolation probe binding mismatch; agent execution is blocked"); },
  }), /binding mismatch/);
  assert.equal(gateInvoked, true);
  await assert.rejects(readFile(path.join(privateDirectory, "outcome.json"), "utf8"), /ENOENT/);
});

test("pre-smoke pipeline runs and forwards the bound egress probe", async (t) => {
  const root = await fixture(t);
  const privateDirectory = path.join(root, "private");
  const runFingerprint = await fingerprint(root);
  const recorder = await createAttemptRecorder({ privateDirectory, workspace: path.join(root, "workspace") });
  const egressAssertions = [];
  const assertEgressProbe = async (input) => egressAssertions.push(input);
  const calls = [];

  await executeRunsCheck({
    policy: { privateDirectory },
    egressPolicy: { proxyContainer: "proxy" },
    fingerprint: runFingerprint,
    recorder,
    command: ["agent"],
    artifact: { submissionPath: "_submission.csv", implementationPaths: [] },
    assertEgressProbe,
    runEgressProbe: async (input) => {
      calls.push(["egress", input]);
      return { ok: true, reportPath: path.join(privateDirectory, "egress-probe.json") };
    },
    runProbe: async () => ({ ok: true, reportPath: path.join(privateDirectory, "isolation-probe.json") }),
    runAgentAndExport: async (input) => {
      calls.push(["agent", input]);
      return { exitCode: 0, signal: null };
    },
  });

  assert.equal(calls[0][0], "egress");
  assert.equal(calls[0][1].policy.proxyContainer, "proxy");
  assert.equal(calls[0][1].fingerprint, runFingerprint);
  assert.equal(calls[0][1].privateDirectory, privateDirectory);
  assert.equal(calls[1][1].egressReportPath, path.join(privateDirectory, "egress-probe.json"));
  await calls[1][1].assertEgressProbe({ reportPath: calls[1][1].egressReportPath, fingerprint: runFingerprint });
  assert.equal(egressAssertions[0].policy.proxyContainer, "proxy");
});