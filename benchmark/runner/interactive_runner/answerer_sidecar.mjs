import { spawnSync } from "node:child_process";
import { copyFile, mkdir, rm } from "node:fs/promises";
import path from "node:path";

const DIGEST_PIN = /@sha256:[0-9a-f]{64}$/;
const DOCKER_NAME = /^[a-zA-Z0-9][a-zA-Z0-9_.-]+$/;

function requireName(value, label) {
  if (typeof value !== "string" || !DOCKER_NAME.test(value)) throw new TypeError(`${label} must be a Docker resource name`);
  return value;
}

function requireString(value, label) {
  if (typeof value !== "string" || value.trim() === "") throw new TypeError(`${label} must be a non-empty string`);
  return value;
}

function volumeMount(source, target, readOnly = false) {
  return `type=volume,src=${source},dst=${target}${readOnly ? ",readonly" : ""}`;
}

export async function stageAnswererRuntime({ runnerDirectory, destinationDirectory }) {
  if (typeof runnerDirectory !== "string" || !path.isAbsolute(runnerDirectory)) throw new TypeError("runnerDirectory must be absolute");
  if (typeof destinationDirectory !== "string" || !path.isAbsolute(destinationDirectory)) throw new TypeError("destinationDirectory must be absolute");
  const interactiveDirectory = path.join(destinationDirectory, "interactive_runner");
  const nativeDirectory = path.join(destinationDirectory, "native_question_answerer");
  await rm(destinationDirectory, { recursive: true, force: true });
  await mkdir(interactiveDirectory, { recursive: true });
  await mkdir(nativeDirectory, { recursive: true });
  await Promise.all([
    copyFile(path.join(runnerDirectory, "answerer_server.mjs"), path.join(interactiveDirectory, "answerer_server.mjs")),
    copyFile(path.join(runnerDirectory, "answerer_sidecar.mjs"), path.join(interactiveDirectory, "answerer_sidecar.mjs")),
    copyFile(path.join(runnerDirectory, "..", "native_question_answerer", "answerer.mjs"), path.join(nativeDirectory, "answerer.mjs")),
  ]);
}

export function createAnswererSidecarPolicy(input) {
  if (!input || typeof input !== "object") throw new TypeError("answerer sidecar input must be an object");
  if ("externalNetwork" in input) throw new TypeError("answerer sidecar must not receive an external network");
  if ("apiKey" in input || "credential" in input) throw new TypeError("answerer sidecar must not receive a real credential");
  if (!DIGEST_PIN.test(input.image ?? "")) throw new TypeError("answerer sidecar image must be digest-pinned");
  if (typeof input.sourceDirectory !== "string" || !path.isAbsolute(input.sourceDirectory)) throw new TypeError("sourceDirectory must be absolute");
  const agentNetwork = requireName(input.agentNetwork, "agentNetwork");
  const answererNetwork = requireName(input.answererNetwork, "answererNetwork");
  if (answererNetwork === agentNetwork) throw new TypeError("answerer network must be separate from the agent network");
  return Object.freeze({
    schemaVersion: 1,
    image: input.image,
    agentNetwork,
    answererNetwork,
    proxyContainer: requireName(input.proxyContainer, "proxyContainer"),
    answererContainer: requireName(input.answererContainer, "answererContainer"),
    answererVolume: requireName(input.answererVolume, "answererVolume"),
    sourceDirectory: path.resolve(input.sourceDirectory),
    model: requireString(input.model, "model"),
  });
}

export function buildAnswererSidecarTopology(policy, { fixedContext }) {
  if (!fixedContext || typeof fixedContext !== "object") throw new TypeError("fixedContext is required");
  return Object.freeze({
    endpoint: null,
    publicConfiguration: Object.freeze({ model: policy.model }),
    createArgs: Object.freeze([
      "create", "--name", policy.answererContainer,
      "--network", policy.answererNetwork,
      "--read-only", "--user", "65532:65532", "--cap-drop", "ALL",
      "--security-opt", "no-new-privileges=true", "--pids-limit", "64",
      "--memory", "256m", "--cpus", "0.5",
      "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777",
      "--mount", volumeMount(policy.answererVolume, "/answerer", true),
      "--env", "HOME=/tmp", "--env", "TMPDIR=/tmp",
      "--env", "OPENAI_API_KEY=proxy-managed-placeholder",
      "--env", `OPENAI_BASE_URL=http://${policy.proxyContainer}:8080/v1`,
      "--env", `OPENAI_MODEL_NAME=${policy.model}`,
      "--env", `ANSWERER_CONTEXT_B64=${Buffer.from(JSON.stringify(fixedContext)).toString("base64url")}`,
      policy.image,
      "node", "/answerer/interactive_runner/answerer_server.mjs",
    ]),
  });
}

function docker(args) {
  const result = spawnSync("docker", args, { encoding: "utf8", maxBuffer: 4 * 1024 * 1024 });
  if (result.status !== 0) throw new Error(`docker ${args[0]} failed: ${(result.stderr || result.error?.message || "unknown error").trim()}`);
  return result.stdout.trim();
}

function sanitizeDiagnostic(value, fixedContext) {
  let diagnostic = String(value ?? "")
    .replace(/bearer\s+[^\s"']+/gi, "[REDACTED]")
    .replace(/(OPENAI_API_KEY=)[^\s"']+/gi, "$1[REDACTED]")
    .replace(/(ANSWERER_CONTEXT_B64=)[^\s"']+/gi, "$1[REDACTED]");
  const privateValues = [];
  const collect = (candidate) => {
    if (typeof candidate === "string" && candidate.length >= 4) privateValues.push(candidate);
    else if (Array.isArray(candidate)) candidate.forEach(collect);
    else if (candidate && typeof candidate === "object") Object.values(candidate).forEach(collect);
  };
  collect(fixedContext);
  for (const privateValue of privateValues.sort((left, right) => right.length - left.length)) {
    diagnostic = diagnostic.split(privateValue).join("[REDACTED]");
  }
  return diagnostic.replace(/[\r\n]+/g, " ").trim().slice(0, 1000) || "no diagnostic";
}

const HEALTH_PROGRAM = String.raw`
const response = await fetch("http://127.0.0.1:8090/health");
if (!response.ok) throw new Error("health returned HTTP " + response.status);
const body = await response.json();
if (body?.ok !== true) throw new Error("health response was not ready");
`;

export class AnswererInfrastructureError extends Error {
  constructor(message, options = {}) {
    super(message, options);
    this.name = "AnswererInfrastructureError";
    this.code = "ANSWERER_INFRASTRUCTURE_FAILURE";
  }
}

export async function deployAnswererSidecar({
  policy,
  fixedContext,
  runDocker = docker,
  readiness = { attempts: 50, intervalMs: 100 },
}) {
  let existing = true;
  try { runDocker(["volume", "inspect", policy.answererVolume]); } catch { existing = false; }
  if (existing) throw new Error(`Docker volume ${policy.answererVolume} already exists; each attempt requires a unique empty volume`);
  runDocker(["volume", "create", policy.answererVolume]);
  const seedContainer = runDocker([
    "create", "--mount", volumeMount(policy.answererVolume, "/answerer"), policy.image, "true",
  ]);
  try {
    runDocker(["cp", `${policy.sourceDirectory}${path.sep}.`, `${seedContainer}:/answerer`]);
  } finally {
    runDocker(["rm", "-f", seedContainer]);
  }
  runDocker([
    "run", "--rm", "--network", "none", "--user", "0:0", "--cap-drop", "ALL", "--cap-add", "CHOWN", "--cap-add", "DAC_OVERRIDE",
    "--security-opt", "no-new-privileges=true", "--mount", volumeMount(policy.answererVolume, "/answerer"),
    policy.image, "sh", "-c", 'chown -R 0:0 "$1" && chmod -R a=rX "$1"', "seed-answerer", "/answerer",
  ]);
  runDocker(["network", "create", "--internal", policy.answererNetwork]);
  runDocker(["network", "connect", policy.answererNetwork, policy.proxyContainer]);
  const topology = buildAnswererSidecarTopology(policy, { fixedContext });
  runDocker(topology.createArgs);
  runDocker(["start", policy.answererContainer]);
  const attempts = readiness?.attempts;
  const intervalMs = readiness?.intervalMs;
  if (!Number.isInteger(attempts) || attempts <= 0 || !Number.isFinite(intervalMs) || intervalMs < 0) {
    throw new TypeError("readiness requires positive integer attempts and a non-negative intervalMs");
  }
  let lastFailure = "health check failed";
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    try {
      runDocker(["exec", policy.answererContainer, "node", "--input-type=module", "--eval", HEALTH_PROGRAM]);
      return { topology };
    } catch (error) {
      lastFailure = error.message;
      let running = false;
      try { running = runDocker(["inspect", "--format", "{{.State.Running}}", policy.answererContainer]) === "true"; } catch {}
      if (!running) {
        let logs = lastFailure;
        try { logs = runDocker(["logs", "--tail", "50", policy.answererContainer]); } catch {}
        throw new AnswererInfrastructureError(`answerer container exited before readiness: ${sanitizeDiagnostic(logs, fixedContext)}`, { cause: error });
      }
      if (attempt + 1 < attempts && intervalMs > 0) await new Promise((resolve) => setTimeout(resolve, intervalMs));
    }
  }
  let logs = lastFailure;
  try { logs = runDocker(["logs", "--tail", "50", policy.answererContainer]); } catch {}
  throw new AnswererInfrastructureError(`answerer container was not ready after ${attempts} health checks: ${sanitizeDiagnostic(logs, fixedContext)}`);
}

export function createAnswererSidecarRequestHandler({ answerer, fixedContext }) {
  if (!answerer || typeof answerer.answer !== "function" || !answerer.configuration) throw new TypeError("answerer is required");
  if (!fixedContext || typeof fixedContext !== "object") throw new TypeError("fixedContext is required");
  return async ({ method, pathname, body }) => {
    if (method === "GET" && pathname === "/health") {
      return { status: 200, body: { ok: true, model: answerer.configuration.model } };
    }
    if (method !== "POST" || pathname !== "/answer") {
      return { status: 404, body: { error: "not_found" } };
    }
    const result = await answerer.answer({
      ...fixedContext,
      questions: body?.questions,
      previousExchanges: body?.previousExchanges,
    });
    return { status: 200, body: result };
  };
}

function executeAnswererRequest(container, body) {
  const program = String.raw`
import http from "node:http";
const body = await new Promise((resolve, reject) => {
  const chunks = [];
  process.stdin.on("data", (chunk) => chunks.push(chunk));
  process.stdin.on("end", () => resolve(Buffer.concat(chunks)));
  process.stdin.on("error", reject);
});
const request = http.request({ host: "127.0.0.1", port: 8090, path: "/answer", method: "POST", headers: { "content-type": "application/json", "content-length": body.length } }, (response) => {
  const chunks = [];
  response.on("data", (chunk) => chunks.push(chunk));
  response.on("end", () => {
    if (response.statusCode !== 200) throw new Error("answerer returned HTTP " + response.statusCode);
    process.stdout.write(Buffer.concat(chunks));
  });
});
request.on("error", (error) => { throw error; });
request.end(body);
`;
  const result = spawnSync("docker", ["exec", "--interactive", container, "node", "--input-type=module", "--eval", program], {
    input: JSON.stringify(body),
    encoding: "utf8",
    maxBuffer: 4 * 1024 * 1024,
  });
  if (result.status !== 0) throw new Error(`answerer controller channel failed: ${(result.stderr || result.error?.message || "unknown error").trim()}`);
  try { return JSON.parse(result.stdout); }
  catch { throw new Error("answerer controller channel returned invalid JSON"); }
}

export function createAnswererSidecarClient({ container, configuration, execute = executeAnswererRequest }) {
  requireName(container, "container");
  if (!configuration || typeof configuration !== "object") throw new TypeError("configuration is required");
  if (typeof execute !== "function") throw new TypeError("execute must be a function");
  return Object.freeze({
    configuration,
    async answer(context) {
      const observed = {
        questions: context?.questions,
        previousExchanges: context?.previousExchanges,
      };
      return execute(container, observed);
    },
  });
}
