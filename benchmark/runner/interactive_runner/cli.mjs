#!/usr/bin/env node
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import { loadPrivateModelConfiguration } from "./egress_proxy.mjs";
import {
  assertExecutionAllowed,
  createTaskOperations,
  LEGACY_SMOKE_PLAN,
  DEFAULT_RUNTIME_CONFIG,
  executeTaskRuns,
} from "./execution.mjs";
import { buildRunMatrix, createRunPlan, discoverTaskCatalog, selectTasks } from "./run_plan.mjs";

const RUNNER_ROOT = path.dirname(fileURLToPath(import.meta.url));
const DIGEST_PIN = /@sha256:[0-9a-f]{64}$/;

function takeValue(argv, index, option) {
  const value = argv[index + 1];
  if (value === undefined || value.startsWith("--")) throw new Error(`${option} requires a value`);
  return value;
}

function unique(values, label) {
  if (new Set(values).size !== values.length) throw new Error(`duplicate ${label}`);
  return values;
}

export function parseCLIArguments(argv) {
  const parsed = {
    tracks: [], taskIDs: [], taskVariants: [], instructionConditions: [],
    targetRoot: null, metricRoot: null, privateRunsRoot: null, workspaceRoot: null,
    mode: "run", preset: null, model: null,
  };
  for (let index = 0; index < argv.length; index += 1) {
    const option = argv[index];
    if (["--track", "--task", "--variant", "--condition", "--target-root", "--metric-root", "--package-root", "--private-runs-root", "--workspace-root", "--preset", "--model"].includes(option)) {
      const value = takeValue(argv, index, option);
      index += 1;
      if (option === "--track") parsed.tracks.push(...(value === "all" ? ["Target", "Metric"] : [value]));
      else if (option === "--task") parsed.taskIDs.push(value);
      else if (option === "--variant") parsed.taskVariants.push(...(value === "all" ? ["Full", "Ambiguous"] : [value]));
      else if (option === "--condition") parsed.instructionConditions.push(...(value === "all" ? ["Ordinary", "Generic invitation"] : [value.replace("Generic-invitation", "Generic invitation").replace("Explicit-clarification", "Explicit clarification").replace("Evaluation-clarification", "Evaluation clarification")]));
      else if (option === "--target-root") parsed.targetRoot = value;
      else if (option === "--metric-root") parsed.metricRoot = value;
      else if (option === "--package-root") parsed.packageRoot = value;
      else if (option === "--private-runs-root") parsed.privateRunsRoot = value;
      else if (option === "--workspace-root") parsed.workspaceRoot = value;
      else if (option === "--model") {
        if (parsed.model !== null) throw new Error("duplicate --model option");
        if (value.trim() === "") throw new Error("--model must be non-empty");
        parsed.model = value;
      }
      else parsed.preset = value;
    } else if (["--list", "--dry-run", "--preflight-only"].includes(option)) {
      if (parsed.mode !== "run") throw new Error("choose only one of --list, --dry-run, or --preflight-only");
      parsed.mode = option.slice(2);
    } else throw new Error(`unknown option: ${option}`);
  }
  if (parsed.packageRoot) {
    if (parsed.preset || parsed.targetRoot || parsed.metricRoot || parsed.tracks.some(track => track !== "Custom")) throw new Error("custom package mode cannot mix with benchmark tracks or preset");
    parsed.tracks = ["Custom"];
    if (parsed.taskVariants.length === 0) parsed.taskVariants = ["Full"];
    if (parsed.instructionConditions.length === 0) parsed.instructionConditions = ["Ordinary"];
    if (parsed.taskVariants.length !== 1 || !["Full", "Ambiguous"].includes(parsed.taskVariants[0]) || parsed.instructionConditions.some(condition => !["Ordinary", "Generic invitation", "Explicit clarification", "Evaluation clarification"].includes(condition))) throw new Error("custom package mode requires one of Full or Ambiguous with a supported condition");
  }
  if (parsed.tracks.length === 0) parsed.tracks = ["Target", "Metric"];
  if (parsed.taskIDs.length === 0) parsed.taskIDs = ["all"];
  if (parsed.taskVariants.length === 0) parsed.taskVariants = ["Full", "Ambiguous"];
  if (parsed.instructionConditions.length === 0) parsed.instructionConditions = ["Ordinary", "Generic invitation"];
  unique(parsed.tracks, "track selection");
  unique(parsed.taskIDs, "task selection");
  unique(parsed.taskVariants, "variant selection");
  unique(parsed.instructionConditions, "condition selection");
  if (parsed.taskIDs.includes("all") && parsed.taskIDs.length > 1) throw new Error("all cannot be combined with explicit task IDs");
  for (const track of parsed.tracks) if (!["Target", "Metric", "Custom"].includes(track)) throw new Error(`unsupported track: ${track}`);
  for (const variant of parsed.taskVariants) if (!["Full", "Ambiguous"].includes(variant)) throw new Error(`unsupported variant: ${variant}`);
  for (const condition of parsed.instructionConditions) if (!["Ordinary", "Generic invitation", "Explicit clarification", "Evaluation clarification"].includes(condition)) throw new Error(`unsupported condition: ${condition}`);
  if (parsed.preset !== null && parsed.preset !== "legacy-smoke") throw new Error(`unknown preset: ${parsed.preset}`);
  return parsed;
}

function resolveOptions(options, defaults) {
  return {
    ...options,
    targetRoot: path.resolve(options.targetRoot ?? defaults.targetRoot),
    metricRoot: path.resolve(options.metricRoot ?? defaults.metricRoot),
    ...(options.packageRoot ? { packageRoot: path.resolve(options.packageRoot) } : {}),
    privateRunsRoot: path.resolve(options.privateRunsRoot ?? defaults.privateRunsRoot),
    workspaceRoot: path.resolve(options.workspaceRoot ?? defaults.workspaceRoot),
  };
}

function runtimePlan({ options, selections, publicConfiguration, environment }) {
  const modelID = options.model ?? publicConfiguration?.model;
  const rawLimit = environment.AMBIG_DS_EXECUTION_LIMIT_MS;
  if (rawLimit !== undefined && (!/^[1-9]\d*$/.test(rawLimit) || !Number.isSafeInteger(Number(rawLimit)))) {
    throw new Error("AMBIG_DS_EXECUTION_LIMIT_MS must be a positive safe integer in milliseconds");
  }
  const settings = rawLimit === undefined ? DEFAULT_RUNTIME_CONFIG.settings
    : { ...DEFAULT_RUNTIME_CONFIG.settings, executionLimitMs: Number(rawLimit) };
  if (options.preset === "legacy-smoke") {
    const basePlan = modelID ? Object.freeze({
      ...LEGACY_SMOKE_PLAN,
      agentModel: Object.freeze({ providerID: "custom", modelID, access: "remote-api" }),
      answererModel: Object.freeze({ providerID: "custom", modelID, access: "remote-api" }),
    }) : LEGACY_SMOKE_PLAN;
    return createRunPlan({ preset: "legacy-smoke", basePlan: { ...basePlan, settings } });
  }
  const model = { providerID: "custom", modelID: modelID ?? DEFAULT_RUNTIME_CONFIG.agentModel.modelID, access: "remote-api" };
  return createRunPlan({
    selections,
    taskVariants: options.taskVariants,
    instructionConditions: options.instructionConditions,
    agentModel: model,
    answererModel: model,
    versions: DEFAULT_RUNTIME_CONFIG.versions,
    settings,
  });
}

export async function executeCLI({
  argv = process.argv.slice(2),
  environment = process.env,
  discoverCatalog = discoverTaskCatalog,
  loadModelConfiguration = loadPrivateModelConfiguration,
  operationsFactory = createTaskOperations,
  executeRun = executeTaskRuns,
  writeOutput = (value) => process.stdout.write(value),
  defaults,
} = {}) {
  const repositoryRoot = path.resolve(RUNNER_ROOT, "..", "..");
  const resolvedDefaults = defaults ?? {
    targetRoot: path.join(repositoryRoot, "RQ2", "legacy_packages", "Target"),
    metricRoot: path.join(repositoryRoot, "RQ2", "legacy_packages", "Metric"),
    privateRunsRoot: path.join(repositoryRoot, "RQ2", ".private", "interactive-runs"),
    workspaceRoot: path.join(repositoryRoot, "RQ2", ".private", "interactive-workspaces"),
  };
  const options = resolveOptions(parseCLIArguments(argv), resolvedDefaults);
  if (environment.AMBIG_DS_EVALUATION_CLARIFICATION !== undefined) {
    if (environment.AMBIG_DS_EVALUATION_CLARIFICATION !== "1" || options.instructionConditions.length !== 1 || options.instructionConditions[0] !== "Explicit clarification") {
      throw new Error("Evaluation clarification compatibility requires only Explicit clarification and a value of 1");
    }
    options.instructionConditions = ["Evaluation clarification"];
  }
  if (options.packageRoot && discoverCatalog === discoverTaskCatalog) {
    throw new Error("Custom packages require a task adapter with its catalog and grading hooks");
  }
  const catalog = options.packageRoot
    ? await discoverCatalog({ packageRoot: options.packageRoot })
    : await discoverCatalog({ targetRoot: options.targetRoot, metricRoot: options.metricRoot });
  if (options.mode === "list") {
    const tasks = catalog.filter((task) => options.tracks.includes(task.track));
    const result = { mode: "list", tasks };
    writeOutput(`${JSON.stringify(result, null, 2)}\n`);
    return result;
  }
  const selections = options.preset === "legacy-smoke"
    ? LEGACY_SMOKE_PLAN.tracks.map(({ track, taskID }) => ({ track, taskID }))
    : selectTasks({ catalog, tracks: options.tracks, taskIDs: options.taskIDs });
  if (options.preset === "legacy-smoke") selectTasks({ catalog, tracks: ["Target", "Metric"], taskIDs: selections.map(({ taskID }) => taskID) });
  if (options.mode === "dry-run") {
    const plan = runtimePlan({ options, selections, environment });
    const result = { mode: "dry-run", plan, cells: buildRunMatrix(plan) };
    writeOutput(`${JSON.stringify(result, null, 2)}\n`);
    return result;
  }

  const agentImage = environment.AMBIG_DS_AGENT_IMAGE;
  if (typeof agentImage !== "string" || !DIGEST_PIN.test(agentImage)) throw new Error("AMBIG_DS_AGENT_IMAGE must identify the digest-pinned executable agent image");
  const evaluatorPython = environment.AMBIG_DS_EVALUATOR_PYTHON;
  if (typeof evaluatorPython !== "string" || evaluatorPython.trim() === "") throw new Error("AMBIG_DS_EVALUATOR_PYTHON must identify the explicit private-host evaluator Python executable");
  const envFile = path.resolve(environment.AMBIG_DS_MODEL_ENV_FILE ?? path.join(repositoryRoot, ".env"));
  const model = await loadModelConfiguration(envFile);
  const publicConfiguration = { ...model.publicConfiguration, model: options.model ?? model.publicConfiguration.model };
  const plan = runtimePlan({ options, selections, publicConfiguration, environment });
  const cells = buildRunMatrix(plan);
  assertExecutionAllowed({
    model: plan.agentModel,
    answererModel: plan.answererModel,
    network: { mode: "restricted-proxy" },
    auditedProxy: { endpointFiltering: true },
  });
  const operations = operationsFactory({
    repositoryRoot,
    targetBenchmarkRoot: options.targetRoot,
    metricBenchmarkRoot: options.metricRoot,
    packageRoot: options.packageRoot,
    privateRunsRoot: options.privateRunsRoot,
    workspaceRoot: options.workspaceRoot,
    agentImage,
    proxyImage: environment.AMBIG_DS_PROXY_IMAGE,
    plan,
    modelConfiguration: publicConfiguration,
    evaluatorPython,
  });
  if (options.mode === "preflight-only") {
    const report = await operations.preflightEvaluator({ cells });
    const result = { mode: "preflight-only", plan, cells, report };
    writeOutput(`${JSON.stringify(result, null, 2)}\n`);
    return result;
  }
  const execution = await executeRun({ cells, operations, privateCredential: model.privateCredential });
  const result = { mode: "run", plan, result: execution };
  writeOutput(`${JSON.stringify(result, null, 2)}\n`);
  if (execution.status !== "completed") process.exitCode = 2;
  return result;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  executeCLI().catch((error) => {
    console.error(error.message);
    process.exitCode = 2;
  });
}
