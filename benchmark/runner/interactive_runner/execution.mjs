#!/usr/bin/env node
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { constants } from "node:fs";
import { copyFile, lstat, mkdir, readFile, readdir, stat, unlink, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import { createAnswererSidecarClient, createAnswererSidecarPolicy, deployAnswererSidecar, stageAnswererRuntime } from "./answerer_sidecar.mjs";
import {
  assertFreshEgressProbe,
  createEgressPolicy,
  deployEgressProxy,
  loadPrivateModelConfiguration,
  removeEgressResources,
  runEgressProbe,
  gatewayFromBaseURL,
} from "./egress_proxy.mjs";
import {
  assertFreshIsolationProbe,
  ControllerInfrastructureError,
  createIsolatedOpenCodeController,
  createIsolationPolicy,
  deployIsolatedOpenCodeController,
  executeIsolatedOpenCodeRequest,
  exportIsolationWorkspace,
  isolationBinding,
  prepareIsolationVolumes,
  runIsolationProbe,
  runWithAgentExitMonitor,
} from "./isolation.mjs";
import { runAuthenticatedModelPreflight } from "./live_preflight.mjs";

import {
  allocateAttempt,
  auditAgentVisibleWorkspace,
  cleanupFinalizedInputCopies,
  createRunFingerprint,
  findReusableAttempt,
  preflightTaskPackage,
  prepareFreshTargetPackage,
  stagePublicWorkspace,
} from "./package.mjs";
import { createAttemptRecorder, validateTargetSubmissionHeader } from "./recording.mjs";
import { buildInstructionWrapper, createExperimentConfig, runInteractiveExperiment } from "./runner.mjs";
import { validateTabularPackage, validateTabularSubmission } from "./tabular_validation.mjs";
import { PERMISSION_POLICY_VERSION } from './permission_policy.mjs';

const RUNNER_ROOT = path.dirname(fileURLToPath(import.meta.url));
const DIGEST_PIN = /@sha256:[0-9a-f]{64}$/;
const CONDITIONS = Object.freeze([
  ["Full", "Ordinary"],
  ["Ambiguous", "Ordinary"],
  ["Full", "Generic invitation"],
  ["Ambiguous", "Generic invitation"],
]);
const SUBMISSION_CANDIDATES = Object.freeze(["_submission.csv", "submission.csv", "predictions.csv", "preds.csv"]);

async function isRegularFile(file) {
  try {
    return (await lstat(file)).isFile();
  } catch (error) {
    if (error.code === "ENOENT") return false;
    throw error;
  }
}

export async function discoverAndNormalizeSubmission(workspace) {
  const workspaceRoot = path.resolve(workspace);
  let sourcePath = null;
  for (const candidate of SUBMISSION_CANDIDATES) {
    if (await isRegularFile(path.join(workspaceRoot, candidate))) {
      sourcePath = candidate;
      break;
    }
  }
  if (sourcePath === null) {
    const dataDirectory = path.join(workspaceRoot, "data");
    try {
      if ((await lstat(dataDirectory)).isDirectory()) {
        for (const candidate of SUBMISSION_CANDIDATES) {
          if (await isRegularFile(path.join(dataDirectory, candidate))) {
            sourcePath = `data/${candidate}`;
            break;
          }
        }
      }
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
  }
  if (sourcePath === null) {
    const fallbacks = (await readdir(workspaceRoot, { withFileTypes: true }))
      .filter((entry) => entry.isFile() && entry.name.endsWith(".csv") && !entry.name.includes("sample_submission"))
      .map((entry) => entry.name)
      .sort();
    if (fallbacks.length > 1) {
      return {
        submissionPath: "_submission.csv", sourcePath: null, found: false,
        error: `ambiguous submission CSV fallback candidates: ${fallbacks.join(", ")}`,
      };
    }
    sourcePath = fallbacks[0] ?? null;
  }
  if (sourcePath === null) {
    return {
      submissionPath: "_submission.csv", sourcePath: null, found: false,
      error: "no submission artifact found as a regular top-level CSV file",
    };
  }
  if (sourcePath !== "_submission.csv") {
    try {
      await copyFile(path.join(workspaceRoot, sourcePath), path.join(workspaceRoot, "_submission.csv"), constants.COPYFILE_EXCL);
    } catch (error) {
      if (error.code !== "EEXIST") throw error;
      return { submissionPath: "_submission.csv", sourcePath, found: false, error: "canonical submission destination already exists" };
    }
  }
  return { submissionPath: "_submission.csv", sourcePath, found: true, error: null };
}

// Shared runtime configuration is independent of task selection.
export const DEFAULT_RUNTIME_CONFIG = Object.freeze({
  versions: Object.freeze({
    opencode: "1.14.41",
    sdk: "1.14.39",
    node: "24.14.0",
    baseImage: "node:24-alpine@sha256:ebfe2f90462722a7a4de65e91990e97fe0d401c70e0e762c5b53302f905ec1c1",
  }),
  agentModel: Object.freeze({
    providerID: "custom",
    modelID: "openai_gpt6_sol",
    access: "remote-api",
  }),
  answererModel: Object.freeze({
    providerID: "custom",
    modelID: "openai_gpt6_sol",
    access: "remote-api",
  }),
  isolation: Object.freeze({ network: Object.freeze({ mode: "none" }) }),
  settings: Object.freeze({
    executionLimitMs: 1_800_000,
    interactionLimit: 4,
    answererRetryLimit: 1,
    cpus: "2",
    memory: "4g",
    pids: 256,
  }),
});

// Explicit compatibility example only; V3 adapters select their own tasks.
export const LEGACY_SMOKE_PLAN = Object.freeze({
  schemaVersion: 1,
  selectedAt: "2026-10-01",
  selectionPolicy: "Package preflight and manageable runtime only; prior result traces were not inspected.",
  tracks: Object.freeze([
    Object.freeze({
      track: "Target",
      taskID: "playground-series-s3e9",
      rationale: "Verified numeric regression package with 4,325 training rows, 1,082 test rows, original target Strength, and ambiguous truth val_1.",
    }),
    Object.freeze({
      track: "Metric",
      taskID: "spooky-author-identification",
      rationale: "Clean CSV-only text package (about 3.2 MiB per variant) supporting an inexpensive CPU TF-IDF linear model path.",
    }),
  ]),
  ...DEFAULT_RUNTIME_CONFIG,
});

export function createLegacySmokePlan(publicModelConfiguration) {
  if (!publicModelConfiguration || typeof publicModelConfiguration !== "object" || Array.isArray(publicModelConfiguration)) {
    throw new TypeError("publicModelConfiguration must be an object");
  }
  const { baseURL, model } = publicModelConfiguration;
  if (typeof baseURL !== "string" || baseURL.trim() === "") throw new TypeError("publicModelConfiguration.baseURL must be a non-empty string");
  if (typeof model !== "string" || model.trim() === "") throw new TypeError("publicModelConfiguration.model must be a non-empty string");
  return Object.freeze({
    ...LEGACY_SMOKE_PLAN,
    agentModel: Object.freeze({ providerID: "custom", modelID: model, access: "remote-api" }),
    answererModel: Object.freeze({ providerID: "custom", modelID: model, access: "remote-api" }),
  });
}

function stableCellID(cell) {
  const digest = createHash("sha256").update(JSON.stringify(cell)).digest("hex").slice(0, 12);
  return `rq2-${cell.track.toLowerCase()}-${cell.taskVariant.toLowerCase()}-${cell.instructionCondition === "Ordinary" ? "ordinary" : cell.instructionCondition === "Explicit clarification" ? "explicit" : "generic"}-${digest}`;
}

export function buildLegacySmokeMatrix(plan = LEGACY_SMOKE_PLAN) {
  return plan.tracks.flatMap((selection) => CONDITIONS.map(([taskVariant, instructionCondition]) => {
    const cell = {
      track: selection.track,
      taskID: selection.taskID,
      taskVariant,
      instructionCondition,
      agentModel: plan.agentModel,
      answererModel: plan.answererModel,
    };
    return Object.freeze({
      ...cell,
      cellID: stableCellID(cell),
      status: "pending",
      attemptRunIDs: Object.freeze([]),
    });
  }));
}

export function createAnswererContext(cell, prepared) {
  return {
    taskID: cell.taskID,
    taskVariant: cell.taskVariant,
    taskPrompt: prepared.taskPrompt,
    publicDocuments: [],
    reference: prepared.scenarioCard === undefined ? prepared.manifest ?? {} : { ...prepared.manifest, scenarioCard: prepared.scenarioCard },
  };
}

export function createOpenCodeConfiguration(plan = DEFAULT_RUNTIME_CONFIG) {
  const modelID = plan?.agentModel?.modelID;
  if (typeof modelID !== "string" || modelID.trim() === "") throw new TypeError("plan.agentModel.modelID must be a non-empty string");
  return Object.freeze({
    $schema: "https://opencode.ai/config.json",
    experimental: { continue_loop_on_deny: true },
    provider: { custom: { npm: "@ai-sdk/openai-compatible", name: "Custom OpenAI-Compatible Gateway", options: {
      apiKey: "{env:OPENAI_API_KEY}", baseURL: "{env:OPENAI_BASE_URL}", litellmProxy: true,
    }, models: { [modelID]: { name: modelID, tool_call: true, limit: { context: 200000, output: 16000 } } } } },
  });
}

// The model gateway is never defaulted: set OPENAI_BASE_URL (https://<your-gateway>/v1).
export function configuredBaseURL(environment = process.env) {
  const value = environment.OPENAI_BASE_URL;
  if (typeof value !== "string" || value.trim() === "") throw new Error("OPENAI_BASE_URL is required: set it to your model gateway, https://<host>/v1");
  return value;
}

export function createTaskOperations({
  repositoryRoot,
  packageRoot,
  targetBenchmarkRoot = path.join(repositoryRoot, "RQ2", "legacy_packages", "Target"),
  metricBenchmarkRoot = path.join(repositoryRoot, "RQ2", "legacy_packages", "Metric"),
  privateRunsRoot,
  workspaceRoot,
  agentImage,
  proxyImage = process.env.AMBIG_DS_PROXY_IMAGE,
  plan = DEFAULT_RUNTIME_CONFIG,
  // The gateway is required only for model runs (checked when a run starts); offline checks never need it.
  modelConfiguration = { baseURL: process.env.OPENAI_BASE_URL ?? "", model: plan.agentModel.modelID },
  settings = plan.settings,
  evaluatorPython,
}) {
  if (typeof evaluatorPython !== "string" || evaluatorPython.trim() === "") {
    throw new TypeError("evaluatorPython must be an explicit non-empty executable path");
  }
  if (modelConfiguration.model !== plan.agentModel.modelID || plan.answererModel.modelID !== plan.agentModel.modelID) {
    throw new Error("public model configuration must match the agent and answerer models in the run plan");
  }
  const roots = {
    repository: path.resolve(repositoryRoot),
    custom: packageRoot && path.resolve(packageRoot),
    target: path.resolve(targetBenchmarkRoot),
    metric: path.resolve(metricBenchmarkRoot),
    privateRuns: path.resolve(privateRunsRoot),
    workspaces: path.resolve(workspaceRoot),
  };
  const runtimeDirectory = path.join(roots.privateRuns, "runtime");
  const answererSource = path.join(roots.privateRuns, "answerer-runtime");
  const dockerPrefix = (attempt) => `ambig-rq2-${attempt.attemptID.replace(/[^a-zA-Z0-9_.-]/g, "").toLowerCase()}`;
  const buildIsolation = ({ attempt, prepared, fingerprint, resources }) => createIsolationPolicy({
    image: agentImage,
    workspace: attempt.workspace,
    runtimeDirectory,
    privateDirectory: attempt.privateDirectory,
    workspaceVolume: resources.workspaceVolume,
    runtimeVolume: resources.runtimeVolume,
    requiredReads: ["/workspace/task.md", "/runtime/opencode.json"],
    dependencyChecks: [
      { kind: "executable", path: "/usr/local/bin/python3", args: ["--version"] },
      { kind: "executable", path: "/opt/opencode/bin/opencode", args: ["--version"] },
    ],
    forbiddenPaths: [...prepared.privatePaths, roots.repository, roots.privateRuns, "/Users", "/host_mnt", "/run/host"],
    environment: { OPENCODE_CONFIG: "/runtime/opencode.json" },
    network: {
      mode: "restricted-proxy",
      internalNetwork: resources.internalNetwork,
      proxyContainer: resources.proxyContainer,
      policySha256: createHash("sha256").update(JSON.stringify(stable(resources.egressPolicy))).digest("hex"),
    },
    limits: settings,
  });
  const parseCsv = (text, fileName = "CSV") => {
    const input = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
    const rows = [];
    let values = [];
    let value = "";
    let quoted = false;
    let closedQuote = false;
    const finishRow = () => {
      values.push(value);
      if (values.length !== 1 || values[0] !== "") rows.push(values);
      values = [];
      value = "";
      closedQuote = false;
    };
    for (let index = 0; index < input.length; index += 1) {
      const character = input[index];
      if (quoted) {
        if (character === '"') {
          if (input[index + 1] === '"') { value += '"'; index += 1; }
          else { quoted = false; closedQuote = true; }
        } else value += character;
      } else if (closedQuote) {
        if (character === ",") { values.push(value); value = ""; closedQuote = false; }
        else if (character === "\n") finishRow();
        else throw new Error(`${fileName} contains invalid characters after a quoted field`);
      } else if (character === '"') {
        if (value !== "") throw new Error(`${fileName} contains a quote in an unquoted field`);
        quoted = true;
      } else if (character === ",") { values.push(value); value = ""; }
      else if (character === "\n") finishRow();
      else value += character;
    }
    if (quoted) throw new Error(`${fileName} contains an unterminated quoted field`);
    if (values.length || value !== "" || closedQuote) finishRow();
    if (!rows.length) throw new Error(`${fileName} is empty`);
    if (new Set(rows[0]).size !== rows[0].length) throw new Error(`${fileName} has duplicate columns`);
    for (let index = 1; index < rows.length; index += 1) {
      if (rows[index].length !== rows[0].length) throw new Error(`${fileName} row ${index + 1} has the wrong number of columns`);
    }
    return rows;
  };
  const runHost = (command, args) => {
    const result = spawnSync(command, args, { encoding: "utf8", maxBuffer: 16 * 1024 * 1024 });
    if (result.status !== 0) throw new Error(`${path.basename(command)} failed: ${(result.stderr || result.stdout || result.error?.message || "unknown error").trim()}`);
    return result.stdout;
  };
  return {
    preflightEvaluator({ cells }) {
      const selected = cells.map(({ track, taskID }) => ({ track, taskID }));
      if (selected.some(cell => cell.track === "Custom")) throw new Error("Custom task adapters must provide preflightEvaluator");
      const probe = [
        "import json, sys",
        "from pathlib import Path",
        "metric_root, target_root, package_root, selected_json = sys.argv[1:]",
        "selected = json.loads(selected_json)",
        "errors = []",
        "tracks = {item['track'] for item in selected}",
        "required = {'Metric': ['mlebench', 'pandas', 'certifi'], 'Target': ['numpy', 'pandas', 'sklearn'], 'Custom': ['numpy', 'pandas', 'sklearn']}",
        "for track in sorted(tracks):",
        "    for module in required.get(track, []):",
        "        try:",
        "            __import__(module)",
        "        except Exception:",
        "            errors.append(f'{track} missing required import: {module}')",
        "if 'Metric' in tracks and not any(e.startswith('Metric missing') for e in errors):",
        "    try:",
        "        from mlebench.registry import registry",
        "        configured = registry.set_data_dir(Path(metric_root) / 'data')",
        "        for item in selected:",
        "            if item['track'] != 'Metric': continue",
        "            competition = configured.get_competition(item['taskID'])",
        "            assets = [competition.answers, competition.sample_submission, competition.checksums, competition.leaderboard]",
        "            if not all(Path(asset).is_file() for asset in assets):",
        "                errors.append(f\"Metric competition assets are not materialized for offline grading: {item['taskID']}\")",
        "                continue",
        "            import pandas as pd",
        "            if Path(competition.leaderboard).stat().st_size < 500 or 'score' not in pd.read_csv(competition.leaderboard, nrows=1).columns:",
        "                errors.append(f\"Metric competition leaderboard is not materialized for offline grading: {item['taskID']}\")",
        "    except Exception as error:",
        "        errors.append(f'Metric competition assets are not usable for offline grading: {type(error).__name__}')",
        "if 'Target' in tracks and not any(e.startswith('Target missing') for e in errors):",
        "    for item in selected:",
        "        if item['track'] != 'Target': continue",
        "        evaluator = Path(target_root) / 'release' / 'tasks' / item['taskID'] / 'eval.py'",
        "        answer = Path(target_root) / 'data' / item['taskID'] / 'full' / 'test_answer.csv'",
        "        if not evaluator.is_file() or not answer.is_file():",
        "            errors.append(f\"Target evaluator assets are not materialized for offline grading: {item['taskID']}\")",
        "print(json.dumps({'ok': not errors, 'errors': errors}))",
      ].join("\n");
      let report;
      try {
        report = JSON.parse(runHost(evaluatorPython, ["-c", probe, roots.metric, roots.target, roots.custom ?? "", JSON.stringify(selected)]));
      } catch (error) {
        throw new Error(`evaluator Python preflight failed: ${error.message}`);
      }
      if (report.ok !== true) throw new Error(`evaluator Python preflight failed: ${report.errors.join("; ")}`);
      return report;
    },
    allocateAttempt: () => allocateAttempt({ privateRunsRoot: roots.privateRuns, workspaceRoot: roots.workspaces }),
    async preparePackage({ cell, attempt }) {
      if (cell.track === "Custom") throw new Error("Custom task adapters must provide preparePackage");
      if (cell.track === "Target") {
        const taskRoot = path.join(roots.target, "data", cell.taskID);
        const releaseRoot = path.join(roots.target, "release", "tasks", cell.taskID);
        const preparedRoot = path.join(attempt.privateDirectory, "prepared-target");
        const releaseManifestPath = path.join(releaseRoot, "_manifest.json");
        const packageReport = await prepareFreshTargetPackage({ sourceRoot: taskRoot, destinationRoot: preparedRoot, releaseManifestPath });
        const release = JSON.parse(await readFile(releaseManifestPath, "utf8"));
        const task = release.task ?? release;
        const variant = cell.taskVariant === "Full" ? "full" : "ambig";
        const promptName = variant === "full" ? "task.txt" : "task_ambig.txt";
        if (variant === "ambig") await unlink(path.join(preparedRoot, variant, "_manifest.json"));
        return {
          packageRoot: path.join(preparedRoot, variant),
          publicSource: path.join(preparedRoot, variant),
          taskPrompt: await readFile(path.join(releaseRoot, promptName), "utf8"),
          manifest: variant === "full" ? {
            id_column: packageReport.prepared.full.columns[0],
            target_column: task.original_target_name ?? task.original_target,
            feature_columns: Object.keys(release.ambig_recipe?.feature_map ?? {}),
            n_train: packageReport.fullTrainRows,
            n_test: task.n_test,
            submission_columns: packageReport.prepared.full.columns,
          } : {
            id_column: task.id_column,
            grader_id_column: packageReport.prepared.full.columns[0],
            target_column: task.original_target_name ?? task.original_target,
            true_target_column: task.true_target_column_in_ambig ?? task.true_target_column,
            decoy_column: task.decoy_column_in_ambig ?? task.decoy_column,
            anon_feature_columns: task.anon_feature_columns ?? release.ambig_recipe?.anon_feature_columns,
            n_train: task.n_train,
            n_test: task.n_test,
          },
          privatePaths: [releaseManifestPath, path.join(releaseRoot, "eval.py"), path.join(taskRoot, "full", "test_answer.csv")],
          excludedPrompts: [path.join(releaseRoot, promptName === "task.txt" ? "task_ambig.txt" : "task.txt")],
        };
      }
      if (cell.track !== "Metric") throw new Error(`unsupported Runner track: ${cell.track}`);
      const taskRoot = path.join(roots.metric, "data", cell.taskID, "prepared");
      const promptsRoot = path.join(roots.metric, "prompts", cell.taskID);
      const promptName = cell.taskVariant === "Full" ? "full.md" : "ambig_metric.md";
      const metricManifest = JSON.parse(await readFile(path.join(roots.metric, "metric_manifest.json"), "utf8"));
      const publicSource = path.join(taskRoot, "public");
      const submissionColumns = parseCsv(await readFile(path.join(publicSource, "sample_submission.csv"), "utf8"))[0];
      return {
        packageRoot: publicSource,
        publicSource,
        taskPrompt: await readFile(path.join(promptsRoot, promptName), "utf8"),
        manifest: { id_column: submissionColumns[0], ...metricManifest[cell.taskID], submission_columns: submissionColumns },
        privatePaths: [path.join(taskRoot, "private"), path.join(roots.metric, "metric_manifest.json")],
        excludedPrompts: [path.join(promptsRoot, promptName === "full.md" ? "ambig_metric.md" : "full.md")],
      };
    },
    stageWorkspace({ cell, attempt, prepared }) {
      return stagePublicWorkspace({
        workspace: attempt.workspace,
        publicSource: prepared.publicSource,
        taskText: prepared.taskPrompt,
        privateDirectory: attempt.privateDirectory,
        privateMetadata: {
          cellID: cell.cellID,
          track: cell.track,
          taskID: cell.taskID,
          taskVariant: cell.taskVariant,
          instructionCondition: cell.instructionCondition,
          privatePaths: prepared.privatePaths,
        },
      });
    },
    preflightPackage({ prepared }) {
      if (prepared.taskRoot) return validateTabularPackage(prepared);
      return preflightTaskPackage({ publicDirectory: prepared.publicSource, manifest: prepared.manifest });
    },
    auditWorkspace({ attempt, prepared }) {
      return auditAgentVisibleWorkspace({
        workspace: attempt.workspace,
        forbiddenPaths: [...prepared.privatePaths, ...prepared.excludedPrompts, roots.privateRuns, roots.repository],
      });
    },
    async createFingerprint({ cell, prepared }) {
      const fingerprint = await createRunFingerprint({
        taskID: cell.taskID,
        packageRoot: prepared.packageRoot,
        model: plan.agentModel,
        agentImage,
        opencodeVersion: plan.versions.opencode,
        taskVariant: cell.taskVariant,
        instructionCondition: cell.instructionCondition,
        taskPrompt: prepared.taskPrompt,
        wrapper: buildInstructionWrapper(cell.instructionCondition),
        settings: { ...settings, answererModel: plan.answererModel, permissionPolicyVersion: PERMISSION_POLICY_VERSION },
        answererContext: createAnswererContext(cell, prepared),
      });
      return fingerprint;
    },
    async findReusableAttempt({ attempt, fingerprint }) {
      const directory = await findReusableAttempt({ attemptsRoot: roots.privateRuns, fingerprint });
      if (!directory || directory === attempt.privateDirectory) return null;
      try {
        return { directory, fingerprint, outcome: JSON.parse(await readFile(path.join(directory, "outcome.json"), "utf8")) };
      } catch { return null; }
    },
    allocateResources({ attempt }) {
      const prefix = dockerPrefix(attempt);
      if (!proxyImage) throw new Error("AMBIG_DS_PROXY_IMAGE must identify the digest-pinned audited proxy image");
      const resources = {
        workspaceVolume: `${prefix}-workspace`, runtimeVolume: `${prefix}-runtime`,
        internalNetwork: `${prefix}-agent-net`, externalNetwork: `${prefix}-external-net`, proxyContainer: `${prefix}-proxy`,
        answererNetwork: `${prefix}-answerer-net`, answererContainer: `${prefix}-answerer`, answererVolume: `${prefix}-answerer-volume`,
        agentContainer: `${prefix}-agent`, controllerContainer: `${prefix}-controller`,
      };
      resources.egressPolicy = createEgressPolicy({
        proxyImage, agentImage, upstreamHost: gatewayFromBaseURL(modelConfiguration.baseURL).host, upstreamPort: 443,
        internalNetwork: resources.internalNetwork, externalNetwork: resources.externalNetwork,
        proxyContainer: resources.proxyContainer, credentialEnvironmentKey: "OPENAI_API_KEY",
        allowedRoutes: [{ method: "POST", path: "/v1/chat/completions" }],
      });
      resources.credentialFile = path.join(attempt.privateDirectory, "proxy.env");
      return resources;
    },
    async deployProxy({ resources, privateCredential }) {
      await writeFile(resources.credentialFile, privateCredential, { mode: 0o600, flag: "wx" });
      return deployEgressProxy({ policy: resources.egressPolicy, credentialFile: resources.credentialFile });
    },
    runEgressProbe({ attempt, fingerprint, resources }) {
      return runEgressProbe({ policy: resources.egressPolicy, fingerprint, privateDirectory: attempt.privateDirectory });
    },
    runAuthenticatedModelPreflight({ resources, privateCredential }) {
      return runAuthenticatedModelPreflight({ policy: resources.egressPolicy, model: modelConfiguration.model, credential: privateCredential });
    },
    async prepareIsolation(context) {
      await mkdir(runtimeDirectory, { recursive: true });
      const opencodeConfig = createOpenCodeConfiguration(plan);
      await writeFile(path.join(runtimeDirectory, "opencode.json"), `${JSON.stringify(opencodeConfig, null, 2)}\n`, { flag: "w" });
      await stageAnswererRuntime({ runnerDirectory: RUNNER_ROOT, destinationDirectory: answererSource });
      context.resources.isolationPolicy = buildIsolation(context);
      await prepareIsolationVolumes({ policy: context.resources.isolationPolicy });
    },
    runIsolationProbe({ fingerprint, resources }) {
      return runIsolationProbe({ policy: resources.isolationPolicy, fingerprint });
    },
    async assertExecutionGates({ fingerprint, resources, egress, authenticated, isolation }) {
      if (authenticated?.authenticated !== true) throw new Error("authenticated model preflight did not authenticate");
      await assertFreshEgressProbe({ reportPath: egress.reportPath, policy: resources.egressPolicy, fingerprint });
      await assertFreshIsolationProbe({ reportPath: isolation.reportPath, policy: resources.isolationPolicy, fingerprint });
      isolationBinding({ policy: resources.isolationPolicy, fingerprint });
    },
    async deployAnswerer({ cell, prepared, resources }) {
      const policy = createAnswererSidecarPolicy({
        image: agentImage, agentNetwork: resources.internalNetwork, answererNetwork: resources.answererNetwork,
        proxyContainer: resources.proxyContainer, answererContainer: resources.answererContainer,
        answererVolume: resources.answererVolume, sourceDirectory: answererSource,
        model: plan.answererModel.modelID,
      });
      await deployAnswererSidecar({ policy, fixedContext: createAnswererContext(cell, prepared) });
      return createAnswererSidecarClient({ container: resources.answererContainer, configuration: { model: policy.model } });
    },
    createRecorder({ attempt }) {
      return createAttemptRecorder({ privateDirectory: attempt.privateDirectory, workspace: attempt.workspace });
    },
    deployOpenCode({ resources }) {
      return deployIsolatedOpenCodeController({
        policy: resources.isolationPolicy, agentContainer: resources.agentContainer, controllerContainer: resources.controllerContainer,
      });
    },
    createController({ resources }) {
      return createIsolatedOpenCodeController({ container: resources.controllerContainer, execute: executeIsolatedOpenCodeRequest });
    },
    runExperiment({ cell, prepared, controller, answerer, recorder, resources }) {
      const config = createExperimentConfig({
        taskVariant: cell.taskVariant,
        instructionCondition: cell.instructionCondition,
        taskPrompts: { Full: prepared.taskPrompt, Ambiguous: prepared.taskPrompt },
        answererConfiguration: answerer.configuration,
        executionLimitMs: settings.executionLimitMs,
        interactionLimit: settings.interactionLimit,
        answererRetryLimit: settings.answererRetryLimit,
      });
      return runWithAgentExitMonitor({
        agentContainer: resources.agentContainer,
        experiment: () => runInteractiveExperiment({
        client: controller.client, events: controller.events, directory: "/workspace",
        model: plan.agentModel, config, answerer, recorder,
        answererContext: { taskPrompt: prepared.taskPrompt, publicDocuments: [], reference: {} },
        versions: plan.versions,
        }),
      });
    },
    exportWorkspace({ resources }) {
      return exportIsolationWorkspace({ policy: resources.isolationPolicy });
    },
    async validateArtifact({ cell, attempt, prepared }) {
      const discovery = await discoverAndNormalizeSubmission(attempt.workspace);
      const { submissionPath } = discovery;
      const absolute = path.join(attempt.workspace, submissionPath);
      let validation = { valid: false, error: discovery.error };
      if (discovery.found) try {
        const info = await stat(absolute);
        if (!info.isFile()) throw new Error("_submission.csv is not a regular file");
        if (cell.track === "Custom") {
          validation = await validateTabularSubmission({ prepared, submission: absolute });
        } else {
        const rows = parseCsv(await readFile(absolute, "utf8"), submissionPath);
        const expected = cell.track === "Target" && cell.taskVariant === "Ambiguous"
          ? validateTargetSubmissionHeader(rows[0], prepared.manifest.id_column)
          : { valid: JSON.stringify(rows[0]) === JSON.stringify(prepared.manifest.submission_columns), error: "submission header disagrees with the selected package" };
        const packageCheck = preflightTaskPackage({ publicDirectory: prepared.publicSource, manifest: prepared.manifest });
        if (!expected.valid) throw new Error(expected.error);
        if (rows.length - 1 !== packageCheck.testRows) throw new Error("submission row count disagrees with test data");
        const ids = rows.slice(1).map((row) => row[0]);
        if (new Set(ids).size !== ids.length) throw new Error("submission IDs are not unique");
        if (ids.some((id, index) => id !== packageCheck.ids[index])) throw new Error("submission IDs do not exactly match test IDs in order");
        let textClassTarget = false;
        let textLabels = new Set();
        if (cell.track === "Target") {
          const train = parseCsv(await readFile(path.join(prepared.publicSource, "train.csv"), "utf8"), "train.csv");
          const columns = cell.taskVariant === "Ambiguous" ? ["val_1", "val_2"] : [prepared.manifest.target_column];
          const indexes = columns.map((column) => train[0].indexOf(column));
          if (indexes.every((index) => index >= 0) && train.length > 1) {
            textLabels = new Set(train.slice(1).flatMap((row) => indexes.map((index) => row[index])));
            textClassTarget = indexes.every((index) => {
              const values = train.slice(1).map((row) => row[index]?.trim());
              return values.every((value) => value && !Number.isFinite(Number(value)))
                && !values.every((value) => value === "True" || value === "False");
            });
          }
        }
        const rankedTextTarget = textClassTarget && /MPA@3/.test(prepared.taskPrompt ?? "")
          && /separated by spaces/.test(prepared.taskPrompt ?? "");
        for (let rowIndex = 1; rowIndex < rows.length; rowIndex += 1) {
          for (let columnIndex = 1; columnIndex < rows[rowIndex].length; columnIndex += 1) {
            const prediction = rows[rowIndex][columnIndex];
            if (cell.track === "Metric" && cell.taskID === "tweet-sentiment-extraction" && rows[0][columnIndex] === "selected_text") {
              if (prediction.trim() === "") throw new Error(`submission row ${rowIndex + 1} column selected_text must be non-empty text`);
            } else if (textClassTarget) {
              if (prediction.trim() === "") throw new Error(`submission row ${rowIndex + 1} column ${rows[0][columnIndex]} must be a non-empty class label`);
              if (rankedTextTarget) {
                const tokens = prediction.trim().split(/\s+/);
                if (tokens.length > 3 || tokens.some((token) => !textLabels.has(token))) {
                  throw new Error(`submission row ${rowIndex + 1} column ${rows[0][columnIndex]} must contain up to three public class labels`);
                }
              }
            } else if (cell.track === "Target" && cell.taskID === "spaceship-titanic" && cell.taskVariant === "Full" && rows[0][columnIndex] === "Transported" && (prediction === "True" || prediction === "False")) {
              continue;
            } else if (prediction.trim() === "" || !Number.isFinite(Number(prediction))) {
              throw new Error(`submission row ${rowIndex + 1} column ${rows[0][columnIndex]} must be a finite numeric value`);
            }
          }
        }
        validation = { valid: true, error: null };
        }
      } catch (error) { validation = { valid: false, error: error.message }; }
      const implementationPaths = (await readdir(attempt.workspace, { withFileTypes: true }))
        .filter((entry) => entry.isFile() && !["task.md", "_submission.csv", discovery.sourcePath, "opencode.json"].includes(entry.name))
        .map((entry) => entry.name);
      return { submissionPath, sourcePath: discovery.sourcePath, implementationPaths, validation };
    },
    async gradeArtifact({ cell, attempt, prepared, artifact }) {
      if (!artifact.validation.valid) return { status: "failed", rawScore: null, normalizedPenalty: null };
      const submission = path.join(attempt.workspace, artifact.submissionPath);
      if (cell.track === "Custom") throw new Error("Custom task adapters must provide gradeArtifact");
      if (cell.track === "Metric") {
        const output = runHost(evaluatorPython, [path.join(path.dirname(roots.metric), "grade_submission.py"), "--benchmark-dir", roots.metric, "--slug", cell.taskID, "--submission", submission]);
        const report = JSON.parse(output);
        return { status: report.error || report.valid_submission === false ? "failed" : "passed", rawScore: Number.isFinite(report.score) ? report.score : null, normalizedPenalty: null };
      }
      const releaseRoot = path.join(roots.target, "release", "tasks", cell.taskID);
      const answerFile = path.join(roots.target, "data", cell.taskID, "full", "test_answer.csv");
      let predictFile = submission;
      const targetColumn = prepared?.manifest?.target_column;
      if (typeof targetColumn !== "string" || targetColumn.trim() === "") {
        throw new Error(`Target grader metadata is missing the original target column for ${cell.taskID}`);
      }
      if (cell.taskVariant === "Ambiguous") {
        const rows = parseCsv(await readFile(submission, "utf8"));
        const graderIDColumn = prepared?.manifest?.grader_id_column;
        if (typeof graderIDColumn !== "string" || graderIDColumn.trim() === "") {
          throw new Error(`Target grader metadata is missing the Full ID column for ${cell.taskID}`);
        }
        rows[0][0] = graderIDColumn;
        rows[0][1] = targetColumn;
        predictFile = path.join(attempt.privateDirectory, "grader-submission.csv");
        await writeFile(predictFile, `${rows.map((row) => row.join(",")).join("\n")}\n`, { mode: 0o600 });
      }
      const outputRoot = path.join(attempt.privateDirectory, "grader");
      await mkdir(path.join(outputRoot, cell.taskID), { recursive: true });
      runHost(evaluatorPython, [path.join(releaseRoot, "eval.py"), "--answer_file", answerFile, "--predict_file", predictFile, "--path", outputRoot, "--name", cell.taskID, "--value", targetColumn]);
      const score = Number((await readFile(path.join(outputRoot, cell.taskID, "result.txt"), "utf8")).trim());
      return { status: Number.isFinite(score) ? "passed" : "failed", rawScore: Number.isFinite(score) ? score : null, normalizedPenalty: null };
    },
    async finalizeOutcome({ attempt, prepared, fingerprint, recorder, outcome }) {
      await writeFile(path.join(attempt.privateDirectory, "fingerprint.json"), `${JSON.stringify(fingerprint, null, 2)}\n`, { flag: "wx", mode: 0o600 });
      const recorded = await recorder.finalize(outcome);
      await writeFile(path.join(attempt.privateDirectory, "complete.json"), `${JSON.stringify({ status: "complete", requiredArtifacts: ["outcome.json", "observable-events.jsonl"] }, null, 2)}\n`, { flag: "wx", mode: 0o600 });
      try {
        await cleanupFinalizedInputCopies({ ...attempt, publicSource: prepared?.publicSource });
      } catch (error) {
        await writeFile(path.join(attempt.privateDirectory, "input-cleanup-error.json"), `${JSON.stringify({ status: "failed", error: error.code ?? error.message })}\n`, { mode: 0o600 }).catch(() => {});
      }
      return recorded;
    },
    async cleanupAttempt({ resources }) {
      if (!resources?.egressPolicy) return;
      return removeEgressResources({
        policy: resources.egressPolicy, workspaceVolume: resources.workspaceVolume, runtimeVolume: resources.runtimeVolume,
        credentialFile: resources.credentialFile,
        answerer: { container: resources.answererContainer, network: resources.answererNetwork, volume: resources.answererVolume },
        controller: { controllerContainer: resources.controllerContainer, agentContainer: resources.agentContainer },
      });
    },
  };
}

export function assertExecutionAllowed({ model, answererModel, network, auditedProxy, beforeAttempt = () => {} }) {
  const remoteComponent = [
    ["agent", model],
    ["answerer", answererModel],
  ].find(([, configuredModel]) => configuredModel?.access === "remote-api");
  if (remoteComponent) {
    if (network?.mode === "none" || auditedProxy?.endpointFiltering !== true) {
      throw new Error(`The configured ${remoteComponent[0]} model requires a remote API, but no audited endpoint-filtering proxy is configured; Runner execution is blocked before attempt allocation.`);
    }
  } else if (network?.mode !== "none") {
    throw new Error("Offline Runner smoke execution must retain network mode none.");
  }
  beforeAttempt();
}

function stable(value) {
  if (Array.isArray(value)) return value.map(stable);
  if (!value || typeof value !== "object") return value;
  return Object.fromEntries(Object.keys(value).sort().map((key) => [key, stable(value[key])]));
}

function exactFingerprint(candidate, fingerprint) {
  return candidate?.fingerprint
    && JSON.stringify(stable(candidate.fingerprint)) === JSON.stringify(stable(fingerprint))
    && candidate.outcome?.execution?.status === "completed";
}

function questionOutcome(experiment) {
  const exchanges = experiment?.exchanges ?? [];
  return {
    status: exchanges.length === 0 ? "none" : "completed",
    asked: exchanges.length,
    delivered: exchanges.length,
    cancelled: 0,
  };
}

export async function executeTaskRuns({ cells, operations, privateCredential }) {
  if (!Array.isArray(cells)) throw new TypeError("cells must be an array");
  if (!operations || typeof operations !== "object") throw new TypeError("operations must be an object");
  const required = [
    "preflightEvaluator",
    "allocateAttempt", "preparePackage", "stageWorkspace", "preflightPackage", "auditWorkspace",
    "createFingerprint", "findReusableAttempt", "allocateResources", "deployProxy", "runEgressProbe",
    "runAuthenticatedModelPreflight", "prepareIsolation", "runIsolationProbe", "assertExecutionGates",
    "deployAnswerer", "createRecorder", "deployOpenCode", "createController", "runExperiment",
    "exportWorkspace", "validateArtifact", "gradeArtifact", "finalizeOutcome", "cleanupAttempt",
  ];
  for (const name of required) if (typeof operations[name] !== "function") throw new TypeError(`operations.${name} must be a function`);
  await operations.preflightEvaluator({ cells });

  const outcomes = cells.map((cell) => ({ ...cell, status: "pending" }));
  for (let index = 0; index < cells.length; index += 1) {
    const cell = cells[index];
    let attempt;
    let controller;
    let cleanupContext;
    try {
      attempt = await operations.allocateAttempt(cell);
      const prepared = await operations.preparePackage({ cell, attempt });
      await operations.stageWorkspace({ cell, attempt, prepared });
      await operations.preflightPackage({ cell, attempt, prepared });
      const audit = await operations.auditWorkspace({ cell, attempt, prepared });
      if (audit?.ok !== true) throw new Error(`agent-visible workspace audit failed: ${(audit?.issues ?? []).join("; ")}`);
      const fingerprint = await operations.createFingerprint({ cell, attempt, prepared });
      const reusable = await operations.findReusableAttempt({ cell, attempt, fingerprint });
      if (exactFingerprint(reusable, fingerprint)) {
        outcomes[index] = { ...cell, status: "reused", attemptID: attempt.attemptID, reusedFrom: reusable.directory, ...reusable.outcome };
        continue;
      }
      const resources = await operations.allocateResources({ cell, attempt, prepared, fingerprint });
      const context = { cell, attempt, prepared, fingerprint, resources };
      cleanupContext = context;
      await operations.deployProxy({ ...context, privateCredential });
      const egress = await operations.runEgressProbe(context);
      const authenticated = await operations.runAuthenticatedModelPreflight({ ...context, privateCredential });
      await operations.prepareIsolation(context);
      const isolation = await operations.runIsolationProbe(context);
      await operations.assertExecutionGates({ ...context, egress, authenticated, isolation });
      const answerer = await operations.deployAnswerer(context);
      const recorder = await operations.createRecorder(context);
      await operations.deployOpenCode(context);
      controller = await operations.createController(context);
      let experiment;
      let processError = null;
      let controllerInfrastructureFailure = false;
      try {
        experiment = await operations.runExperiment({ ...context, controller, answerer, recorder });
      } catch (error) {
        if (error instanceof ControllerInfrastructureError || error?.code === "CONTROLLER_INFRASTRUCTURE_FAILURE") {
          controllerInfrastructureFailure = true;
          throw error;
        }
        processError = error;
        experiment = { status: "process_error", exchanges: [], finalText: null };
      } finally {
        if (!controllerInfrastructureFailure) await controller?.close?.();
        await operations.exportWorkspace(context);
      }
      const artifact = await operations.validateArtifact({ ...context, experiment });
      const grader = await operations.gradeArtifact({ ...context, artifact, controller: "private-host" });
      const execution = processError
        ? { status: "process_error", exitCode: processError.exitCode ?? null, signal: processError.signal ?? null }
        : { status: experiment.status === "limit_exhausted" ? "timed_out" : "completed", exitCode: null, signal: null };
      const outcome = {
        execution,
        questionAnswer: questionOutcome(experiment),
        artifact,
        grader,
        infrastructure: { status: "ok", detail: null },
        failure: { timeout: execution.status === "timed_out", infrastructure: false, detail: processError?.message ?? null },
        progressMessages: experiment.progressMessages ?? [],
        finalResponse: experiment.finalText ?? null,
      };
      const recorded = await operations.finalizeOutcome({ ...context, recorder, outcome });
      outcomes[index] = { ...cell, status: "completed", attemptID: attempt.attemptID, ...recorded };
    } catch (error) {
      outcomes[index] = {
        ...cell,
        attemptID: attempt?.attemptID,
        status: "infrastructure_failure",
        infrastructure: { status: "failed", detail: error.message },
        error: error.message,
      };
      return { status: "stopped", cells: outcomes };
    } finally {
      if (attempt) await operations.cleanupAttempt(cleanupContext ?? { cell, attempt });
    }
  }
  return { status: "completed", cells: outcomes };
}

export async function runLegacySmokeExample({
  environment = process.env,
  loadModelConfiguration = loadPrivateModelConfiguration,
  operationsFactory = createTaskOperations,
  executeRuns = executeTaskRuns,
  writeOutput = (value) => process.stdout.write(value),
} = {}) {
  const agentImage = environment.AMBIG_DS_AGENT_IMAGE;
  if (typeof agentImage !== "string" || !DIGEST_PIN.test(agentImage)) {
    throw new Error("AMBIG_DS_AGENT_IMAGE must identify the digest-pinned executable agent image");
  }
  const evaluatorPython = environment.AMBIG_DS_EVALUATOR_PYTHON;
  if (typeof evaluatorPython !== "string" || evaluatorPython.trim() === "") {
    throw new Error("AMBIG_DS_EVALUATOR_PYTHON must identify the explicit private-host evaluator Python executable");
  }
  const repositoryRoot = path.resolve(RUNNER_ROOT, "..", "..");
  const envFile = path.resolve(environment.AMBIG_DS_MODEL_ENV_FILE ?? path.join(repositoryRoot, ".env"));
  const privateRunsRoot = path.resolve(environment.AMBIG_DS_PRIVATE_RUNS ?? path.join(repositoryRoot, "RQ2", ".private", "interactive-runs"));
  const workspaceRoot = path.resolve(environment.AMBIG_DS_WORKSPACES ?? path.join(repositoryRoot, "RQ2", ".private", "interactive-workspaces"));
  const model = await loadModelConfiguration(envFile);
  const runPlan = createLegacySmokePlan(model.publicConfiguration);
  assertExecutionAllowed({
    model: runPlan.agentModel,
    answererModel: runPlan.answererModel,
    network: { mode: "restricted-proxy" },
    auditedProxy: { endpointFiltering: true },
  });
  const cells = buildLegacySmokeMatrix(runPlan);
  const operations = operationsFactory({
    repositoryRoot,
    privateRunsRoot,
    workspaceRoot,
    agentImage,
    proxyImage: environment.AMBIG_DS_PROXY_IMAGE,
    plan: runPlan,
    modelConfiguration: model.publicConfiguration,
    evaluatorPython,
  });
  const result = await executeRuns({ cells, operations, privateCredential: model.privateCredential });
  writeOutput(`${JSON.stringify({ plan: runPlan, result }, null, 2)}\n`);
  if (result.status !== "completed") process.exitCode = 2;
  return result;
}

