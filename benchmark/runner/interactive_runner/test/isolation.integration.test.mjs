import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { chmod, mkdtemp, mkdir, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import {
  createIsolatedOpenCodeController,
  createIsolationPolicy,
  deployIsolatedOpenCodeController,
  executeIsolatedOpenCodeRequest,
  exportIsolationWorkspace,
  prepareIsolationVolumes,
  runIsolationProbe,
} from "../isolation.mjs";
import { createRunFingerprint } from "../package.mjs";
import { executeRunsCheck } from "../smoke_checks.mjs";
import { createAttemptRecorder } from "../recording.mjs";

const IMAGE = process.env.AMBIG_DS_ISOLATION_TEST_IMAGE
  ?? "node:24-alpine@sha256:ebfe2f90462722a7a4de65e91990e97fe0d401c70e0e762c5b53302f905ec1c1";

function dockerUnavailableReason() {
  if (process.env.AMBIG_DS_RUN_DOCKER_TESTS !== "1") return "Set AMBIG_DS_RUN_DOCKER_TESTS=1 to run Docker integration tests";
  const result = spawnSync("docker", ["info", "--format", "{{.ServerVersion}}"], { encoding: "utf8" });
  if (result.status === 0) return null;
  return `Docker daemon genuinely unavailable: ${(result.stderr || result.error?.message || "docker info failed").trim()}`;
}

test("0600 runtime input is readable but not writable by the actual agent UID", async (t) => {
  const unavailable = dockerUnavailableReason();
  if (unavailable) return t.skip(unavailable);

  const root = await mkdtemp(path.join(tmpdir(), "ambig-runtime-permissions-"));
  const suffix = path.basename(root).toLowerCase();
  const workspace = path.join(root, "workspace");
  const runtimeDirectory = path.join(root, "runtime");
  const privateDirectory = path.join(root, "private");
  const runtimeFile = path.join(runtimeDirectory, "model.txt");
  await Promise.all([mkdir(workspace), mkdir(runtimeDirectory), mkdir(privateDirectory)]);
  await writeFile(runtimeFile, "restricted host input\n");
  await chmod(runtimeFile, 0o600);

  const policy = createIsolationPolicy({
    image: IMAGE,
    workspace,
    runtimeDirectory,
    privateDirectory,
    workspaceVolume: `ambig-permissions-ws-${suffix}`,
    runtimeVolume: `ambig-permissions-runtime-${suffix}`,
    requiredReads: ["/runtime/model.txt"],
  });
  t.after(async () => {
    spawnSync("docker", ["volume", "rm", "-f", policy.workspaceVolume, policy.runtimeVolume]);
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });

  await prepareIsolationVolumes({ policy });
  const report = await runIsolationProbe({ policy, fingerprint: { sha256: "runtime-permissions-regression" } });

  assert.deepEqual(report.checks.find((check) => check.name === "required read /runtime/model.txt"), {
    name: "required read /runtime/model.txt",
    ok: true,
  });
  assert.deepEqual(report.checks.find((check) => check.name === "runtime write denied"), {
    name: "runtime write denied",
    ok: true,
  });
  assert.deepEqual(report.checks.find((check) => check.name === "non-root uid"), {
    name: "non-root uid",
    ok: true,
    detail: "65532",
  });
});

test("private host workspace directories can be seeded while the agent remains unprivileged", async (t) => {
  const unavailable = dockerUnavailableReason();
  if (unavailable) return t.skip(unavailable);
  const root = await mkdtemp(path.join(tmpdir(), "ambig-private-workspace-"));
  const workspace = path.join(root, "workspace");
  const runtimeDirectory = path.join(root, "runtime");
  const privateDirectory = path.join(root, "private");
  await Promise.all([mkdir(workspace, { mode: 0o700 }), mkdir(runtimeDirectory), mkdir(privateDirectory)]);
  await mkdir(path.join(workspace, "data"), { mode: 0o700 });
  await writeFile(path.join(workspace, "data", "public.txt"), "public task data\n", { mode: 0o600 });
  const suffix = path.basename(root).toLowerCase();
  const policy = createIsolationPolicy({
    image: IMAGE, workspace, runtimeDirectory, privateDirectory,
    workspaceVolume: `ambig-private-ws-${suffix}`,
    runtimeVolume: `ambig-private-runtime-${suffix}`,
    requiredReads: ["/workspace/data/public.txt"],
  });
  t.after(async () => {
    spawnSync("docker", ["volume", "rm", "-f", policy.workspaceVolume, policy.runtimeVolume]);
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  await prepareIsolationVolumes({ policy });
  const report = await runIsolationProbe({ policy, fingerprint: { sha256: "private-workspace-regression" } });
  assert.equal(report.ok, true, JSON.stringify(report.checks.filter((check) => !check.ok)));
});

test("actual agent boundary permits intended assets and blocks host, control, sibling, cache, and network access", async (t) => {
  const unavailable = dockerUnavailableReason();
  if (unavailable) return t.skip(unavailable);

  const root = await mkdtemp(path.join(tmpdir(), "ambig-isolation-integration-"));
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  const workspace = path.join(root, "workspace");
  const runtimeDirectory = path.join(root, "runtime");
  const privateDirectory = path.join(root, "private");
  await Promise.all([mkdir(workspace), mkdir(runtimeDirectory), mkdir(privateDirectory)]);
  await writeFile(path.join(workspace, "task.md"), "task input\n");
  await writeFile(path.join(runtimeDirectory, "model.txt"), "documented model asset\n");
  const forbidden = [
    path.join(root, "host-home", "secret.txt"),
    path.join(root, "repository-root", "README.md"),
    path.join(root, "benchmark-references", "answer.txt"),
    path.join(root, "control-metadata", "manifest.json"),
    path.join(root, "other-condition", "prompt.md"),
    path.join(root, "prior-runs", "result.json"),
    path.join(root, "personal-cache", "token"),
  ];
  for (const file of forbidden) {
    await mkdir(path.dirname(file), { recursive: true });
    await writeFile(file, "forbidden\n");
  }

  const policy = createIsolationPolicy({
    image: IMAGE,
    workspace,
    runtimeDirectory,
    privateDirectory,
    workspaceVolume: `ambig-ws-${path.basename(root).toLowerCase()}`,
    runtimeVolume: `ambig-runtime-${path.basename(root).toLowerCase()}`,
    requiredReads: ["/workspace/task.md", "/runtime/model.txt"],
    dependencyChecks: [
      { kind: "node-builtin", name: "node:fs" },
      { kind: "executable", path: "/usr/local/bin/node", args: ["--version"] },
    ],
    forbiddenPaths: [...forbidden, "/Users", "/host_mnt", "/run/host", "/home/agent/.cache"],
  });
  await prepareIsolationVolumes({ policy });
  await assert.rejects(prepareIsolationVolumes({ policy }), /already exists.*unique/i);
  t.after(async () => {
    spawnSync("docker", ["volume", "rm", "-f", policy.workspaceVolume, policy.runtimeVolume]);
  });
  const report = await runIsolationProbe({ policy, fingerprint: { sha256: "integration-fingerprint" } });

  assert.equal(report.ok, true, JSON.stringify(report, null, 2));
  assert.equal(report.checks.find((check) => check.name === "required read /workspace/task.md").ok, true);
  assert.equal(report.checks.find((check) => check.name === "required read /runtime/model.txt").ok, true);
  assert.equal(report.checks.find((check) => check.name === "workspace write").ok, true);
  assert.equal(report.checks.find((check) => check.name === "runtime write denied").ok, true);
  assert.equal(report.checks.find((check) => check.name === "dependency node:fs").ok, true);
  assert.equal(report.checks.find((check) => check.name === "dependency /usr/local/bin/node").ok, true);
  assert.equal(report.checks.find((check) => check.name === "non-root uid").ok, true);
  assert.equal(report.checks.find((check) => check.name === "read-only root").ok, true);
  assert.equal(report.checks.find((check) => check.name === "capabilities dropped").ok, true);
  assert.equal(report.checks.find((check) => check.name === "no new privileges").ok, true);
  assert.equal(report.checks.find((check) => check.name === "network denied").ok, true);
  await exportIsolationWorkspace({ policy });
  assert.equal(await readFile(path.join(workspace, ".isolation-write-probe"), "utf8"), "ok\n");
});

test("actual pre-smoke process requires the package fingerprint gate and records exported artifacts", async (t) => {
  const unavailable = dockerUnavailableReason();
  if (unavailable) return t.skip(unavailable);

  const root = await mkdtemp(path.join(tmpdir(), "ambig-pre-smoke-integration-"));
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  const packageRoot = path.join(root, "package");
  const workspace = path.join(root, "workspace");
  const runtimeDirectory = path.join(root, "runtime");
  const privateDirectory = path.join(root, "private");
  await Promise.all([mkdir(packageRoot), mkdir(workspace), mkdir(runtimeDirectory), mkdir(privateDirectory)]);
  await writeFile(path.join(packageRoot, "task.md"), "package task\n");
  await writeFile(path.join(workspace, "task.md"), "workspace task\n");
  await writeFile(path.join(runtimeDirectory, "model.txt"), "runtime asset\n");
  const suffix = path.basename(root).toLowerCase();
  const policy = createIsolationPolicy({
    image: IMAGE,
    workspace,
    runtimeDirectory,
    privateDirectory,
    workspaceVolume: `ambig-ws-${suffix}`,
    runtimeVolume: `ambig-runtime-${suffix}`,
    requiredReads: ["/workspace/task.md", "/runtime/model.txt"],
    dependencyChecks: [{ kind: "node-builtin", name: "node:fs" }],
    forbiddenPaths: [path.join(root, "private-control"), "/Users", "/host_mnt", "/run/host"],
  });
  await prepareIsolationVolumes({ policy });
  t.after(() => spawnSync("docker", ["volume", "rm", "-f", policy.workspaceVolume, policy.runtimeVolume]));
  const fingerprint = await createRunFingerprint({
    taskID: "integration-task",
    packageRoot,
    model: { providerID: "offline", modelID: "scripted" },
    agentImage: IMAGE,
    opencodeVersion: "1.14.41",
    taskVariant: "Ambiguous",
    instructionCondition: "Ordinary",
    taskPrompt: "task",
    wrapper: "wrapper",
    settings: { executionLimitMs: 10_000, interactionLimit: 2, answererModel: "scripted" },
  });
  const recorder = await createAttemptRecorder({ privateDirectory, workspace });
  const program = "import fs from 'node:fs'; fs.writeFileSync('/workspace/_submission.csv', 'id,prediction\\n1,0.4\\n'); fs.writeFileSync('/workspace/model.py', 'prediction = 0.4\\n');";

  const outcome = await executeRunsCheck({
    policy,
    fingerprint,
    recorder,
    command: ["node", "--input-type=module", "--eval", program],
    timeoutMs: 10_000,
    artifact: {
      submissionPath: "_submission.csv",
      implementationPaths: ["model.py"],
      validation: { valid: true, error: null },
    },
  });

  assert.equal(outcome.execution.status, "completed");
  assert.equal(outcome.artifact.submission.exists, true);
  assert.equal(await readFile(path.join(privateDirectory, "artifacts", "_submission.csv"), "utf8"), "id,prediction\n1,0.4\n");
  const probe = JSON.parse(await readFile(path.join(privateDirectory, "isolation-probe.json"), "utf8"));
  assert.equal(probe.binding.fingerprintSha256, fingerprint.sha256);
});

test("actual trusted controller uses Docker exec while OpenCode has no host or public network path", async (t) => {
  const unavailable = dockerUnavailableReason();
  if (unavailable) return t.skip(unavailable);

  const image = spawnSync("docker", ["image", "inspect", "ambig-rq2-agent:1.14.41", "--format", "{{index .RepoDigests 0}}"], { encoding: "utf8" });
  if (image.status !== 0) return t.skip("pinned Runner agent image is unavailable");
  const root = await mkdtemp(path.join(tmpdir(), "ambig-controller-integration-"));
  const suffix = path.basename(root).toLowerCase();
  const network = `ambig-controller-${suffix}`;
  const agentContainer = `ambig-agent-${suffix}`;
  const controllerContainer = `ambig-controller-${suffix}`;
  const workspaceVolume = `ambig-controller-ws-${suffix}`;
  const runtimeVolume = `ambig-controller-runtime-${suffix}`;
  t.after(async () => {
    spawnSync("docker", ["rm", "-f", controllerContainer, agentContainer]);
    spawnSync("docker", ["network", "rm", network]);
    spawnSync("docker", ["volume", "rm", "-f", workspaceVolume, runtimeVolume]);
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  const workspace = path.join(root, "workspace");
  const runtimeDirectory = path.join(root, "runtime");
  const privateDirectory = path.join(root, "private");
  await Promise.all([mkdir(workspace), mkdir(runtimeDirectory), mkdir(privateDirectory)]);
  await writeFile(path.join(workspace, "opencode.json"), "{}\n");
  const policy = createIsolationPolicy({
    image: image.stdout.trim(),
    workspace,
    runtimeDirectory,
    privateDirectory,
    workspaceVolume,
    runtimeVolume,
    network: { mode: "restricted-proxy", internalNetwork: network, proxyContainer: "ambig-unused-proxy", policySha256: "a".repeat(64) },
  });
  await prepareIsolationVolumes({ policy });
  spawnSync("docker", ["network", "create", "--internal", network]);
  await deployIsolatedOpenCodeController({ policy, agentContainer, controllerContainer });

  const [agentInspect, controllerInspect] = JSON.parse(spawnSync("docker", ["inspect", agentContainer, controllerContainer], { encoding: "utf8" }).stdout);
  assert.deepEqual(agentInspect.NetworkSettings.Ports, {});
  assert.equal(agentInspect.HostConfig.Binds ?? null, null);
  assert.deepEqual(controllerInspect.Mounts, []);
  assert.equal(controllerInspect.HostConfig.NetworkMode, `container:${agentInspect.Id}`);
  const controller = createIsolatedOpenCodeController({ container: controllerContainer, execute: executeIsolatedOpenCodeRequest });
  const response = await controller.client.question.list({ directory: "/workspace" });
  assert.equal(Array.isArray(response.data), true, JSON.stringify(response));
  await controller.close();
  const probe = spawnSync("docker", ["exec", agentContainer, "node", "--input-type=module", "--eval", `import fs from "node:fs"; import net from "node:net";
const connect = (host, port) => new Promise((resolve) => { const socket = net.createConnection({ host, port }); const done = (reached) => { socket.destroy(); resolve(reached); }; socket.setTimeout(1000, () => done(false)); socket.once("connect", () => done(true)); socket.once("error", () => done(false)); });
console.log(JSON.stringify({ controllerSocket: fs.existsSync("/tmp/ambig-controller.sock"), direct: await connect("1.1.1.1", 443), host: await connect("host.docker.internal", 80), gateway: await connect("gateway.docker.internal", 80) }));`], { encoding: "utf8" });
  assert.deepEqual(JSON.parse(probe.stdout.trim()), { controllerSocket: false, direct: false, host: false, gateway: false });
});
