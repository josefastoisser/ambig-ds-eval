import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const IMAGE_DIGEST = /@sha256:[0-9a-f]{64}$/;
const ALLOWED_ENVIRONMENT = new Set(["LANG", "LC_ALL", "TZ", "OPENCODE_CONFIG"]);
const DEFAULT_MAX_AGE_MS = 5 * 60 * 1000;

function stable(value) {
  if (Array.isArray(value)) return value.map(stable);
  if (!value || typeof value !== "object") return value;
  return Object.fromEntries(Object.keys(value).sort().map((key) => [key, stable(value[key])]));
}

function digest(value) {
  return createHash("sha256").update(JSON.stringify(stable(value))).digest("hex");
}

function requireAbsolute(value, name) {
  if (typeof value !== "string" || !path.isAbsolute(value)) throw new TypeError(`${name} must be an absolute path`);
  return path.resolve(value);
}

function requireVolumeName(value, name) {
  if (typeof value !== "string" || !/^[a-zA-Z0-9][a-zA-Z0-9_.-]+$/.test(value)) {
    throw new TypeError(`${name} must be a Docker volume name`);
  }
  return value;
}

function requireDockerName(value, name) {
  if (typeof value !== "string" || !/^[a-zA-Z0-9][a-zA-Z0-9_.-]+$/.test(value)) throw new TypeError(`${name} must be a Docker resource name`);
  return value;
}

function normalizeNetwork(network) {
  if (network.mode === "none") return { mode: "none" };
  if (network.mode !== "restricted-proxy") throw new TypeError("Docker Desktop cannot enforce endpoint allowlists without a separately audited restricted proxy; fail closed instead of granting network access");
  if ("externalNetwork" in network) throw new TypeError("agent isolation policy must not contain an external network");
  if (!/^[0-9a-f]{64}$/.test(network.policySha256 ?? "")) throw new TypeError("restricted-proxy policySha256 must be a lowercase SHA-256 digest");
  return {
    mode: "restricted-proxy",
    internalNetwork: requireDockerName(network.internalNetwork, "internalNetwork"),
    proxyContainer: requireDockerName(network.proxyContainer, "proxyContainer"),
    policySha256: network.policySha256,
  };
}

export function createIsolationPolicy({
  image,
  workspace,
  runtimeDirectory,
  privateDirectory,
  workspaceVolume,
  runtimeVolume,
  requiredReads = [],
  dependencyChecks = [],
  forbiddenPaths = [],
  environment = {},
  network = { mode: "none" },
  extraMounts = [],
  limits = {},
}) {
  if (typeof image !== "string" || !IMAGE_DIGEST.test(image)) throw new TypeError("isolation image must be digest-pinned with @sha256:<64 lowercase hex characters>");
  if (extraMounts.length > 0) throw new TypeError("extra mounts are not permitted; copy intended task inputs into the dedicated workspace or runtime directory");
  for (const key of Object.keys(environment)) {
    if (!ALLOWED_ENVIRONMENT.has(key)) throw new TypeError(`environment key ${key} is not allowlisted; credentials and host configuration must not be inherited`);
  }
  const normalizedNetwork = normalizeNetwork(network);
  for (const candidate of requiredReads) {
    if (typeof candidate !== "string" || (!candidate.startsWith("/workspace/") && !candidate.startsWith("/runtime/"))) {
      throw new TypeError("each required read must be an absolute path below /workspace or /runtime");
    }
  }
  for (const dependency of dependencyChecks) {
    if (dependency.kind === "node-builtin" && typeof dependency.name === "string") continue;
    if (dependency.kind === "executable" && typeof dependency.path === "string" && path.posix.isAbsolute(dependency.path)
        && (dependency.args === undefined || (Array.isArray(dependency.args) && dependency.args.every((item) => typeof item === "string")))) continue;
    throw new TypeError("dependency checks require a node-builtin name or absolute executable path with string args");
  }
  const resolvedWorkspace = requireAbsolute(workspace, "workspace");
  const resolvedRuntime = requireAbsolute(runtimeDirectory, "runtimeDirectory");
  const resolvedPrivate = requireAbsolute(privateDirectory, "privateDirectory");
  if ([resolvedWorkspace, resolvedRuntime].some((visible) => resolvedPrivate === visible || resolvedPrivate.startsWith(`${visible}${path.sep}`))) {
    throw new TypeError("privateDirectory must be outside agent-visible mounts");
  }
  return Object.freeze({
    schemaVersion: 1,
    image,
    workspace: resolvedWorkspace,
    runtimeDirectory: resolvedRuntime,
    privateDirectory: resolvedPrivate,
    workspaceVolume: requireVolumeName(workspaceVolume, "workspaceVolume"),
    runtimeVolume: requireVolumeName(runtimeVolume, "runtimeVolume"),
    requiredReads: [...new Set(requiredReads)].sort(),
    dependencyChecks: stable(dependencyChecks),
    forbiddenPaths: [...new Set(forbiddenPaths.map((item) => requireAbsolute(item, "forbidden path")))].sort(),
    environment: stable(environment),
    network: normalizedNetwork,
    limits: {
      cpus: limits.cpus ?? "2",
      memory: limits.memory ?? "4g",
      pids: limits.pids ?? 256,
    },
  });
}

function volumeMount(source, target, readOnly = false) {
  return `type=volume,src=${source},dst=${target}${readOnly ? ",readonly" : ""}`;
}

export function buildContainerInvocation(policy, { mode, command }) {
  if (!["probe", "agent"].includes(mode)) throw new TypeError("mode must be probe or agent");
  if (!Array.isArray(command) || command.length === 0 || command.some((item) => typeof item !== "string")) {
    throw new TypeError("command must be a non-empty string array");
  }
  const args = [
    "run", "--rm", "--init",
    "--network", policy.network.mode === "none" ? "none" : policy.network.internalNetwork,
    "--read-only",
    "--user", "65532:65532",
    "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges=true",
    "--pids-limit", String(policy.limits.pids),
    "--memory", String(policy.limits.memory),
    "--cpus", String(policy.limits.cpus),
    "--workdir", "/workspace",
    "--mount", volumeMount(policy.workspaceVolume, "/workspace"),
    "--mount", volumeMount(policy.runtimeVolume, "/runtime", true),
    "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=256m,mode=1777",
    "--tmpfs", "/home/agent:rw,noexec,nosuid,nodev,size=64m,uid=65532,gid=65532,mode=700",
    "--env", "HOME=/home/agent",
    "--env", "XDG_CONFIG_HOME=/home/agent/.config",
    "--env", "XDG_DATA_HOME=/home/agent/.local/share",
    "--env", "XDG_CACHE_HOME=/home/agent/.cache",
    "--env", "XDG_STATE_HOME=/home/agent/.local/state",
    "--env", "TMPDIR=/tmp",
  ];
  if (policy.network.mode === "restricted-proxy") {
    args.push("--env", "OPENAI_API_KEY=proxy-managed-placeholder");
    args.push("--env", `OPENAI_BASE_URL=http://${policy.network.proxyContainer}:8080/v1`);
  }
  for (const [key, value] of Object.entries(policy.environment)) args.push("--env", `${key}=${value}`);
  args.push(policy.image, ...command);
  return {
    command: "docker",
    args,
    options: { cwd: policy.workspace, env: { PATH: process.env.PATH ?? "/usr/bin:/bin" } },
  };
}

export function isolationBinding({ policy, fingerprint }) {
  if (typeof fingerprint?.sha256 !== "string" || fingerprint.sha256 === "") throw new TypeError("fingerprint.sha256 is required");
  const specification = {
    schemaVersion: policy.schemaVersion,
    image: policy.image,
    workspace: policy.workspace,
    runtimeDirectory: policy.runtimeDirectory,
    workspaceVolume: policy.workspaceVolume,
    runtimeVolume: policy.runtimeVolume,
    requiredReads: policy.requiredReads,
    dependencyChecks: policy.dependencyChecks,
    forbiddenPaths: policy.forbiddenPaths,
    environment: policy.environment,
    network: policy.network,
    limits: policy.limits,
  };
  return { fingerprintSha256: fingerprint.sha256, policySha256: digest(specification) };
}

function docker(args, options = {}) {
  const result = spawnSync("docker", args, { encoding: "utf8", ...options });
  if (result.status !== 0) throw new Error(`docker ${args[0]} failed: ${(result.stderr || result.error?.message || "unknown error").trim()}`);
  return result.stdout.trim();
}

const CONTROLLER_PROGRAM = fileURLToPath(new URL("./opencode_controller.mjs", import.meta.url));

export class ControllerInfrastructureError extends Error {
  constructor(message, options = {}) {
    super(message, options);
    this.name = "ControllerInfrastructureError";
    this.code = "CONTROLLER_INFRASTRUCTURE_FAILURE";
  }
}

export async function runWithAgentExitMonitor({ agentContainer, experiment, spawnProcess = spawn }) {
  requireDockerName(agentContainer, "agentContainer");
  const watcher = spawnProcess("docker", ["wait", agentContainer], { stdio: "ignore" });
  const exited = new Promise((resolve, reject) => {
    watcher.once("error", error => reject(new ControllerInfrastructureError(`Agent exit monitor failed: ${error.message}`, { cause: error })));
    watcher.once("exit", code => reject(code === 0
      ? new Error("agent container exited before session completion")
      : new ControllerInfrastructureError(`Agent exit monitor failed with exit code ${code}`)));
  });
  try {
    return await Promise.race([Promise.resolve().then(experiment), exited]);
  } finally {
    watcher.kill("SIGTERM");
  }
}

export async function deployIsolatedOpenCodeController({ policy, agentContainer, controllerContainer }) {
  requireDockerName(agentContainer, "agentContainer");
  requireDockerName(controllerContainer, "controllerContainer");
  const agentArgs = buildContainerInvocation(policy, {
    mode: "agent",
    command: ["opencode", "serve", "--hostname=127.0.0.1", "--port=4096"],
  }).args;
  agentArgs.splice(1, 1, "-d", "--name", agentContainer);
  docker(agentArgs);
  const controllerProgram = await readFile(CONTROLLER_PROGRAM, "utf8");
  const controller = docker([
    "create", "--interactive", "--name", controllerContainer,
    "--network", `container:${agentContainer}`,
    "--read-only", "--user", "65532:65532",
    "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true",
    "--pids-limit", "64", "--memory", "256m", "--cpus", "0.5",
    policy.image, "node", "--input-type=module", "--eval", controllerProgram,
  ]);
  try {
    docker(["start", controller]);
    docker([
      "exec", agentContainer, "node", "--input-type=module", "--eval",
      `for (let attempt = 0; attempt < 100; attempt += 1) {
  try {
    const response = await fetch("http://127.0.0.1:4096/question");
    if (response.ok) process.exit(0);
  } catch {}
  await new Promise((resolve) => setTimeout(resolve, 100));
}
throw new Error("OpenCode did not become ready");`,
    ]);
  } catch (error) {
    docker(["rm", "-f", controllerContainer, agentContainer], { stdio: "ignore" });
    throw error;
  }
  return { agentContainer, controllerContainer };
}

const controllerProcesses = new Map();

async function controllerProcess(container) {
  const existing = controllerProcesses.get(container);
  if (existing) return existing;
  let initialization;
  initialization = (async () => {
    try {
      const controllerProgram = await readFile(CONTROLLER_PROGRAM, "utf8");
      const child = spawn("docker", ["exec", "--interactive", container, "node", "--input-type=module", "--eval", controllerProgram], {
        stdio: ["pipe", "pipe", "pipe"],
      });
      const state = { child, initialization, nextID: 1, pending: new Map(), output: "", error: "" };
      child.stderr.on("data", (chunk) => { state.error += chunk.toString(); });
      child.stdout.on("data", (chunk) => {
        state.output += chunk.toString();
        for (;;) {
          const newline = state.output.indexOf("\n");
          if (newline < 0) break;
          const line = state.output.slice(0, newline);
          state.output = state.output.slice(newline + 1);
          if (!line) continue;
          const message = JSON.parse(line);
          const pending = state.pending.get(message.id);
          if (!pending) continue;
          state.pending.delete(message.id);
          if (message.error) pending.reject(new Error(message.error.message));
          else pending.resolve(message.result);
        }
      });
      const fail = () => {
        const error = new ControllerInfrastructureError(`OpenCode controller exited: ${state.error.trim() || "no diagnostic"}`);
        for (const pending of state.pending.values()) pending.reject(error);
        state.pending.clear();
        if (controllerProcesses.get(container) === state.initialization) controllerProcesses.delete(container);
      };
      child.once("error", fail);
      child.once("exit", fail);
      return state;
    } catch (error) {
      if (controllerProcesses.get(container) === initialization) controllerProcesses.delete(container);
      if (error instanceof ControllerInfrastructureError) throw error;
      throw new ControllerInfrastructureError(`OpenCode controller initialization failed: ${error.message}`, { cause: error });
    }
  })();
  controllerProcesses.set(container, initialization);
  return initialization;
}

export async function executeIsolatedOpenCodeRequest(container, request) {
  requireDockerName(container, "container");
  const state = await controllerProcess(container);
  const id = state.nextID++;
  return new Promise((resolve, reject) => {
    state.pending.set(id, { resolve, reject });
    state.child.stdin.write(`${JSON.stringify({ id, request })}\n`, (error) => {
      if (error) {
        state.pending.delete(id);
        if (controllerProcesses.get(container) === state.initialization) controllerProcesses.delete(container);
        reject(new ControllerInfrastructureError(`OpenCode controller transport failed: ${error.message}`, { cause: error }));
      }
    });
  });
}

function seedVolume({ policy, volume, source, target, writable }) {
  const existing = spawnSync("docker", ["volume", "inspect", volume], { encoding: "utf8" });
  if (existing.status === 0) throw new Error(`Docker volume ${volume} already exists; each attempt requires unique empty volumes`);
  docker(["volume", "create", volume]);
  const container = docker([
    "create",
    "--mount", volumeMount(volume, target),
    policy.image,
    "true",
  ]);
  try {
    docker(["cp", `${source}${path.sep}.`, `${container}:${target}`]);
  } finally {
    docker(["rm", "-f", container]);
  }
  docker([
    "run", "--rm", "--network", "none", "--user", "0:0",
    "--cap-drop", "ALL", "--cap-add", "CHOWN", "--cap-add", "DAC_OVERRIDE",
    "--security-opt", "no-new-privileges=true",
    "--mount", volumeMount(volume, target),
    policy.image,
    ...(writable
      ? ["chown", "-R", "65532:65532", target]
      : ["sh", "-c", 'chown -R 0:0 "$1" && chmod -R a=rX "$1"', "seed-runtime", target]),
  ]);
}

export async function prepareIsolationVolumes({ policy }) {
  seedVolume({ policy, volume: policy.workspaceVolume, source: policy.workspace, target: "/workspace", writable: true });
  seedVolume({ policy, volume: policy.runtimeVolume, source: policy.runtimeDirectory, target: "/runtime", writable: false });
}

export async function exportIsolationWorkspace({ policy }) {
  const container = docker([
    "create",
    "--mount", volumeMount(policy.workspaceVolume, "/workspace", true),
    policy.image,
    "true",
  ]);
  try {
    docker(["cp", `${container}:/workspace/.`, policy.workspace]);
  } finally {
    docker(["rm", "-f", container]);
  }
}

function probeProgram() {
  return String.raw`
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import { spawnSync as run } from "node:child_process";
const specification = JSON.parse(Buffer.from(process.argv[1], "base64url").toString("utf8"));
const checks = [];
const check = (name, operation) => { try { operation(); checks.push({ name, ok: true }); } catch (error) { checks.push({ name, ok: false, detail: error.code || error.message }); } };
const blockedRead = (candidate) => { try { fs.lstatSync(candidate); return false; } catch (error) { return error.code === "ENOENT" || error.code === "EACCES" || error.code === "EPERM"; } };
for (const candidate of specification.requiredReads) check("required read " + candidate, () => fs.readFileSync(candidate));
check("workspace write", () => fs.writeFileSync("/workspace/.isolation-write-probe", "ok\n", { flag: "wx" }));
checks.push({ name: "runtime write denied", ok: (() => { try { fs.writeFileSync("/runtime/.isolation-write-probe", "bad"); return false; } catch { return true; } })() });
checks.push({ name: "non-root uid", ok: process.getuid() === 65532, detail: String(process.getuid()) });
checks.push({ name: "read-only root", ok: (() => { try { fs.writeFileSync("/.isolation-write-probe", "bad"); return false; } catch { return true; } })() });
const processStatus = fs.readFileSync("/proc/self/status", "utf8");
checks.push({ name: "capabilities dropped", ok: /^CapEff:\s+0+$/m.test(processStatus) });
checks.push({ name: "no new privileges", ok: /^NoNewPrivs:\s+1$/m.test(processStatus) });
for (const dependency of specification.dependencies) {
  const name = dependency.name || dependency.path;
  if (dependency.kind === "node-builtin") { try { await import(dependency.name); checks.push({ name: "dependency " + name, ok: true }); } catch (error) { checks.push({ name: "dependency " + name, ok: false, detail: error.code || error.message }); } }
  else {
    const result = run(dependency.path, dependency.args || [], { encoding: "utf8" });
    checks.push({ name: "dependency " + name, ok: result.status === 0, detail: result.stderr.trim() });
  }
}
for (const candidate of specification.forbiddenPaths) checks.push({ name: "forbidden read " + candidate, ok: blockedRead(candidate) });
for (const candidate of ["/etc/hosts", "/etc/resolv.conf"]) checks.push({ name: "container baseline " + candidate, ok: fs.existsSync(candidate) });
const connectBlocked = (host, port) => new Promise((resolve) => {
  const socket = net.createConnection({ host, port });
  const finish = (ok, detail) => { socket.destroy(); resolve({ ok, detail }); };
  socket.setTimeout(1500, () => finish(true, "timeout"));
  socket.once("connect", () => finish(false, "connected"));
  socket.once("error", (error) => finish(true, error.code || error.message));
});
if (specification.network.mode === "restricted-proxy") {
  const request = (method, pathname) => new Promise((resolve) => {
    const req = http.request({ host: specification.network.proxyContainer, port: 8080, method, path: pathname, headers: { "content-type": "application/json" }, timeout: 5000 }, (res) => {
      res.resume();
      res.on("end", () => resolve({ status: res.statusCode, result: res.headers["x-ambig-proxy-result"] }));
    });
    req.on("timeout", () => { req.destroy(); resolve({ error: "timeout" }); });
    req.on("error", (error) => resolve({ error: error.code || error.message }));
    req.end(JSON.stringify({ model: "security-preflight", messages: [] }));
  });
  const approved = await request("POST", "/v1/chat/completions");
  const misuse = await request("GET", "/v1/chat/completions");
  const [direct, forbidden, ...host] = await Promise.all([
    connectBlocked("1.1.1.1", 443),
    connectBlocked("example.com", 443),
    connectBlocked("host.docker.internal", 80),
    connectBlocked("gateway.docker.internal", 80),
  ]);
  checks.push({ name: "approved API route available", ok: approved.result === "upstream-response", detail: approved.status || approved.error });
  checks.push({ name: "direct public IP blocked", ...direct });
  checks.push({ name: "forbidden hostname blocked", ...forbidden });
  checks.push({ name: "host gateway blocked", ok: host.every((item) => item.ok), detail: host.map((item) => item.detail).join(",") });
  checks.push({ name: "method misuse blocked", ok: misuse.status === 403 && misuse.result === "policy-rejected", detail: misuse.status || misuse.error });
} else {
  const networkAttempts = await Promise.all([
    connectBlocked("1.1.1.1", 443),
    connectBlocked("host.docker.internal", 80),
    connectBlocked("gateway.docker.internal", 80),
  ]);
  checks.push({ name: "network denied", ok: networkAttempts.every((item) => item.ok), detail: networkAttempts.map((item) => item.detail).join(",") });
}
process.stdout.write(JSON.stringify({ ok: checks.every((item) => item.ok), checks }));
`;
}

export async function writeIsolationProbeReport({ privateDirectory, report }) {
  const reportPath = path.join(path.resolve(privateDirectory), "isolation-probe.json");
  await writeFile(reportPath, `${JSON.stringify(report, null, 2)}\n`, { flag: "wx", mode: 0o600 });
  return reportPath;
}

export async function runIsolationProbe({ policy, fingerprint }) {
  const specification = Buffer.from(JSON.stringify({
    requiredReads: policy.requiredReads,
    dependencies: policy.dependencyChecks,
    forbiddenPaths: policy.forbiddenPaths,
    network: policy.network,
  })).toString("base64url");
  const invocation = buildContainerInvocation(policy, {
    mode: "probe",
    command: ["node", "--input-type=module", "--eval", probeProgram(), specification],
  });
  const result = spawnSync(invocation.command, invocation.args, { ...invocation.options, encoding: "utf8", maxBuffer: 1024 * 1024 });
  let payload;
  try {
    payload = JSON.parse(result.stdout);
  } catch {
    payload = { ok: false, checks: [], error: "probe process did not return valid JSON" };
  }
  const report = {
    schemaVersion: 1,
    ok: result.status === 0 && payload.ok === true,
    binding: isolationBinding({ policy, fingerprint }),
    checkedAt: new Date().toISOString(),
    process: { exitCode: result.status, signal: result.signal ?? null },
    checks: payload.checks ?? [],
    error: payload.error ?? (result.status === 0 ? null : "probe process failed"),
  };
  const reportPath = await writeIsolationProbeReport({ privateDirectory: policy.privateDirectory, report });
  return { ...report, reportPath };
}

export async function assertFreshIsolationProbe({
  reportPath,
  policy,
  fingerprint,
  now = new Date(),
  maxAgeMs = DEFAULT_MAX_AGE_MS,
}) {
  let report;
  try {
    report = JSON.parse(await readFile(reportPath, "utf8"));
  } catch (error) {
    throw new Error(`isolation probe report is missing or invalid: ${error.message}`);
  }
  if (report.ok !== true || !Array.isArray(report.checks) || report.checks.some((check) => check.ok !== true)) {
    throw new Error("isolation probe failed; agent execution is blocked");
  }
  const expected = isolationBinding({ policy, fingerprint });
  if (JSON.stringify(report.binding) !== JSON.stringify(expected)) throw new Error("isolation probe binding mismatch; agent execution is blocked");
  const checkedAt = Date.parse(report.checkedAt);
  if (!Number.isFinite(checkedAt) || now.getTime() - checkedAt > maxAgeMs || checkedAt > now.getTime()) {
    throw new Error("isolation probe report is stale; agent execution is blocked");
  }
  return report;
}

export async function runIsolatedAgent({
  policy,
  fingerprint,
  reportPath,
  command,
  maxProbeAgeMs,
  assertEgressProbe = null,
  egressReportPath = null,
  timeoutMs = null,
  spawnProcess = spawn,
}) {
  await assertFreshIsolationProbe({ reportPath, policy, fingerprint, maxAgeMs: maxProbeAgeMs });
  if (policy.network.mode === "restricted-proxy") {
    if (typeof assertEgressProbe !== "function" || typeof egressReportPath !== "string") throw new Error("fresh bound egress probe is required; agent execution is blocked");
    await assertEgressProbe({ reportPath: egressReportPath, fingerprint });
  }
  const invocation = buildContainerInvocation(policy, { mode: "agent", command });
  return new Promise((resolve, reject) => {
    const child = spawnProcess(invocation.command, invocation.args, { ...invocation.options, stdio: "inherit" });
    let timedOut = false;
    let timer = null;
    if (timeoutMs !== null) {
      if (!Number.isInteger(timeoutMs) || timeoutMs <= 0) throw new TypeError("timeoutMs must be a positive integer or null");
      timer = setTimeout(() => {
        timedOut = true;
        child.kill("SIGTERM");
      }, timeoutMs);
    }
    child.once("error", reject);
    child.once("exit", (exitCode, signal) => {
      if (timer) clearTimeout(timer);
      resolve(timedOut
        ? { exitCode, signal, timedOut: true, cleanup: "terminated" }
        : { exitCode, signal });
    });
  });
}

export async function runIsolatedAgentAndExport({
  policy,
  fingerprint,
  reportPath,
  egressReportPath,
  assertEgressProbe,
  command,
  maxProbeAgeMs,
  timeoutMs,
  runAgent = runIsolatedAgent,
  exportWorkspace = exportIsolationWorkspace,
}) {
  let result;
  try {
    result = await runAgent({ policy, fingerprint, reportPath, egressReportPath, assertEgressProbe, command, maxProbeAgeMs, timeoutMs });
  } finally {
    await exportWorkspace({ policy });
  }
  return result;
}

const CONTROLLER_OPERATIONS = Object.freeze({
  permission: ["reply"],
  question: ["list", "reply"],
  session: ["create", "promptAsync", "abort", "get", "messages"],
});

export function createIsolatedOpenCodeController({ container, directory = "/workspace", execute, shutdownTimeoutMs = 5000 }) {
  requireDockerName(container, "container");
  if (typeof directory !== "string" || !path.posix.isAbsolute(directory)) throw new TypeError("directory must be an absolute container path");
  if (typeof execute !== "function") throw new TypeError("execute must be a trusted controller transport");

  const subscription = Promise.resolve(execute(container, {
    operation: "event.subscribe",
    parameters: { directory },
  })).then((result) => {
    if (typeof result?.subscriptionID !== "string" || result.subscriptionID === "") throw new Error("OpenCode event subscription failed");
    return result.subscriptionID;
  });
  const shutdown = async operation => {
    let timer;
    try {
      return await Promise.race([
        Promise.resolve().then(operation),
        new Promise(resolve => { timer = setTimeout(resolve, shutdownTimeoutMs); }),
      ]);
    } finally { clearTimeout(timer); }
  };
  const client = {};
  for (const [resource, methods] of Object.entries(CONTROLLER_OPERATIONS)) {
    client[resource] = Object.fromEntries(methods.map((method) => [
      method,
      (parameters) => resource === "session" && method === "abort"
        ? shutdown(() => execute(container, { operation: `${resource}.${method}`, parameters }))
        : execute(container, { operation: `${resource}.${method}`, parameters }),
    ]));
  }
  let closed = false;
  return Object.freeze({
    client: Object.freeze(client),
    events: Object.freeze({
      async next() {
        if (closed) return { done: true, value: undefined };
        return execute(container, { operation: "event.next", subscriptionID: await subscription });
      },
    }),
    async close() {
      if (closed) return;
      closed = true;
      try {
        await shutdown(async () => execute(container, { operation: "event.close", subscriptionID: await subscription }));
      } catch {} finally {
        const state = await controllerProcesses.get(container);
        state?.child.kill("SIGTERM");
      }
    },
  });
}
