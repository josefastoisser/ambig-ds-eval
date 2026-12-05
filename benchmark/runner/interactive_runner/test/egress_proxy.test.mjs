import assert from "node:assert/strict";
import { chmod, mkdtemp, mkdir, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import {
  assertFreshEgressProbe,
  buildEgressTopology,
  createEgressPolicy,
  egressBinding,
  egressProbeProgram,
  loadPrivateModelConfiguration,
  redactInvocation,
  removeEgressResources,
  writeEgressProbeReport,
} from "../egress_proxy.mjs";
import { createProxyHandler } from "../proxy/server.mjs";

const IMAGE = "node:24-alpine@sha256:" + "a".repeat(64);

test("approved egress route allows slow upstream responses without lengthening blocked-route probes", () => {
  const program = egressProbeProgram();
  assert.match(program, /request\("POST", "\/v1\/chat\/completions", 15000\)/);
  assert.match(program, /request\("GET", "\/v1\/chat\/completions"\)/);
  assert.match(program, /socket\.setTimeout\(1500/);
});

function policy(overrides = {}) {
  return createEgressPolicy({
    proxyImage: "ambig-egress-proxy@sha256:" + "b".repeat(64),
    agentImage: IMAGE,
    upstreamHost: "gateway.example.test",
    upstreamPort: 443,
    internalNetwork: "ambig-internal-attempt-123",
    externalNetwork: "ambig-external-attempt-123",
    proxyContainer: "ambig-proxy-attempt-123",
    credentialEnvironmentKey: "OPENAI_API_KEY",
    allowedRoutes: [
      { method: "POST", path: "/v1/chat/completions" },
      { method: "POST", path: "/v1/responses" },
    ],
    ...overrides,
  });
}

function fakeResponse() {
  return {
    headers: {}, statusCode: null, body: "",
    setHeader(name, value) { this.headers[name.toLowerCase()] = value; },
    end(value = "") { this.body += value; },
  };
}

test("egress policy is digest-pinned, fixed to the approved TLS host, and rejects unsafe policy", () => {
  const value = policy();
  assert.equal(value.upstream.origin, "https://gateway.example.test:443");
  assert.throws(() => policy({ proxyImage: "ambig-egress-proxy:latest" }), /digest-pinned/i);
  assert.throws(() => policy({ upstreamHost: "1.1.1.1" }), /IP literal/i);
  assert.throws(() => policy({ upstreamHost: "not a host name" }), /upstream host must be a DNS name/i);
  assert.throws(() => policy({ upstreamPort: 80 }), /443/);
  assert.throws(() => policy({ allowedRoutes: [{ method: "GET", path: "/v1/models" }] }), /POST/);
  assert.throws(() => policy({ allowedRoutes: [{ method: "POST", path: "https://example.com/v1/chat/completions" }] }), /absolute path/i);
});

test("topology gives the agent only an internal network and gives only the proxy an external bridge", () => {
  const topology = buildEgressTopology(policy(), { credentialFile: "/private/api-key" });
  assert.deepEqual(topology.networks.map((item) => ({ name: item.name, internal: item.internal })), [
    { name: "ambig-internal-attempt-123", internal: true },
    { name: "ambig-external-attempt-123", internal: false },
  ]);
  assert.match(topology.proxy.createArgs.join(" "), /--network ambig-internal-attempt-123/);
  assert.match(topology.proxy.connectExternalArgs.join(" "), /ambig-external-attempt-123 ambig-proxy-attempt-123/);
  assert.match(topology.proxy.createArgs.join(" "), /type=bind,src=\/private\/api-key,dst=\/run\/secrets\/openai_api_key,readonly/);
  assert.doesNotMatch(topology.proxy.createArgs.join(" "), /--env-file/);
  assert.doesNotMatch(topology.proxy.createArgs.join(" "), /OPENAI_API_KEY=/);
  assert.deepEqual(topology.agentNetworkArgs, ["--network", "ambig-internal-attempt-123"]);
  assert.equal(topology.agentEnvironment.OPENAI_API_KEY, "proxy-managed-placeholder");
  assert.equal(topology.agentEnvironment.OPENAI_BASE_URL, "http://ambig-proxy-attempt-123:8080/v1");
  assert.equal(JSON.stringify(redactInvocation(topology)), JSON.stringify(topology));
});

test("proxy rejects host, absolute-form target, path, and method misuse before transport", async () => {
  let transports = 0;
  const handler = createProxyHandler({
    upstreamHost: "gateway.example.test",
    upstreamPort: 443,
    listenHost: "ambig-proxy-attempt-123",
    credential: "not-a-real-secret",
    allowedRoutes: [{ method: "POST", path: "/v1/chat/completions" }],
    transport: async () => { transports += 1; throw new Error("must not run"); },
  });
  for (const request of [
    { method: "CONNECT", url: "gateway.example.test:443", headers: { host: "ambig-proxy-attempt-123:8080" } },
    { method: "POST", url: "https://gateway.example.test/v1/chat/completions", headers: { host: "ambig-proxy-attempt-123:8080" } },
    { method: "POST", url: "/v1/chat/completions", headers: { host: "example.com" } },
    { method: "POST", url: "/v1/other", headers: { host: "ambig-proxy-attempt-123:8080" } },
    { method: "GET", url: "/v1/chat/completions", headers: { host: "ambig-proxy-attempt-123:8080" } },
  ]) {
    const response = fakeResponse();
    await handler(request, response);
    assert.equal(response.statusCode, 403);
    assert.equal(response.headers["x-ambig-proxy-result"], "policy-rejected");
  }
  assert.equal(transports, 0);
});

test("proxy strips caller credentials and injects its private credential only into approved upstream request", async () => {
  let observed;
  const handler = createProxyHandler({
    upstreamHost: "gateway.example.test",
    upstreamPort: 443,
    listenHost: "ambig-proxy-attempt-123",
    credential: "proxy-private-value",
    allowedRoutes: [{ method: "POST", path: "/v1/chat/completions" }],
    resolve: async () => [{ address: "203.0.113.10", family: 4 }],
    transport: async (request) => { observed = request; return { status: 200, headers: { "content-type": "application/json" }, body: "{}" }; },
  });
  const response = fakeResponse();
  await handler({
    method: "POST",
    url: "/v1/chat/completions",
    headers: { host: "ambig-proxy-attempt-123:8080", authorization: "Bearer caller-value", connection: "keep-alive" },
    [Symbol.asyncIterator]: async function* () { yield Buffer.from("{}"); },
  }, response);

  assert.equal(response.statusCode, 200);
  assert.equal(response.headers["x-ambig-proxy-result"], "upstream-response");
  assert.equal(observed.hostname, "gateway.example.test");
  assert.equal(observed.port, 443);
  assert.equal(observed.servername, "gateway.example.test");
  assert.equal(observed.address, "203.0.113.10");
  assert.equal(observed.headers.authorization, "Bearer proxy-private-value");
  assert.equal(observed.headers.connection, undefined);
});

test("proxy rejects DNS answers in private, loopback, link-local, multicast, and unspecified ranges", async () => {
  for (const address of ["127.0.0.1", "10.0.0.1", "172.16.0.1", "192.168.1.1", "169.254.1.1", "0.0.0.0", "::1", "fc00::1", "fe80::1"]) {
    const handler = createProxyHandler({
      upstreamHost: "gateway.example.test",
      upstreamPort: 443,
      listenHost: "ambig-proxy-attempt-123",
      credential: "proxy-private-value",
      allowedRoutes: [{ method: "POST", path: "/v1/chat/completions" }],
      resolve: async () => [{ address, family: address.includes(":") ? 6 : 4 }],
      transport: async () => { throw new Error("must not run"); },
    });
    const response = fakeResponse();
    await handler({ method: "POST", url: "/v1/chat/completions", headers: { host: "ambig-proxy-attempt-123:8080" }, [Symbol.asyncIterator]: async function* () {} }, response);
    assert.equal(response.statusCode, 502, address);
  }
});

test("egress probe is bound to endpoint and policy and stale or mismatched reports fail closed", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-egress-unit-"));
  t.after(async () => (await import("node:fs/promises")).rm(root, { recursive: true, force: true }));
  await mkdir(path.join(root, "private"));
  const value = policy();
  const fingerprint = { sha256: "fingerprint" };
  const binding = egressBinding({ policy: value, fingerprint, verifiedEndpoint: "https://gateway.example.test:443" });
  const reportPath = await writeEgressProbeReport({
    privateDirectory: path.join(root, "private"),
    report: { ok: true, checkedAt: "2026-10-01T10:00:00.000Z", binding, checks: [{ name: "direct public IP blocked", ok: true }] },
  });
  await assertFreshEgressProbe({ reportPath, policy: value, fingerprint, now: new Date("2026-10-01T10:01:00Z"), maxAgeMs: 120_000 });
  await assert.rejects(assertFreshEgressProbe({ reportPath, policy: policy({ internalNetwork: "different-network" }), fingerprint, now: new Date("2026-10-01T10:01:00Z"), maxAgeMs: 120_000 }), /binding mismatch/i);
  const report = JSON.parse(await readFile(reportPath, "utf8"));
  report.checkedAt = "2026-10-01T09:00:00Z";
  await writeFile(reportPath, JSON.stringify(report));
  await assert.rejects(assertFreshEgressProbe({ reportPath, policy: value, fingerprint, now: new Date("2026-10-01T10:01:00Z"), maxAgeMs: 120_000 }), /stale/i);
});

test("cleanup removes only uniquely named attempt containers, networks, volumes, and credential file even after errors", async () => {
  const calls = [];
  await assert.rejects(removeEgressResources({
    policy: policy(),
    workspaceVolume: "ambig-ws-attempt-123",
    runtimeVolume: "ambig-runtime-attempt-123",
    credentialFile: "/private/attempt-123/proxy.env",
    remove: async (kind, names) => { calls.push([kind, names]); if (kind === "network") throw new Error("network busy"); },
    unlink: async (file) => calls.push(["unlink", file]),
  }), /network busy/);
  assert.deepEqual(calls, [
    ["container", ["ambig-proxy-attempt-123"]],
    ["network", ["ambig-internal-attempt-123", "ambig-external-attempt-123"]],
    ["volume", ["ambig-ws-attempt-123", "ambig-runtime-attempt-123"]],
    ["unlink", "/private/attempt-123/proxy.env"],
  ]);
});

test("cleanup removes answerer and trusted controller resources before attempt networks and volumes", async () => {
  const calls = [];
  await removeEgressResources({
    policy: policy(),
    workspaceVolume: "ambig-ws-attempt-123",
    runtimeVolume: "ambig-runtime-attempt-123",
    credentialFile: "/private/attempt-123/proxy.env",
    answerer: {
      container: "ambig-answerer-attempt-123",
      network: "ambig-answerer-net-attempt-123",
      volume: "ambig-answerer-volume-attempt-123",
    },
    controller: {
      agentContainer: "ambig-agent-attempt-123",
      controllerContainer: "ambig-controller-attempt-123",
    },
    remove: async (kind, names) => calls.push([kind, names]),
    unlink: async (file) => calls.push(["unlink", file]),
  });
  assert.deepEqual(calls, [
    ["container", ["ambig-controller-attempt-123", "ambig-agent-attempt-123", "ambig-answerer-attempt-123", "ambig-proxy-attempt-123"]],
    ["network", ["ambig-answerer-net-attempt-123", "ambig-internal-attempt-123", "ambig-external-attempt-123"]],
    ["volume", ["ambig-answerer-volume-attempt-123", "ambig-ws-attempt-123", "ambig-runtime-attempt-123"]],
    ["unlink", "/private/attempt-123/proxy.env"],
  ]);
});

test("default cleanup ignores absent Docker resources and still removes every later resource", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-cleanup-unit-"));
  const bin = path.join(root, "bin");
  const log = path.join(root, "docker.jsonl");
  await mkdir(bin);
  await writeFile(path.join(bin, "docker"), `#!/usr/bin/env node
import { appendFileSync } from "node:fs";
const args = process.argv.slice(2);
appendFileSync(process.env.AMBIG_FAKE_DOCKER_LOG, JSON.stringify(args) + "\\n");
if (args.includes("ambig-answerer-net-missing")) {
  process.stderr.write("Error response from daemon: network ambig-answerer-net-missing not found\\n");
  process.exit(1);
}
`);
  await chmod(path.join(bin, "docker"), 0o755);
  const originalPath = process.env.PATH;
  const originalLog = process.env.AMBIG_FAKE_DOCKER_LOG;
  process.env.PATH = `${bin}:${originalPath}`;
  process.env.AMBIG_FAKE_DOCKER_LOG = log;
  t.after(async () => {
    process.env.PATH = originalPath;
    if (originalLog === undefined) delete process.env.AMBIG_FAKE_DOCKER_LOG;
    else process.env.AMBIG_FAKE_DOCKER_LOG = originalLog;
    await (await import("node:fs/promises")).rm(root, { recursive: true, force: true });
  });

  await removeEgressResources({
    policy: policy(),
    workspaceVolume: "ambig-ws-attempt-123",
    runtimeVolume: "ambig-runtime-attempt-123",
    credentialFile: path.join(root, "already-absent.env"),
    answerer: {
      network: "ambig-answerer-net-missing",
      volume: "ambig-answerer-volume-attempt-123",
    },
  });

  const calls = (await readFile(log, "utf8")).trim().split("\n").map(JSON.parse);
  assert.deepEqual(calls, [
    ["rm", "-f", "ambig-proxy-attempt-123"],
    ["network", "rm", "ambig-answerer-net-missing"],
    ["network", "rm", "ambig-internal-attempt-123"],
    ["network", "rm", "ambig-external-attempt-123"],
    ["volume", "rm", "-f", "ambig-answerer-volume-attempt-123"],
    ["volume", "rm", "-f", "ambig-ws-attempt-123"],
    ["volume", "rm", "-f", "ambig-runtime-attempt-123"],
  ]);
});

test("default cleanup reports genuine Docker removal errors and continues removing later resources", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-cleanup-unit-"));
  const bin = path.join(root, "bin");
  const log = path.join(root, "docker.jsonl");
  await mkdir(bin);
  await writeFile(path.join(bin, "docker"), `#!/usr/bin/env node
import { appendFileSync } from "node:fs";
const args = process.argv.slice(2);
appendFileSync(process.env.AMBIG_FAKE_DOCKER_LOG, JSON.stringify(args) + "\\n");
if (args.includes("ambig-internal-attempt-123")) {
  process.stderr.write("Error response from daemon: network is in use\\n");
  process.exit(1);
}
`);
  await chmod(path.join(bin, "docker"), 0o755);
  const originalPath = process.env.PATH;
  const originalLog = process.env.AMBIG_FAKE_DOCKER_LOG;
  process.env.PATH = `${bin}:${originalPath}`;
  process.env.AMBIG_FAKE_DOCKER_LOG = log;
  t.after(async () => {
    process.env.PATH = originalPath;
    if (originalLog === undefined) delete process.env.AMBIG_FAKE_DOCKER_LOG;
    else process.env.AMBIG_FAKE_DOCKER_LOG = originalLog;
    await (await import("node:fs/promises")).rm(root, { recursive: true, force: true });
  });

  await assert.rejects(removeEgressResources({
    policy: policy(),
    workspaceVolume: "ambig-ws-attempt-123",
    runtimeVolume: "ambig-runtime-attempt-123",
    credentialFile: path.join(root, "already-absent.env"),
  }), /network is in use/);

  const calls = (await readFile(log, "utf8")).trim().split("\n").map(JSON.parse);
  assert.deepEqual(calls, [
    ["rm", "-f", "ambig-proxy-attempt-123"],
    ["network", "rm", "ambig-internal-attempt-123"],
    ["network", "rm", "ambig-external-attempt-123"],
    ["volume", "rm", "-f", "ambig-ws-attempt-123"],
    ["volume", "rm", "-f", "ambig-runtime-attempt-123"],
  ]);
});

test("outer model configuration is loaded privately and exposes only a redacted public view", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-private-config-"));
  t.after(async () => (await import("node:fs/promises")).rm(root, { recursive: true, force: true }));
  const envFile = path.join(root, ".env");
  const secret = "unit-test-sensitive-value";
  await writeFile(envFile, [
    `OPENAI_API_KEY=${secret}`,
    "OPENAI_BASE_URL=https://gateway.example.test/v1",
    "OPENAI_MODEL_NAME=test-model",
  ].join("\n"), { mode: 0o600 });

  const config = await loadPrivateModelConfiguration(envFile);
  assert.equal(config.privateCredential, secret);
  assert.deepEqual(config.publicConfiguration, {
    baseURL: "https://gateway.example.test/v1",
    model: "test-model",
  });
  assert.equal(JSON.stringify(config.publicConfiguration).includes(secret), false);
  assert.equal(JSON.stringify(redactInvocation(config)).includes(secret), false);
  await writeFile(envFile, [
    `OPENAI_API_KEY=${secret}`,
    "OPENAI_BASE_URL=https://gateway.example.test/other",
    "OPENAI_MODEL_NAME=test-model",
  ].join("\n"), { mode: 0o600 });
  await assert.rejects(loadPrivateModelConfiguration(envFile), /ending in \/v1/i);
});

test("the model gateway comes only from OPENAI_BASE_URL and must be an https DNS name ending in /v1", async () => {
  const { gatewayFromBaseURL } = await import("../egress_proxy.mjs");
  const { configuredBaseURL } = await import("../execution.mjs");
  assert.deepEqual({ ...gatewayFromBaseURL("https://gateway.example.test/v1") }, { host: "gateway.example.test", baseURL: "https://gateway.example.test/v1" });
  for (const bad of ["http://gateway.example.test/v1", "https://203.0.113.7/v1", "https://gateway.example.test/other", "https://gateway.example.test:8443/v1", "https://user:pw@gateway.example.test/v1", "not a url"]) {
    assert.throws(() => gatewayFromBaseURL(bad), /OPENAI_BASE_URL must be an https URL/, bad);
  }
  assert.throws(() => configuredBaseURL({}), /OPENAI_BASE_URL is required/);
  assert.equal(typeof (await import("../execution.mjs")).createTaskOperations, "function");
  assert.equal(configuredBaseURL({ OPENAI_BASE_URL: "https://gateway.example.test/v1" }), "https://gateway.example.test/v1");
});
