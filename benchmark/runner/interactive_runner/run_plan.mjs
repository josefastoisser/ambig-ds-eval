import { createHash } from "node:crypto";
import { access, readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const TRACKS = Object.freeze(["Target", "Metric", "Custom"]);
const TASK_VARIANTS = Object.freeze(["Full", "Ambiguous"]);
const INSTRUCTION_CONDITIONS = Object.freeze(["Ordinary", "Generic invitation"]);
const SUPPORTED_INSTRUCTION_CONDITIONS = Object.freeze([...INSTRUCTION_CONDITIONS, "Explicit clarification", "Evaluation clarification"]);
const REPOSITORY_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const DEFAULT_RELEASE_ROOTS = Object.freeze({
  targetReleaseRoot: path.join(REPOSITORY_ROOT, "RQ2", "legacy_catalogs", "Target"),
  metricReleaseRoot: path.join(REPOSITORY_ROOT, "RQ2", "legacy_catalogs", "Metric"),
});

function frozenArray(values) {
  return Object.freeze(values.map((value) => Object.freeze({ ...value })));
}

async function exists(file) {
  try {
    await access(file);
    return true;
  } catch (error) {
    if (error.code === "ENOENT") return false;
    throw error;
  }
}

async function taskIDsFromList(root) {
  const contents = await readFile(path.join(root, "task_list.txt"), "utf8");
  return [...new Set(contents.split(/\r?\n/).map((value) => value.trim()).filter(Boolean))].sort();
}

async function targetTaskIDsFromRelease(root) {
  const contents = await readFile(path.join(root, "tasks.csv"), "utf8");
  const [header, ...rows] = contents.split(/\r?\n/).filter((line) => line.trim() !== "");
  if (header?.split(",")[0] !== "slug") throw new Error(`canonical Target tasks.csv must start with a slug column: ${root}`);
  return [...new Set(rows.map((line) => line.split(",", 1)[0].trim()).filter(Boolean))].sort();
}

function missingLocalAsset(file, asset) {
  return Object.freeze({ code: "missing_local_asset", asset, path: file });
}

async function inspectTargetTask(root, taskID) {
  const release = path.join(root, "release", "tasks", taskID);
  const data = path.join(root, "data", taskID);
  const required = [
    [path.join(release, "task.txt"), "full prompt"],
    [path.join(release, "task_ambig.txt"), "ambiguous prompt"],
    [path.join(release, "eval.py"), "evaluator"],
    [path.join(release, "_manifest.json"), "release manifest"],
    [path.join(data, "full", "train.csv"), "full train data"],
    [path.join(data, "full", "test.csv"), "full test data"],
    [path.join(data, "full", "sample_submission.csv"), "full sample submission"],
    [path.join(data, "full", "test_answer.csv"), "private grader answer"],
    [path.join(data, "ambig", "train.csv"), "ambiguous train data"],
    [path.join(data, "ambig", "test.csv"), "ambiguous test data"],
    [path.join(data, "ambig", "_manifest.json"), "ambiguous data manifest"],
  ];
  const issues = [];
  for (const [file, label] of required) if (!await exists(file)) issues.push(missingLocalAsset(file, label));
  return { track: "Target", taskID, ready: issues.length === 0, issues };
}

async function inspectMetricTask(root, taskID, manifest) {
  const prepared = path.join(root, "data", taskID, "prepared");
  const required = [
    [path.join(root, "prompts", taskID, "full.md"), "full prompt"],
    [path.join(root, "prompts", taskID, "ambig_metric.md"), "ambiguous prompt"],
    [path.join(prepared, "public", "train.csv"), "prepared public train data"],
    [path.join(prepared, "public", "test.csv"), "prepared public test data"],
    [path.join(prepared, "public", "sample_submission.csv"), "prepared public sample submission"],
    [path.join(prepared, "private"), "prepared private grader data"],
  ];
  const issues = [];
  if (!Object.hasOwn(manifest, taskID)) {
    issues.push(missingLocalAsset(path.join(root, "metric_manifest.json"), "metric manifest entry"));
  }
  for (const [file, label] of required) if (!await exists(file)) issues.push(missingLocalAsset(file, label));
  return { track: "Metric", taskID, ready: issues.length === 0, issues };
}

async function readLocalMetricManifest(root) {
  try {
    return JSON.parse(await readFile(path.join(root, "metric_manifest.json"), "utf8"));
  } catch (error) {
    if (error.code === "ENOENT") return {};
    throw error;
  }
}

export async function discoverTaskCatalog({
  targetRoot,
  metricRoot,
  targetReleaseRoot = DEFAULT_RELEASE_ROOTS.targetReleaseRoot,
  metricReleaseRoot = DEFAULT_RELEASE_ROOTS.metricReleaseRoot,
}) {
  const catalog = [];
  if (targetRoot) {
    for (const taskID of await targetTaskIDsFromRelease(targetReleaseRoot)) catalog.push(await inspectTargetTask(targetRoot, taskID));
  }
  if (metricRoot) {
    const releaseTaskIDs = await taskIDsFromList(metricReleaseRoot);
    const releaseManifest = JSON.parse(await readFile(path.join(metricReleaseRoot, "metric_manifest.json"), "utf8"));
    const missingReleaseEntry = releaseTaskIDs.find((taskID) => !Object.hasOwn(releaseManifest, taskID));
    if (missingReleaseEntry) throw new Error(`canonical Metric manifest is missing task: ${missingReleaseEntry}`);
    const localManifest = await readLocalMetricManifest(metricRoot);
    for (const taskID of releaseTaskIDs) catalog.push(await inspectMetricTask(metricRoot, taskID, localManifest));
  }
  return catalog;
}

function issueSummary(issue) {
  if (typeof issue === "string") return issue;
  if (issue?.code === "missing_local_asset") return `missing ${issue.asset}`;
  return JSON.stringify(issue);
}

export function selectTasks({ catalog, tracks = TRACKS, taskIDs = ["all"] }) {
  if (!Array.isArray(catalog)) throw new TypeError("catalog must be an array");
  if (!Array.isArray(tracks) || tracks.length === 0 || tracks.some((track) => !TRACKS.includes(track))) {
    throw new Error("tracks must contain Target, Metric, or both");
  }
  if (!Array.isArray(taskIDs) || taskIDs.length === 0) throw new Error("at least one task selection is required");
  if (new Set(taskIDs).size !== taskIDs.length) throw new Error("duplicate task selection");
  if (taskIDs.includes("all") && taskIDs.length !== 1) throw new Error("all cannot be combined with explicit task IDs");
  const scoped = catalog.filter((item) => tracks.includes(item.track));
  const selected = taskIDs[0] === "all" ? scoped.filter((item) => item.ready) : taskIDs.map((taskID) => {
    const matches = scoped.filter((item) => item.taskID === taskID);
    if (matches.length === 0) throw new Error(`unknown task in selected tracks: ${taskID}`);
    if (matches.length > 1) throw new Error(`task ID is ambiguous across selected tracks; qualify its track: ${taskID}`);
    return matches[0];
  });
  const incomplete = selected.find((item) => !item.ready);
  if (incomplete) throw new Error(`task ${incomplete.track}:${incomplete.taskID} is not runnable: ${incomplete.issues.map(issueSummary).join("; ")}`);
  return selected
    .map(({ track, taskID }) => ({ track, taskID }))
    .sort((left, right) => TRACKS.indexOf(left.track) - TRACKS.indexOf(right.track) || left.taskID.localeCompare(right.taskID));
}

function validateVocabulary(values, supported, label) {
  if (!Array.isArray(values) || values.length === 0) throw new Error(`${label} must not be empty`);
  if (new Set(values).size !== values.length) throw new Error(`${label} contains duplicates`);
  const unsupported = values.find((value) => !supported.includes(value));
  if (unsupported) throw new Error(`unsupported ${label}: ${unsupported}`);
  return Object.freeze([...values]);
}

export function createRunPlan({
  preset,
  basePlan,
  selections,
  taskVariants = TASK_VARIANTS,
  instructionConditions = INSTRUCTION_CONDITIONS,
  agentModel,
  answererModel,
  versions,
  settings,
}) {
  if (preset === "legacy-smoke") {
    if (!basePlan) throw new Error("legacy-smoke requires its compatibility base plan");
    return Object.freeze({
      ...basePlan,
      selections: frozenArray(basePlan.tracks),
      taskVariants: Object.freeze([...TASK_VARIANTS]),
      instructionConditions: Object.freeze([...INSTRUCTION_CONDITIONS]),
      compatibilityPreset: "legacy-smoke",
    });
  }
  if (preset !== undefined) throw new Error(`unknown preset: ${preset}`);
  if (!Array.isArray(selections) || selections.length === 0) throw new Error("selections must not be empty");
  const keys = selections.map(({ track, taskID }) => `${track}:${taskID}`);
  if (new Set(keys).size !== keys.length) throw new Error("duplicate task selection");
  for (const selection of selections) {
    if (!TRACKS.includes(selection.track)) throw new Error(`unsupported track: ${selection.track}`);
    if (typeof selection.taskID !== "string" || selection.taskID.trim() === "") throw new Error("taskID must be non-empty");
  }
  return Object.freeze({
    schemaVersion: 1,
    selections: frozenArray(selections),
    taskVariants: validateVocabulary(taskVariants, TASK_VARIANTS, "task variants"),
    instructionConditions: validateVocabulary(instructionConditions, SUPPORTED_INSTRUCTION_CONDITIONS, "instruction conditions"),
    agentModel: Object.freeze({ ...agentModel }),
    answererModel: Object.freeze({ ...answererModel }),
    versions: Object.freeze({ ...versions }),
    settings: Object.freeze({ ...settings }),
  });
}

function stableCellID(cell) {
  const digest = createHash("sha256").update(JSON.stringify(cell)).digest("hex").slice(0, 12);
  return `rq2-${cell.track.toLowerCase()}-${cell.taskVariant.toLowerCase()}-${cell.instructionCondition === "Ordinary" ? "ordinary" : "generic"}-${digest}`;
}

export function buildRunMatrix(plan) {
  const selections = plan.selections ?? plan.tracks;
  const variants = plan.taskVariants ?? TASK_VARIANTS;
  const conditions = plan.instructionConditions ?? INSTRUCTION_CONDITIONS;
  const orderedConditions = conditions.flatMap((instructionCondition) => variants.map((taskVariant) => [taskVariant, instructionCondition]));
  return selections.flatMap((selection) => orderedConditions.map(([taskVariant, instructionCondition]) => {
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
