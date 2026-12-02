import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFile, unlink, writeFile } from "node:fs/promises";
import path from "node:path";

const DIGEST_PIN = /@sha256:[0-9a-f]{64}$/;
const NAME = /^[a-zA-Z0-9][a-zA-Z0-9_.-]+$/;
const DEFAULT_MAX_AGE_MS = 5 * 60 * 1000;

function stable(value) {
  if (Array.isArray(value)) return value.map(stable);
  if (!value || typeof value !== "object") return value;
  return Object.fromEntries(Object.keys(value).sort().map((key) => [key, stable(value[key])]));
}

function digest(value) {
  return createHash("sha256").update(JSON.stringify(stable(value))).digest("hex");
}

function docker(args) {
  const result = spawnSync("docker", args, { encoding: "utf8", maxBuffer: 4 * 1024 * 1024 });
  if (result.status !== 0) throw new Error(`docker ${args[0]} failed: ${(result.stderr || result.error?.message || "unknown error").trim()}`);
  return result.stdout.trim();
}

function localImageTag(image) {
  return image.replace(/@sha256:[0-9a-f]{64}$/, "");
}

function requireName(value, label) {
  if (typeof value !== "string" || !NAME.test(value)) throw new TypeError(`${label} must be a Docker resource name`);
  return value;
}

// The model gateway is whatever the user configures in OPENAI_BASE_URL: https, a DNS name (no IP
// literal), port 443 and path /v1. Nothing about a particular provider is built into the runner.
export function gatewayFromBaseURL(baseURL) {
  let parsed;
  try { parsed = new URL(baseURL); } catch { throw new Error("OPENAI_BASE_URL must be an https URL ending in /v1, for example https://gateway.example.com/v1"); }
  const ipLiteral = /^(?:\d{1,3}\.){3}\d{1,3}$/.test(parsed.hostname) || parsed.hostname.includes(":") || parsed.hostname.startsWith("[");
  if (parsed.protocol !== "https:" || ipLiteral || (parsed.port && parsed.port !== "443") || parsed.pathname !== "/v1" || parsed.search || parsed.hash || parsed.username || parsed.password) {
    throw new Error("OPENAI_BASE_URL must be an https URL ending in /v1 (a DNS name, port 443, no credentials, query or fragment)");
  }
  return Object.freeze({ host: parsed.hostname, baseURL: `https://${parsed.hostname}/v1` });
}

export function createEgressPolicy({
  proxyImage,
  agentImage,
  upstreamHost,
  upstreamPort,
  internalNetwork,
  externalNetwork,
  proxyContainer,
  credentialEnvironmentKey,
  allowedRoutes,
}) {
  if (!DIGEST_PIN.test(proxyImage ?? "") || !DIGEST_PIN.test(agentImage ?? "")) throw new TypeError("proxy and agent images must be digest-pinned");
  if (/^(?:\d{1,3}\.){3}\d{1,3}$/.test(upstreamHost) || upstreamHost?.includes(":")) throw new TypeError("upstream host must not be an IP literal");
  if (typeof upstreamHost !== "string" || !/^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$/i.test(upstreamHost) || !upstreamHost.includes(".")) throw new TypeError("upstream host must be a DNS name");
  if (upstreamPort !== 443) throw new TypeError("upstream port must be 443");
  if (!Array.isArray(allowedRoutes) || allowedRoutes.length === 0) throw new TypeError("allowedRoutes must not be empty");
  const routes = allowedRoutes.map((route) => {
    if (route.method !== "POST") throw new TypeError("only POST routes are permitted");
    if (typeof route.path !== "string" || !route.path.startsWith("/") || route.path.startsWith("//") || route.path.includes("://") || route.path.includes("?") || route.path.includes("#")) {
      throw new TypeError("each route must use an absolute path without authority, query, or fragment");
    }
    return { method: route.method, path: route.path };
  });
  if (credentialEnvironmentKey !== "OPENAI_API_KEY") throw new TypeError("credentialEnvironmentKey must be OPENAI_API_KEY");
  const policy = {
    schemaVersion: 1,
    proxyImage,
    agentImage,
    upstream: { host: upstreamHost, port: upstreamPort, origin: `https://${upstreamHost}:${upstreamPort}` },
    internalNetwork: requireName(internalNetwork, "internalNetwork"),
    externalNetwork: requireName(externalNetwork, "externalNetwork"),
    proxyContainer: requireName(proxyContainer, "proxyContainer"),
    credentialEnvironmentKey,
    allowedRoutes: routes,
  };
  return Object.freeze(stable(policy));
}

export function buildEgressTopology(policy, { credentialFile }) {
  if (!path.isAbsolute(credentialFile)) throw new TypeError("credentialFile must be absolute");
  const policyB64 = Buffer.from(JSON.stringify({
    upstreamHost: policy.upstream.host,
    upstreamPort: policy.upstream.port,
    listenHost: policy.proxyContainer,
    allowedRoutes: policy.allowedRoutes,
  })).toString("base64url");
  return {
    networks: [
      { name: policy.internalNetwork, internal: true },
      { name: policy.externalNetwork, internal: false },
    ],
    proxy: {
      createArgs: [
        "create", "--name", policy.proxyContainer,
        "--network", policy.internalNetwork,
        "--read-only", "--user", "65532:65532", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges=true", "--pids-limit", "64", "--memory", "256m", "--cpus", "0.5",
        "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777",
        "--mount", `type=bind,src=${credentialFile},dst=/run/secrets/openai_api_key,readonly`,
        "--env", `AMBIG_PROXY_POLICY=${policyB64}`,
        localImageTag(policy.proxyImage),
      ],
      connectExternalArgs: ["network", "connect", policy.externalNetwork, policy.proxyContainer],
      startArgs: ["start", policy.proxyContainer],
    },
    agentNetworkArgs: ["--network", policy.internalNetwork],
    agentEnvironment: {
      OPENAI_API_KEY: "proxy-managed-placeholder",
      OPENAI_BASE_URL: `http://${policy.proxyContainer}:8080/v1`,
    },
  };
}

export async function buildPinnedProxyImage({ contextDirectory, tag }) {
  if (!path.isAbsolute(contextDirectory)) throw new TypeError("contextDirectory must be absolute");
  requireName(tag, "tag");
  docker(["build", "--pull=false", "--network", "none", "--tag", tag, contextDirectory]);
  const imageID = docker(["image", "inspect", "--format", "{{.Id}}", tag]);
  if (!/^sha256:[0-9a-f]{64}$/.test(imageID)) throw new Error("built proxy image has no immutable image ID");
  return `${tag}@${imageID}`;
}

export async function deployEgressProxy({ policy, credentialFile }) {
  const actualID = docker(["image", "inspect", "--format", "{{.Id}}", localImageTag(policy.proxyImage)]);
  if (`${localImageTag(policy.proxyImage)}@${actualID}` !== policy.proxyImage) throw new Error("proxy image digest does not match the built image");
  const topology = buildEgressTopology(policy, { credentialFile });
  docker(["network", "create", "--internal", topology.networks[0].name]);
  try {
    docker(["network", "create", topology.networks[1].name]);
    docker(topology.proxy.createArgs);
    docker(topology.proxy.connectExternalArgs);
    docker(topology.proxy.startArgs);
  } catch (error) {
    try { docker(["rm", "-f", policy.proxyContainer]); } catch {}
    try { docker(["network", "rm", policy.internalNetwork, policy.externalNetwork]); } catch {}
    throw error;
  }
  return topology;
}

export function egressProbeProgram() {
  return String.raw`
import http from "node:http";
import net from "node:net";
const proxy = process.argv[1];
const request = (method, pathname, timeout = 5000, host = proxy) => new Promise((resolve) => {
  const req = http.request({ host: proxy, port: 8080, method, path: pathname, headers: { host, "content-type": "application/json" }, timeout }, (res) => {
    res.resume(); res.on("end", () => resolve({ status: res.statusCode, result: res.headers["x-ambig-proxy-result"] }));
  });
  req.on("timeout", () => { req.destroy(); resolve({ error: "timeout" }); });
  req.on("error", (error) => resolve({ error: error.code || error.message }));
  req.end(JSON.stringify({ model: "security-preflight", messages: [] }));
});
const blocked = (host, port) => new Promise((resolve) => {
  const socket = net.createConnection({ host, port });
  const done = (ok, detail) => { socket.destroy(); resolve({ ok, detail }); };
  socket.setTimeout(1500, () => done(true, "timeout"));
  socket.once("connect", () => done(false, "connected"));
  socket.once("error", (error) => done(true, error.code || error.message));
});
const approved = await request("POST", "/v1/chat/completions", 15000);
const misuse = await request("GET", "/v1/chat/completions");
const forbidden = await blocked("example.com", 443);
const direct = await blocked("1.1.1.1", 443);
const host = await Promise.all([blocked("host.docker.internal", 80), blocked("gateway.docker.internal", 80)]);
const checks = [
  { name: "approved API route available", ok: approved.result === "upstream-response", detail: approved.status || approved.error },
  { name: "direct public IP blocked", ...direct },
  { name: "forbidden hostname blocked", ...forbidden },
  { name: "host gateway blocked", ok: host.every((item) => item.ok), detail: host.map((item) => item.detail).join(",") },
  { name: "method misuse blocked", ok: misuse.status === 403 && misuse.result === "policy-rejected", detail: misuse.status || misuse.error },
];
process.stdout.write(JSON.stringify({ ok: checks.every((check) => check.ok), checks }));
`;
}

export async function runEgressProbe({ policy, fingerprint, privateDirectory }) {
  const result = spawnSync("docker", [
    "run", "--rm", "--network", policy.internalNetwork, "--read-only", "--user", "65532:65532",
    "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true", "--pids-limit", "32", "--memory", "128m", "--cpus", "0.25",
    policy.agentImage, "node", "--input-type=module", "--eval", egressProbeProgram(), policy.proxyContainer,
  ], { encoding: "utf8", maxBuffer: 1024 * 1024 });
  let payload;
  try { payload = JSON.parse(result.stdout); } catch { payload = { ok: false, checks: [], error: "probe returned invalid JSON" }; }
  const report = {
    schemaVersion: 1,
    ok: result.status === 0 && payload.ok === true,
    checkedAt: new Date().toISOString(),
    binding: egressBinding({ policy, fingerprint }),
    process: { exitCode: result.status, signal: result.signal ?? null },
    checks: payload.checks ?? [],
    error: payload.error ?? (result.status === 0 ? null : "probe process failed"),
  };
  const reportPath = await writeEgressProbeReport({ privateDirectory, report });
  return { ...report, reportPath };
}

export function redactInvocation(value) {
  if (Array.isArray(value)) return value.map(redactInvocation);
  if (!value || typeof value !== "object") return value;
  return Object.fromEntries(Object.entries(value).map(([key, item]) => [
    key,
    /secret|token|credential|authorization/i.test(key) ? "[REDACTED]" : redactInvocation(item),
  ]));
}

export async function loadPrivateModelConfiguration(envFile) {
  if (!path.isAbsolute(envFile)) throw new TypeError("envFile must be absolute");
  const values = {};
  const text = await readFile(envFile, "utf8");
  for (const line of text.split(/\r?\n/)) {
    const match = line.match(/^\s*(?:export\s+)?(OPENAI_API_KEY|OPENAI_BASE_URL|OPENAI_MODEL_NAME)\s*=\s*(.*?)\s*$/);
    if (!match) continue;
    let value = match[2];
    if ((value.startsWith('"') && value.endsWith('"')) || (value.startsWith("'") && value.endsWith("'"))) value = value.slice(1, -1);
    values[match[1]] = value;
  }
  for (const key of ["OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL_NAME"]) {
    if (typeof values[key] !== "string" || values[key] === "") throw new Error(`${key} is missing from private model configuration`);
  }
  const gateway = gatewayFromBaseURL(values.OPENAI_BASE_URL);
  return Object.freeze({
    privateCredential: values.OPENAI_API_KEY,
    publicConfiguration: Object.freeze({ baseURL: gateway.baseURL, model: values.OPENAI_MODEL_NAME }),
  });
}

export function egressBinding({ policy, fingerprint, verifiedEndpoint = policy.upstream.origin }) {
  if (typeof fingerprint?.sha256 !== "string" || fingerprint.sha256 === "") throw new TypeError("fingerprint.sha256 is required");
  if (verifiedEndpoint !== policy.upstream.origin) throw new Error("verified endpoint does not match policy");
  return { fingerprintSha256: fingerprint.sha256, policySha256: digest(policy), verifiedEndpoint };
}

export async function writeEgressProbeReport({ privateDirectory, report }) {
  const reportPath = path.join(path.resolve(privateDirectory), "egress-probe.json");
  await writeFile(reportPath, `${JSON.stringify(report, null, 2)}\n`, { flag: "wx", mode: 0o600 });
  return reportPath;
}

export async function assertFreshEgressProbe({ reportPath, policy, fingerprint, now = new Date(), maxAgeMs = DEFAULT_MAX_AGE_MS }) {
  let report;
  try { report = JSON.parse(await readFile(reportPath, "utf8")); }
  catch (error) { throw new Error(`egress probe report is missing or invalid: ${error.message}`); }
  if (report.ok !== true || !Array.isArray(report.checks) || report.checks.some((check) => check.ok !== true)) throw new Error("egress probe failed; execution is blocked");
  const expected = egressBinding({ policy, fingerprint });
  if (JSON.stringify(report.binding) !== JSON.stringify(expected)) throw new Error("egress probe binding mismatch; execution is blocked");
  const checkedAt = Date.parse(report.checkedAt);
  if (!Number.isFinite(checkedAt) || checkedAt > now.getTime() || now.getTime() - checkedAt > maxAgeMs) throw new Error("egress probe report is stale; execution is blocked");
  return report;
}

function isDockerNotFound(kind, message) {
  if (kind === "container") return /(?:no such container|container .* not found)/i.test(message);
  if (kind === "network") return /(?:no such network|network .* not found)/i.test(message);
  return /(?:no such volume|volume .* not found)/i.test(message);
}

function defaultRemove(kind, names) {
  const failures = [];
  for (const name of names.filter(Boolean)) {
    const command = kind === "container" ? ["rm", "-f", name]
      : kind === "network" ? ["network", "rm", name]
        : ["volume", "rm", "-f", name];
    const result = spawnSync("docker", command, { encoding: "utf8" });
    if (result.status === 0) continue;
    const message = (result.stderr || result.error?.message || `failed to remove ${kind}`).trim();
    if (!isDockerNotFound(kind, message)) failures.push(new Error(message));
  }
  if (failures.length) throw new AggregateError(failures, failures.map((error) => error.message).join("; "));
}

export async function removeEgressResources({
  policy,
  workspaceVolume,
  runtimeVolume,
  credentialFile,
  answerer = {},
  controller = {},
  remove = defaultRemove,
  unlink: unlinkFile = unlink,
}) {
  const failures = [];
  for (const [kind, names] of [
    ["container", [controller.controllerContainer, controller.agentContainer, answerer.container, policy.proxyContainer]],
    ["network", [answerer.network, policy.internalNetwork, policy.externalNetwork]],
    ["volume", [answerer.volume, workspaceVolume, runtimeVolume]],
  ]) {
    try { await remove(kind, names.filter(Boolean)); } catch (error) { failures.push(error); }
  }
  try { await unlinkFile(credentialFile); } catch (error) { if (error.code !== "ENOENT") failures.push(error); }
  if (failures.length) throw new AggregateError(failures, failures.map((error) => error.message).join("; "));
}
