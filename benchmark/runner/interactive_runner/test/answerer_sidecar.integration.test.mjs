import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import * as answererSidecar from "../answerer_sidecar.mjs";

const { createAnswererSidecarClient, createAnswererSidecarPolicy, deployAnswererSidecar } = answererSidecar;

const IMAGE = "node:24-alpine@sha256:ebfe2f90462722a7a4de65e91990e97fe0d401c70e0e762c5b53302f905ec1c1";

function docker(args, { allowFailure = false } = {}) {
  const result = spawnSync("docker", args, { encoding: "utf8", maxBuffer: 4 * 1024 * 1024 });
  if (!allowFailure && result.status !== 0) throw new Error((result.stderr || result.error?.message || "docker failed").trim());
  return result;
}

function dockerUnavailableReason() {
  if (process.env.AMBIG_DS_RUN_DOCKER_TESTS !== "1") return "Set AMBIG_DS_RUN_DOCKER_TESTS=1 to run Docker integration tests";
  const result = docker(["info", "--format", "{{.ServerVersion}}"], { allowFailure: true });
  return result.status === 0 ? null : (result.stderr || result.error?.message || "docker unavailable").trim();
}

test("the exact staged Runner answerer runtime imports and serves health", async (t) => {
  const unavailable = dockerUnavailableReason();
  if (unavailable) return t.skip(unavailable);

  assert.equal(typeof answererSidecar.stageAnswererRuntime, "function");
  const root = await mkdtemp(path.join(tmpdir(), "ambig-answerer-runtime-"));
  const container = `ambig-answerer-runtime-${path.basename(root).toLowerCase()}`;
  t.after(async () => {
    docker(["rm", "-f", container], { allowFailure: true });
    await rm(root, { recursive: true, force: true });
  });
  await answererSidecar.stageAnswererRuntime({
    runnerDirectory: path.resolve(import.meta.dirname, ".."),
    destinationDirectory: root,
  });
  const context = Buffer.from(JSON.stringify({ taskPrompt: "task", publicDocuments: [], reference: {} })).toString("base64url");
  const started = docker([
    "run", "-d", "--name", container, "--network", "none",
    "--mount", `type=bind,src=${root},dst=/answerer,readonly`,
    "--env", "OPENAI_API_KEY=proxy-managed-placeholder",
    "--env", "OPENAI_BASE_URL=http://proxy.invalid/v1",
    "--env", "OPENAI_MODEL_NAME=integration-model",
    "--env", `ANSWERER_CONTEXT_B64=${context}`,
    IMAGE, "node", "/answerer/interactive_runner/answerer_server.mjs",
  ]);
  assert.equal(started.status, 0, started.stderr);

  let health;
  for (let attempt = 0; attempt < 50; attempt += 1) {
    const probe = docker([
      "exec", container, "node", "--input-type=module", "--eval",
      'const response = await fetch("http://127.0.0.1:8090/health"); console.log(await response.text());',
    ], { allowFailure: true });
    if (probe.status === 0) {
      health = JSON.parse(probe.stdout.trim());
      break;
    }
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  assert.deepEqual(health, { ok: true, model: "integration-model" });
});

test("private-mode nested answerer runtime can be seeded without broadening sidecar access", async (t) => {
  const unavailable = dockerUnavailableReason();
  if (unavailable) return t.skip(unavailable);
  const root = await mkdtemp(path.join(tmpdir(), "ambig-private-answerer-"));
  const suffix = path.basename(root).toLowerCase();
  const agentNetwork = `ambig-agent-${suffix}`;
  const proxyContainer = `ambig-proxy-${suffix}`;
  const answererNetwork = `ambig-answerer-${suffix}`;
  const answererContainer = `ambig-answerer-${suffix}`;
  const answererVolume = `ambig-answerer-volume-${suffix}`;
  t.after(async () => {
    docker(["rm", "-f", answererContainer, proxyContainer], { allowFailure: true });
    docker(["network", "rm", answererNetwork, agentNetwork], { allowFailure: true });
    docker(["volume", "rm", "-f", answererVolume], { allowFailure: true });
    await rm(root, { recursive: true, force: true });
  });
  await mkdir(path.join(root, "interactive_runner"), { mode: 0o700 });
  await writeFile(path.join(root, "interactive_runner", "answerer_server.mjs"),
    'import http from "node:http"; http.createServer((req, res) => { res.setHeader("content-type", "application/json"); res.end(JSON.stringify({ok:true})); }).listen(8090, "0.0.0.0");\n', { mode: 0o600 });
  docker(["network", "create", "--internal", agentNetwork]);
  docker(["run", "-d", "--name", proxyContainer, "--network", agentNetwork, IMAGE,
    "node", "-e", "require('net').createServer(()=>{}).listen(8080,'0.0.0.0')"]);
  const policy = createAnswererSidecarPolicy({
    image: IMAGE, agentNetwork, answererNetwork, proxyContainer, answererContainer,
    answererVolume, sourceDirectory: root, model: "integration-model",
  });
  await deployAnswererSidecar({ policy, fixedContext: {} });
  const health = docker(["exec", answererContainer, "node", "--input-type=module", "--eval",
    'const r=await fetch("http://127.0.0.1:8090");console.log(await r.text())']);
  assert.deepEqual(JSON.parse(health.stdout.trim()), { ok: true });
});

test("actual agent-network process cannot query the private answerer while the host controller can", async (t) => {
  const unavailable = dockerUnavailableReason();
  if (unavailable) return t.skip(unavailable);

  const root = await mkdtemp(path.join(tmpdir(), "ambig-answerer-boundary-"));
  const suffix = path.basename(root).toLowerCase();
  const agentNetwork = `ambig-agent-${suffix}`;
  const answererNetwork = `ambig-answerer-${suffix}`;
  const proxyContainer = `ambig-proxy-${suffix}`;
  const answererContainer = `ambig-answerer-${suffix}`;
  const answererVolume = `ambig-answerer-volume-${suffix}`;
  t.after(async () => {
    docker(["rm", "-f", answererContainer, proxyContainer], { allowFailure: true });
    docker(["network", "rm", answererNetwork, agentNetwork], { allowFailure: true });
    docker(["volume", "rm", "-f", answererVolume], { allowFailure: true });
    await rm(root, { recursive: true, force: true });
  });

  await mkdir(path.join(root, "interactive_runner"));
  await writeFile(path.join(root, "interactive_runner", "answerer_server.mjs"), [
    'import http from "node:http";',
    'http.createServer((request, response) => {',
    '  response.setHeader("content-type", "application/json");',
    '  response.end(request.url === "/health" ? JSON.stringify({ ok: true }) : JSON.stringify({ marker: "private-reference" }));',
    '}).listen(8090, "0.0.0.0");',
  ].join("\n"));
  docker(["network", "create", "--internal", agentNetwork]);
  docker(["run", "-d", "--name", proxyContainer, "--network", agentNetwork, IMAGE, "node", "-e", "require('net').createServer(()=>{}).listen(8080,'0.0.0.0')"]);

  const policy = createAnswererSidecarPolicy({
    image: IMAGE,
    agentNetwork,
    answererNetwork,
    proxyContainer,
    answererContainer,
    answererVolume,
    sourceDirectory: root,
    model: "integration-model",
  });
  await deployAnswererSidecar({ policy, fixedContext: {} });

  const controller = createAnswererSidecarClient({ container: answererContainer, configuration: { model: "integration-model" } });
  assert.deepEqual(await controller.answer({ questions: [], previousExchanges: [] }), { marker: "private-reference" });

  const agentProbe = docker([
    "run", "--rm", "--network", agentNetwork, IMAGE, "node", "--input-type=module", "--eval",
    `try { const response = await fetch("http://${answererContainer}:8090"); console.log(JSON.stringify({ reached: true, status: response.status })); } catch (error) { console.log(JSON.stringify({ reached: false, code: error.cause?.code ?? error.code ?? "blocked" })); }`,
  ]);
  const result = JSON.parse(agentProbe.stdout.trim());
  assert.equal(result.reached, false, JSON.stringify(result));

  const answererProbe = docker([
    "exec", answererContainer, "node", "--input-type=module", "--eval",
    `import net from "node:net";
const connect = (host, port) => new Promise((resolve) => {
  const socket = net.createConnection({ host, port });
  const done = (reached, detail) => { socket.destroy(); resolve({ reached, detail }); };
  socket.setTimeout(1000, () => done(false, "timeout"));
  socket.once("connect", () => done(true, "connected"));
  socket.once("error", (error) => done(false, error.code || error.message));
});
const results = {
  proxy: await connect("${proxyContainer}", 8080),
  direct: await connect("1.1.1.1", 443),
  forbidden: await connect("example.com", 443),
  host: await connect("host.docker.internal", 80),
  gateway: await connect("gateway.docker.internal", 80),
};
console.log(JSON.stringify(results));`,
  ]);
  const answererReachability = JSON.parse(answererProbe.stdout.trim());
  assert.equal(answererReachability.proxy.reached, true, JSON.stringify(answererReachability));
  assert.equal(answererReachability.direct.reached, false, JSON.stringify(answererReachability));
  assert.equal(answererReachability.forbidden.reached, false, JSON.stringify(answererReachability));
  assert.equal(answererReachability.host.reached, false, JSON.stringify(answererReachability));
  assert.equal(answererReachability.gateway.reached, false, JSON.stringify(answererReachability));
});
