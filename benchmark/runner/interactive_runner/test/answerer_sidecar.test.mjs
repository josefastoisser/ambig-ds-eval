import assert from "node:assert/strict";
import { mkdtemp, mkdir } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import {
  buildAnswererSidecarTopology,
  createAnswererSidecarClient,
  createAnswererSidecarRequestHandler,
  createAnswererSidecarPolicy,
  deployAnswererSidecar,
} from "../answerer_sidecar.mjs";

test("answerer sidecar is isolated from the agent and exposes no published port", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-answerer-sidecar-"));
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  const sourceDirectory = path.join(root, "answerer");
  await mkdir(sourceDirectory);
  const policy = createAnswererSidecarPolicy({
    image: `ambig-rq2-agent:1.14.41@sha256:${"a".repeat(64)}`,
    agentNetwork: "ambig-agent-attempt-1",
    answererNetwork: "ambig-answerer-attempt-1",
    proxyContainer: "ambig-proxy-attempt-1",
    answererContainer: "ambig-answerer-attempt-1",
    answererVolume: "ambig-answerer-volume-attempt-1",
    sourceDirectory,
    model: "openai_gpt6_sol",
  });
  const fixedContext = { taskPrompt: "task", publicDocuments: [], reference: { target: "val_1" } };
  const topology = buildAnswererSidecarTopology(policy, { fixedContext });
  const joined = topology.createArgs.join(" ");

  assert.match(joined, /--network ambig-answerer-attempt-1/);
  assert.doesNotMatch(joined, /--publish/);
  assert.match(joined, /--read-only/);
  assert.match(joined, /--user 65532:65532/);
  assert.match(joined, /--cap-drop ALL/);
  assert.match(joined, /no-new-privileges/);
  assert.match(joined, /OPENAI_API_KEY=proxy-managed-placeholder/);
  assert.match(joined, /OPENAI_BASE_URL=http:\/\/ambig-proxy-attempt-1:8080\/v1/);
  assert.match(joined, /ANSWERER_CONTEXT_B64=/);
  assert.match(joined, /type=volume,src=ambig-answerer-volume-attempt-1,dst=\/answerer,readonly/);
  assert.doesNotMatch(joined, /ambig-agent-attempt-1|--env-file|OPENAI_API_KEY=[^p]|ambig-ws-|ambig-runtime-/);
  assert.equal(topology.endpoint, null);
  assert.deepEqual(Object.keys(topology.publicConfiguration), ["model"]);
});

test("answerer deployment seeds a dedicated private volume and starts the internal sidecar", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-answerer-sidecar-"));
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  const sourceDirectory = path.join(root, "answerer");
  await mkdir(sourceDirectory);
  const policy = createAnswererSidecarPolicy({
    image: `agent@sha256:${"a".repeat(64)}`,
    agentNetwork: "agent-internal",
    answererNetwork: "answerer-internal",
    proxyContainer: "proxy",
    answererContainer: "answerer",
    answererVolume: "answerer-volume",
    sourceDirectory,
    model: "model",
  });
  const commands = [];
  const result = await deployAnswererSidecar({
    policy,
    fixedContext: { taskPrompt: "task", publicDocuments: [], reference: {} },
    runDocker(args) {
      commands.push(args);
      if (args[0] === "volume" && args[1] === "inspect") throw new Error("not found");
      if (args[0] === "exec") return "";
      return args[0] === "create" ? "seed-container" : "";
    },
  });

  assert.deepEqual(commands.map((args) => args[0]), ["volume", "volume", "create", "cp", "rm", "run", "network", "network", "create", "start", "exec"]);
  assert.deepEqual(commands[0], ["volume", "inspect", "answerer-volume"]);
  assert.deepEqual(commands[1], ["volume", "create", "answerer-volume"]);
  assert.match(commands[3].join(" "), new RegExp(sourceDirectory.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  assert.deepEqual(commands[5].slice(-5), ["sh", "-c", 'chown -R 0:0 "$1" && chmod -R a=rX "$1"', "seed-answerer", "/answerer"]);
  assert.deepEqual(commands[6], ["network", "create", "--internal", "answerer-internal"]);
  assert.deepEqual(commands[7], ["network", "connect", "answerer-internal", "proxy"]);
  assert.equal(commands[8], result.topology.createArgs);
  assert.deepEqual(commands[9], ["start", "answerer"]);
  assert.equal(commands[10][0], "exec");
  assert.equal(result.topology.endpoint, null);
});

test("answerer deployment detects immediate container exit before returning a client", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-answerer-sidecar-"));
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  const sourceDirectory = path.join(root, "answerer");
  await mkdir(sourceDirectory);
  const policy = createAnswererSidecarPolicy({
    image: `agent@sha256:${"a".repeat(64)}`,
    agentNetwork: "agent-internal",
    answererNetwork: "answerer-internal",
    proxyContainer: "proxy",
    answererContainer: "answerer",
    answererVolume: "answerer-volume",
    sourceDirectory,
    model: "model",
  });
  const commands = [];
  await assert.rejects(
    deployAnswererSidecar({
      policy,
      fixedContext: { taskPrompt: "private prompt", publicDocuments: [], reference: {} },
      runDocker(args) {
        commands.push(args);
        if (args[0] === "volume" && args[1] === "inspect") throw new Error("not found");
        if (args[0] === "create") return "seed-container";
        if (args[0] === "exec") throw new Error("container is not running: bearer super-secret private prompt");
        if (args[0] === "inspect") return "false";
        if (args[0] === "logs") return "ERR_MODULE_NOT_FOUND bearer super-secret private prompt";
        return "";
      },
      readiness: { attempts: 1, intervalMs: 0 },
    }),
    (error) => {
      assert.equal(error.code, "ANSWERER_INFRASTRUCTURE_FAILURE");
      assert.match(error.message, /answerer container.*exited|answerer container.*not ready/i);
      assert.match(error.message, /ERR_MODULE_NOT_FOUND/);
      assert.doesNotMatch(error.message, /super-secret|private prompt|bearer/i);
      return true;
    },
  );
  assert.equal(commands.some((args) => args[0] === "exec"), true);
  assert.equal(commands.some((args) => args[0] === "inspect"), true);
  assert.equal(commands.some((args) => args[0] === "logs"), true);
});

test("answerer sidecar policy rejects mutable images and external network or credential input", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-answerer-sidecar-"));
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  const sourceDirectory = path.join(root, "answerer");
  await mkdir(sourceDirectory);
  const base = {
    image: `agent@sha256:${"a".repeat(64)}`,
    agentNetwork: "agent-internal",
    answererNetwork: "answerer-internal",
    proxyContainer: "proxy",
    answererContainer: "answerer",
    answererVolume: "answerer-volume",
    sourceDirectory,
    model: "model",
  };

  assert.throws(() => createAnswererSidecarPolicy({ ...base, image: "agent:latest" }), /digest-pinned/);
  assert.throws(() => createAnswererSidecarPolicy({ ...base, externalNetwork: "external" }), /external network/i);
  assert.throws(() => createAnswererSidecarPolicy({ ...base, apiKey: "real-secret" }), /credential/i);
  assert.throws(() => createAnswererSidecarPolicy({ ...base, answererNetwork: base.agentNetwork }), /separate.*agent/i);
});

test("answerer sidecar protocol transfers only supplied context and returns native answers", async () => {
  const calls = [];
  const answerer = {
    configuration: { model: "model", baseURL: "http://proxy:8080/v1", temperature: 0, maxTokens: 1200 },
    async answer(context) {
      calls.push(context);
      return { answers: [["val_1"]], audit: { request: { body: "safe" }, response: { status: 200 } } };
    },
  };
  const fixedContext = {
    taskPrompt: "Which target?",
    publicDocuments: [{ path: "task.md", content: "public" }],
    reference: { target: "val_1" },
  };
  const handler = createAnswererSidecarRequestHandler({ answerer, fixedContext });
  const health = await handler({ method: "GET", pathname: "/health", body: null });
  assert.deepEqual(health, { status: 200, body: { ok: true, model: "model" } });

  const observed = {
    questions: [{ question: "Target?", options: [] }],
    previousExchanges: [],
  };
  const context = { ...fixedContext, ...observed };
  const response = await handler({ method: "POST", pathname: "/answer", body: observed });
  assert.equal(response.status, 200);
  assert.deepEqual(response.body.answers, [["val_1"]]);
  assert.deepEqual(calls, [context]);

  const transports = [];
  const client = createAnswererSidecarClient({
    container: "answerer",
    configuration: answerer.configuration,
    execute: async (container, body) => {
      transports.push({ container, body });
      return response.body;
    },
  });
  assert.deepEqual((await client.answer(context)).answers, [["val_1"]]);
  assert.equal(transports[0].container, "answerer");
  assert.deepEqual(transports[0].body, observed);
  assert.doesNotMatch(JSON.stringify(transports[0].body), /val_1|public|Which target/);
});