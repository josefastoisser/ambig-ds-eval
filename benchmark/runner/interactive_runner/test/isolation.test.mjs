import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { EventEmitter } from "node:events";
import { chmod, mkdtemp, mkdir, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createInterface } from "node:readline";
import test from "node:test";

import {
  assertFreshIsolationProbe,
  buildContainerInvocation,
  createIsolatedOpenCodeController,
  createIsolationPolicy,
  executeIsolatedOpenCodeRequest,
  isolationBinding,
  runIsolatedAgentAndExport,
  runIsolatedAgent,
  runWithAgentExitMonitor,
  writeIsolationProbeReport,
} from "../isolation.mjs";

async function fixture(t) {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-isolation-unit-"));
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  for (const name of ["workspace", "runtime", "private"]) await mkdir(path.join(root, name));
  return root;
}

test("agent exit terminates a pending experiment and releases its wait process", async () => {
  const watcher = new EventEmitter();
  watcher.kill = () => { watcher.killed = true; };
  const running = runWithAgentExitMonitor({
    agentContainer: "ambig-agent-exit-test",
    experiment: () => new Promise(() => {}),
    spawnProcess: (command, args) => {
      assert.equal(command, "docker");
      assert.deepEqual(args, ["wait", "ambig-agent-exit-test"]);
      return watcher;
    },
  });
  watcher.emit("exit", 0);
  await assert.rejects(running, /agent container exited/i);
  assert.equal(watcher.killed, true);
});

test("a controller can abort while an event read remains pending", async context => {
  const source = await readFile(new URL("../opencode_controller.mjs", import.meta.url), "utf8");
  const program = source.replace('import { createOpencodeClient } from "/opt/opencode/node_modules/@opencode-ai/sdk/dist/v2/client.js";', `
const createOpencodeClient = () => ({
  event: { subscribe: async () => ({ stream: {
    [Symbol.asyncIterator]() { return { next: () => new Promise(() => {}), return: async () => ({ done: true }) }; }
  } }) },
  session: { abort: async () => ({ data: true }) }
});`);
  const child = spawn(process.execPath, ["--input-type=module", "--eval", program], { stdio: ["pipe", "pipe", "pipe"] });
  context.after(() => child.kill());
  const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
  const reply = async () => {
    let timer;
    try {
      const line = await Promise.race([lines.next(), new Promise((resolve, reject) => { timer = setTimeout(() => reject(new Error("controller reply stalled")), 1000); })]);
      return JSON.parse(line.value);
    } finally { clearTimeout(timer); }
  };
  child.stdin.write(JSON.stringify({ id: 1, request: { operation: "event.subscribe", parameters: {} } }) + "\n");
  assert.equal((await reply()).result.subscriptionID, "events-1");
  child.stdin.write(JSON.stringify({ id: 2, request: { operation: "event.next", subscriptionID: "events-1" } }) + "\n");
  child.stdin.write(JSON.stringify({ id: 3, request: { operation: "session.abort", parameters: {} } }) + "\n");
  assert.deepEqual(await reply(), { id: 3, result: { data: true } });
});

test("controller abort and close remain bounded when the server stops replying", { timeout: 1000 }, async () => {
  const controller = createIsolatedOpenCodeController({
    container: "ambig-controller-shutdown-test",
    shutdownTimeoutMs: 10,
    execute: async (container, request) => request.operation === "event.subscribe" ? { subscriptionID: "events-1" } : new Promise(() => {}),
  });
  await controller.client.session.abort({ sessionID: "session-1" });
  await controller.close();
});

function policy(root, overrides = {}) {
  return createIsolationPolicy({
    image: "node:24-alpine@sha256:" + "a".repeat(64),
    workspace: path.join(root, "workspace"),
    runtimeDirectory: path.join(root, "runtime"),
    privateDirectory: path.join(root, "private"),
    workspaceVolume: "ambig-ws-test",
    runtimeVolume: "ambig-runtime-test",
    requiredReads: ["/workspace/task.md", "/runtime/opencode.json"],
    dependencyChecks: [
      { kind: "node-builtin", name: "node:fs" },
      { kind: "executable", path: "/usr/local/bin/node", args: ["--version"] },
    ],
    forbiddenPaths: [
      "/host-home",
      "/repository-root",
      "/benchmark-references",
      "/control-metadata",
      "/other-condition",
      "/prior-runs",
      "/home/agent/.cache",
    ],
    ...overrides,
  });
}

test("container invocation is a fail-closed least-privilege specification", async (t) => {
  const root = await fixture(t);
  const value = policy(root);
  const invocation = buildContainerInvocation(value, { mode: "agent", command: ["node", "agent.mjs"] });
  const joined = invocation.args.join(" ");

  assert.equal(invocation.command, "docker");
  assert.match(joined, /--network none/);
  assert.match(joined, /--read-only/);
  assert.match(joined, /--user 65532:65532/);
  assert.match(joined, /--cap-drop ALL/);
  assert.match(joined, /no-new-privileges/);
  assert.match(joined, /--pids-limit 256/);
  assert.match(joined, /--memory 4g/);
  assert.match(joined, /--cpus 2/);
  assert.match(joined, /\/workspace/);
  assert.match(joined, /\/runtime.*readonly/);
  assert.doesNotMatch(joined, new RegExp(root.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  assert.match(joined, /src=ambig-ws-test,dst=\/workspace/);
  assert.match(joined, /src=ambig-runtime-test,dst=\/runtime,readonly/);
  assert.equal(invocation.options.env.HOME, undefined);
  assert.deepEqual(Object.keys(invocation.options.env).sort(), ["PATH"]);
});

test("policy rejects mutable images, broad mounts, credentials, and unenforceable network allowlists", async (t) => {
  const root = await fixture(t);
  assert.throws(() => policy(root, { image: "node:24-alpine" }), /digest-pinned/);
  assert.throws(() => policy(root, { extraMounts: [{ source: path.dirname(root), target: "/host" }] }), /extra mounts are not permitted/);
  assert.throws(() => policy(root, { environment: { HOME: "/Users/person", API_KEY: "secret" } }), /environment key.*not allowlisted|credential/i);
  assert.throws(() => policy(root, { network: { mode: "allowlist", endpoints: ["api.example.test:443"] } }), /cannot enforce endpoint allowlists.*fail closed/i);
  assert.throws(() => policy(root, { requiredReads: ["/etc/passwd"] }), /required read.*workspace.*runtime/i);
  assert.throws(() => policy(root, { dependencyChecks: [{ kind: "executable", path: "node" }] }), /absolute executable path/i);
});

test("proxy isolation attaches only to a fingerprint-bound internal network with dummy authorization", async (t) => {
  const root = await fixture(t);
  const network = {
    mode: "restricted-proxy",
    internalNetwork: "ambig-internal-attempt-123",
    proxyContainer: "ambig-proxy-attempt-123",
    policySha256: "b".repeat(64),
  };
  const value = policy(root, { network });
  const invocation = buildContainerInvocation(value, { mode: "agent", command: ["node", "agent.mjs"] });
  const joined = invocation.args.join(" ");

  assert.match(joined, /--network ambig-internal-attempt-123/);
  assert.doesNotMatch(joined, /ambig-external/);
  assert.match(joined, /OPENAI_API_KEY=proxy-managed-placeholder/);
  assert.match(joined, /OPENAI_BASE_URL=http:\/\/ambig-proxy-attempt-123:8080\/v1/);
  assert.throws(() => policy(root, { network: { mode: "restricted-proxy", internalNetwork: "ambig-internal-attempt-123" } }), /proxyContainer|policySha256/);
  assert.throws(() => policy(root, { network: { ...network, externalNetwork: "ambig-external-attempt-123" } }), /external/i);
});

test("probe reports are private, fingerprint-bound, and stale or failed reports block execution", async (t) => {
  const root = await fixture(t);
  const value = policy(root);
  const fingerprint = { sha256: "run-fingerprint" };
  const binding = isolationBinding({ policy: value, fingerprint });
  const reportPath = await writeIsolationProbeReport({
    privateDirectory: value.privateDirectory,
    report: { ok: true, binding, checkedAt: "2026-10-01T10:00:00.000Z", checks: [{ name: "network", ok: true }] },
  });

  await assertFreshIsolationProbe({
    reportPath,
    policy: value,
    fingerprint,
    now: new Date("2026-10-01T10:01:00.000Z"),
    maxAgeMs: 120_000,
  });
  await assert.rejects(assertFreshIsolationProbe({
    reportPath,
    policy: value,
    fingerprint: { sha256: "different" },
    now: new Date("2026-10-01T10:01:00.000Z"),
    maxAgeMs: 120_000,
  }), /binding mismatch/);
  await assert.rejects(assertFreshIsolationProbe({
    reportPath,
    policy: value,
    fingerprint,
    now: new Date("2026-10-01T10:03:00.001Z"),
    maxAgeMs: 120_000,
  }), /stale/);

  const report = JSON.parse(await readFile(reportPath, "utf8"));
  report.ok = false;
  await writeFile(reportPath, JSON.stringify(report));
  await assert.rejects(assertFreshIsolationProbe({ reportPath, policy: value, fingerprint }), /probe failed/);
  await assert.rejects(runIsolatedAgent({
    policy: value,
    fingerprint,
    reportPath,
    command: ["definitely-must-not-run"],
  }), /probe failed/);
});

test("isolated execution exports the workspace even when the agent process fails", async () => {
  const calls = [];
  const result = await runIsolatedAgentAndExport({
    policy: { workspaceVolume: "ws" },
    fingerprint: { sha256: "fingerprint" },
    reportPath: "/private/probe.json",
    command: ["agent"],
    runAgent: async () => {
      calls.push("run");
      return { exitCode: 7, signal: null };
    },
    exportWorkspace: async () => calls.push("export"),
  });

  assert.deepEqual(calls, ["run", "export"]);
  assert.deepEqual(result, { exitCode: 7, signal: null });
});

test("isolated execution forwards the bound egress gate to the agent", async () => {
  const calls = [];
  const assertEgressProbe = async () => {};
  await runIsolatedAgentAndExport({
    policy: { workspaceVolume: "ws" },
    fingerprint: { sha256: "fingerprint" },
    reportPath: "/private/isolation-probe.json",
    egressReportPath: "/private/egress-probe.json",
    assertEgressProbe,
    command: ["agent"],
    runAgent: async (input) => {
      calls.push(input);
      return { exitCode: 0, signal: null };
    },
    exportWorkspace: async () => {},
  });

  assert.equal(calls[0].egressReportPath, "/private/egress-probe.json");
  assert.equal(calls[0].assertEgressProbe, assertEgressProbe);
});

test("isolated agent timeout terminates the process and reports cleanup", async (t) => {
  const root = await fixture(t);
  const value = policy(root);
  const fingerprint = { sha256: "run-fingerprint" };
  const reportPath = await writeIsolationProbeReport({
    privateDirectory: value.privateDirectory,
    report: {
      ok: true,
      binding: isolationBinding({ policy: value, fingerprint }),
      checkedAt: new Date().toISOString(),
      checks: [{ name: "probe", ok: true }],
    },
  });
  const listeners = {};
  const signals = [];
  const child = {
    once: (name, callback) => { listeners[name] = callback; },
    kill: (signal) => { signals.push(signal); queueMicrotask(() => listeners.exit(null, signal)); return true; },
  };

  const result = await runIsolatedAgent({
    policy: value,
    fingerprint,
    reportPath,
    command: ["node", "agent.mjs"],
    timeoutMs: 5,
    spawnProcess: () => child,
  });

  assert.deepEqual(signals, ["SIGTERM"]);
  assert.deepEqual(result, { exitCode: null, signal: "SIGTERM", timedOut: true, cleanup: "terminated" });
});

test("restricted-proxy agent requires a fresh bound egress probe before spawn", async (t) => {
  const root = await fixture(t);
  const value = policy(root, { network: { mode: "restricted-proxy", internalNetwork: "ambig-internal-attempt-123", proxyContainer: "ambig-proxy-attempt-123", policySha256: "b".repeat(64) } });
  const fingerprint = { sha256: "run-fingerprint" };
  const reportPath = await writeIsolationProbeReport({
    privateDirectory: value.privateDirectory,
    report: { ok: true, binding: isolationBinding({ policy: value, fingerprint }), checkedAt: new Date().toISOString(), checks: [{ name: "probe", ok: true }] },
  });
  let spawned = false;
  await assert.rejects(runIsolatedAgent({ policy: value, fingerprint, reportPath, command: ["node"], spawnProcess: () => { spawned = true; } }), /egress probe.*blocked/i);
  assert.equal(spawned, false);

  const calls = [];
  const child = { once(name, callback) { if (name === "exit") queueMicrotask(() => callback(0, null)); } };
  await runIsolatedAgent({
    policy: value,
    fingerprint,
    reportPath,
    egressReportPath: path.join(value.privateDirectory, "egress-probe.json"),
    assertEgressProbe: async (input) => calls.push(input),
    command: ["node"],
    spawnProcess: () => { spawned = true; return child; },
  });
  assert.equal(spawned, true);
  assert.equal(calls[0].fingerprint, fingerprint);
});

test("trusted controller drives one isolated OpenCode session through Docker exec without a published port", async () => {
  const requests = [];
  const execute = async (_container, request) => {
    requests.push(request);
    if (request.operation === "event.subscribe") return { subscriptionID: "events-1" };
    if (request.operation === "event.next") return { done: false, value: { payload: { type: "session.idle", properties: { sessionID: "session-1" } } } };
    if (request.operation === "session.create") return { data: { id: "session-1" } };
    return { data: true };
  };
  const controller = createIsolatedOpenCodeController({
    container: "ambig-agent-attempt-123",
    directory: "/workspace",
    execute,
  });

  assert.deepEqual(await controller.client.question.list({ directory: "/workspace" }), { data: true });
  assert.deepEqual(await controller.client.session.create({ directory: "/workspace", title: "evaluation" }), { data: { id: "session-1" } });
  assert.deepEqual(await controller.events.next(), { done: false, value: { payload: { type: "session.idle", properties: { sessionID: "session-1" } } } });
  await controller.close();

  assert.deepEqual(requests, [
    { operation: "event.subscribe", parameters: { directory: "/workspace" } },
    { operation: "question.list", parameters: { directory: "/workspace" } },
    { operation: "session.create", parameters: { directory: "/workspace", title: "evaluation" } },
    { operation: "event.next", subscriptionID: "events-1" },
    { operation: "event.close", subscriptionID: "events-1" },
  ]);
});

test("concurrent first controller requests share one process and its event subscription", async (t) => {
  const root = await fixture(t);
  const bin = path.join(root, "bin");
  const spawnLog = path.join(root, "controller-spawns.log");
  await mkdir(bin);
  const docker = path.join(bin, "docker");
  await writeFile(docker, `#!/usr/bin/env node
import fs from "node:fs";
import readline from "node:readline";
fs.appendFileSync(process.env.AMBIG_CONTROLLER_SPAWN_LOG, "spawn\\n");
const subscriptions = new Set();
const input = readline.createInterface({ input: process.stdin });
const reply = (id, result) => process.stdout.write(JSON.stringify({ id, result }) + "\\n");
input.on("line", (line) => {
  const { id, request } = JSON.parse(line);
  if (request.operation === "event.subscribe") {
    subscriptions.add("events-1");
    reply(id, { subscriptionID: "events-1" });
  } else if (request.operation === "event.next") {
    if (!subscriptions.has(request.subscriptionID)) reply(id, { error: { message: "unknown event subscription" } });
    else reply(id, { done: false, value: { payload: { type: "session.idle" } } });
  } else if (request.operation === "event.close") {
    subscriptions.delete(request.subscriptionID);
    reply(id, null);
    setImmediate(() => process.exit(0));
  } else {
    reply(id, { data: true });
  }
});
setTimeout(() => process.exit(0), 500);
`);
  await chmod(docker, 0o755);
  const previousPath = process.env.PATH;
  const previousLog = process.env.AMBIG_CONTROLLER_SPAWN_LOG;
  process.env.PATH = `${bin}${path.delimiter}${previousPath ?? ""}`;
  process.env.AMBIG_CONTROLLER_SPAWN_LOG = spawnLog;
  t.after(() => {
    if (previousPath === undefined) delete process.env.PATH;
    else process.env.PATH = previousPath;
    if (previousLog === undefined) delete process.env.AMBIG_CONTROLLER_SPAWN_LOG;
    else process.env.AMBIG_CONTROLLER_SPAWN_LOG = previousLog;
  });

  const controller = createIsolatedOpenCodeController({
    container: "ambig-controller-single-flight-test",
    execute: executeIsolatedOpenCodeRequest,
  });
  assert.deepEqual(await controller.client.question.list({ directory: "/workspace" }), { data: true });

  assert.equal((await readFile(spawnLog, "utf8")).trim().split("\n").length, 1);
  assert.deepEqual(await controller.events.next(), {
    done: false,
    value: { payload: { type: "session.idle" } },
  });
  await controller.close();
});
