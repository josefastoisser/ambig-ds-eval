import assert from "node:assert/strict";
import { chmod, mkdtemp, mkdir, readFile, readdir, rm, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import { ControllerInfrastructureError } from "../isolation.mjs";
import { stagePublicWorkspace } from "../package.mjs";
import * as executionEngine from "../execution.mjs";
import {
  assertExecutionAllowed,
  buildLegacySmokeMatrix,
  createAnswererContext,
  createTaskOperations,
  runLegacySmokeExample,
  LEGACY_SMOKE_PLAN,
  executeTaskRuns,
} from "../execution.mjs";

// The model gateway is never defaulted by the runner; tests supply a reserved example host.
process.env.OPENAI_BASE_URL = "https://gateway.example.test/v1";

async function cleanupFixture(t) {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-input-cleanup-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const attempt = { workspace: path.join(root, "workspace"), privateDirectory: path.join(root, "private") };
  const prepared = { publicSource: path.join(root, "public") };
  await mkdir(prepared.publicSource);
  for (const name of ["train.csv", "test.csv", "sample_submission.csv"]) {
    await writeFile(path.join(prepared.publicSource, name), "id,value\n1,2\n");
  }
  await stagePublicWorkspace({ ...attempt, ...prepared, taskText: "Predict.", privateMetadata: {} });
  const operations = createTaskOperations({ repositoryRoot: root, privateRunsRoot: path.join(root, "runs"), workspaceRoot: path.join(root, "workspaces"), evaluatorPython: process.execPath });
  const recorder = await operations.createRecorder({ attempt });
  const outcome = {
    execution: { status: "completed", exitCode: 0, signal: null },
    questionAnswer: { status: "none", asked: 0, delivered: 0, cancelled: 0 },
    artifact: { submissionPath: "_submission.csv", implementationPaths: ["model.py"], validation: { valid: true, error: null } },
    grader: { status: "passed", rawScore: 1, normalizedPenalty: null },
    failure: { timeout: false, infrastructure: false, detail: null },
  };
  await writeFile(path.join(attempt.workspace, "_submission.csv"), "id,value\n1,3\n");
  await writeFile(path.join(attempt.workspace, "model.py"), "prediction = 3\n");
  return { root, attempt, prepared, operations, recorder, outcome, fingerprint: { sha256: "fixture" } };
}

test("Runner automatically removes only unchanged input copies after passed or failed grading", async (t) => {
  for (const status of ["passed", "failed"]) {
    const context = await cleanupFixture(t);
    const { attempt, prepared, operations, outcome } = context;
    outcome.grader.status = status;
    await writeFile(path.join(attempt.workspace, "data", "test.csv"), "id,value\n1,9\n");
    await writeFile(path.join(attempt.workspace, "data", "predictions.csv"), "agent output");
    await operations.finalizeOutcome(context);
    await assert.rejects(readFile(path.join(attempt.workspace, "data", "train.csv")), /ENOENT/);
    await assert.rejects(readFile(path.join(attempt.workspace, "data", "sample_submission.csv")), /ENOENT/);
    assert.equal(await readFile(path.join(attempt.workspace, "data", "test.csv"), "utf8"), "id,value\n1,9\n");
    assert.equal(await readFile(path.join(attempt.workspace, "data", "predictions.csv"), "utf8"), "agent output");
    assert.equal(await readFile(path.join(attempt.workspace, "task.md"), "utf8"), "Predict.\n");
    assert.equal(await readFile(path.join(prepared.publicSource, "train.csv"), "utf8"), "id,value\n1,2\n");
    assert.equal(await readFile(path.join(attempt.privateDirectory, "artifacts", "model.py"), "utf8"), "prediction = 3\n");
    assert.equal(JSON.parse(await readFile(path.join(attempt.privateDirectory, "outcome.json"))).grader.status, status);
    const receipt = JSON.parse(await readFile(path.join(attempt.privateDirectory, "input-cleanup.json")));
    assert.deepEqual(receipt.deleted.map(file => file.path).sort(), ["data/sample_submission.csv", "data/train.csv"]);
  }
});

test("Runner retains inputs when grading is unfinished or infrastructure failed", async (t) => {
  for (const failure of ["not_run", "infrastructure"]) {
    const context = await cleanupFixture(t);
    if (failure === "not_run") context.outcome.grader.status = "not_run";
    else context.outcome.failure.infrastructure = true;
    await context.operations.finalizeOutcome(context);
    assert.equal(await readFile(path.join(context.attempt.workspace, "data", "train.csv"), "utf8"), "id,value\n1,2\n");
  }
});

test("Runner input cleanup rejects traversal and linked parents and preserves missing or changed originals", async (t) => {
  const context = await cleanupFixture(t);
  const { root, attempt, prepared, operations } = context;
  const controlPath = path.join(attempt.privateDirectory, "control.json");
  const control = JSON.parse(await readFile(controlPath));
  const train = control.stagedFiles.find(file => file.path === "data/train.csv");
  await mkdir(path.join(root, "outside"));
  await writeFile(path.join(root, "outside", "train.csv"), "id,value\n1,2\n");
  await mkdir(path.join(prepared.publicSource, "linked"));
  await writeFile(path.join(prepared.publicSource, "linked", "train.csv"), "id,value\n1,2\n");
  await symlink(path.join(root, "outside"), path.join(attempt.workspace, "data", "linked"));
  control.stagedFiles.push({ ...train, path: "data/linked/train.csv" }, { ...train, path: "data/../../outside/train.csv" });
  await writeFile(controlPath, JSON.stringify(control));
  await rm(path.join(prepared.publicSource, "sample_submission.csv"));
  await writeFile(path.join(prepared.publicSource, "test.csv"), "id,value\n1,8\n");
  await operations.finalizeOutcome(context);
  assert.equal(await readFile(path.join(root, "outside", "train.csv"), "utf8"), "id,value\n1,2\n");
  assert.equal(await readFile(path.join(attempt.workspace, "data", "sample_submission.csv"), "utf8"), "id,value\n1,2\n");
  assert.equal(await readFile(path.join(attempt.workspace, "data", "test.csv"), "utf8"), "id,value\n1,2\n");
  await assert.rejects(readFile(path.join(attempt.workspace, "data", "train.csv")), /ENOENT/);
});

test("Runner input cleanup preserves declared artifacts even when they match staged input bytes", async (t) => {
  const context = await cleanupFixture(t);
  context.outcome.artifact.submissionPath = "data/sample_submission.csv";
  await context.operations.finalizeOutcome(context);
  assert.equal(await readFile(path.join(context.attempt.workspace, "data", "sample_submission.csv"), "utf8"), "id,value\n1,2\n");
  await assert.rejects(readFile(path.join(context.attempt.workspace, "data", "train.csv")), /ENOENT/);
});

test("Runner input cleanup fails closed without changing a finalized grade when its inventory is invalid", async (t) => {
  const context = await cleanupFixture(t);
  await writeFile(path.join(context.attempt.privateDirectory, "control.json"), JSON.stringify({ stagedFiles: null }));
  const recorded = await context.operations.finalizeOutcome(context);
  assert.equal(recorded.grader.status, "passed");
  assert.equal(await readFile(path.join(context.attempt.workspace, "data", "train.csv"), "utf8"), "id,value\n1,2\n");
  const error = JSON.parse(await readFile(path.join(context.attempt.privateDirectory, "input-cleanup-error.json")));
  assert.equal(error.status, "failed");
  assert.match(error.error, /staged-file inventory/);
});

test("Runner supplies the answerer with complete private task context", () => {
  const cell = { taskID: "task", taskVariant: "Ambiguous" };
  const prepared = {
    taskPrompt: "Which target should be predicted?",
    manifest: { true_target_column_in_ambig: "val_1", decoy_column_in_ambig: "val_2" },
  };

  assert.deepEqual(createAnswererContext(cell, prepared), {
    taskID: "task",
    taskVariant: "Ambiguous",
    taskPrompt: "Which target should be predicted?",
    publicDocuments: [],
    reference: { true_target_column_in_ambig: "val_1", decoy_column_in_ambig: "val_2" },
  });
});

test("Runner normalizes established submission aliases without deleting agent output", async (t) => {
  for (const alias of ["submission.csv", "predictions.csv", "preds.csv"]) {
    const workspace = await mkdtemp(path.join(tmpdir(), "ambig-rq2-alias-"));
    t.after(() => rm(workspace, { recursive: true, force: true }));
    const content = `id,prediction\n1,${alias.length}\n`;
    await writeFile(path.join(workspace, alias), content);

    const discovery = await executionEngine.discoverAndNormalizeSubmission(workspace);

    assert.deepEqual(discovery, {
      submissionPath: "_submission.csv",
      sourcePath: alias,
      found: true,
      error: null,
    });
    assert.equal(await readFile(path.join(workspace, alias), "utf8"), content);
    assert.equal(await readFile(path.join(workspace, "_submission.csv"), "utf8"), content);
  }
});

test("Runner submission discovery gives the canonical name precedence over aliases", async (t) => {
  const workspace = await mkdtemp(path.join(tmpdir(), "ambig-rq2-precedence-"));
  t.after(() => rm(workspace, { recursive: true, force: true }));
  await writeFile(path.join(workspace, "_submission.csv"), "id,prediction\n1,canonical\n");
  await writeFile(path.join(workspace, "submission.csv"), "id,prediction\n1,alias\n");

  const discovery = await executionEngine.discoverAndNormalizeSubmission(workspace);

  assert.equal(discovery.sourcePath, "_submission.csv");
  assert.equal(await readFile(path.join(workspace, "_submission.csv"), "utf8"), "id,prediction\n1,canonical\n");
});

test("Runner normalizes accepted data/ aliases while preserving source provenance", async (t) => {
  for (const alias of ["_submission.csv", "submission.csv", "predictions.csv", "preds.csv"]) {
    const workspace = await mkdtemp(path.join(tmpdir(), "ambig-rq2-data-alias-"));
    t.after(() => rm(workspace, { recursive: true, force: true }));
    await mkdir(path.join(workspace, "data"));
    const content = `id,prediction\n1,${alias.length}\n`;
    await writeFile(path.join(workspace, "data", alias), content);

    const discovery = await executionEngine.discoverAndNormalizeSubmission(workspace);

    assert.deepEqual(discovery, { submissionPath: "_submission.csv", sourcePath: `data/${alias}`, found: true, error: null });
    assert.equal(await readFile(path.join(workspace, "data", alias), "utf8"), content);
    assert.equal(await readFile(path.join(workspace, "_submission.csv"), "utf8"), content);
  }
});

test("Runner prefers top-level accepted names then data/ accepted names over fallback CSVs", async (t) => {
  const workspace = await mkdtemp(path.join(tmpdir(), "ambig-rq2-data-precedence-"));
  t.after(() => rm(workspace, { recursive: true, force: true }));
  await mkdir(path.join(workspace, "data"));
  await writeFile(path.join(workspace, "model-output.csv"), "fallback");
  await writeFile(path.join(workspace, "data", "submission.csv"), "data alias");
  await writeFile(path.join(workspace, "data", "preds.csv"), "lower data alias");
  await writeFile(path.join(workspace, "data", "sample_submission.csv"), "sample");
  assert.equal((await executionEngine.discoverAndNormalizeSubmission(workspace)).sourcePath, "data/submission.csv");
  await rm(path.join(workspace, "_submission.csv"));
  await writeFile(path.join(workspace, "preds.csv"), "top alias");
  assert.equal((await executionEngine.discoverAndNormalizeSubmission(workspace)).sourcePath, "preds.csv");
  assert.equal(await readFile(path.join(workspace, "_submission.csv"), "utf8"), "top alias");
});

test("Runner never discovers staged samples, arbitrary data/ CSVs, or linked data/ paths", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-data-safety-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const workspace = path.join(root, "workspace");
  await mkdir(path.join(workspace, "data"), { recursive: true });
  await writeFile(path.join(root, "outside.csv"), "private");
  await writeFile(path.join(workspace, "data", "sample_submission.csv"), "sample");
  await writeFile(path.join(workspace, "data", "private.csv"), "private");
  await symlink(path.join(root, "outside.csv"), path.join(workspace, "data", "submission.csv"));
  assert.equal((await executionEngine.discoverAndNormalizeSubmission(workspace)).found, false);
  await rm(path.join(workspace, "data", "submission.csv"));
  await rm(path.join(workspace, "data"), { recursive: true });
  await symlink(root, path.join(workspace, "data"));
  await writeFile(path.join(root, "submission.csv"), "private alias");
  assert.equal((await executionEngine.discoverAndNormalizeSubmission(workspace)).found, false);
  await assert.rejects(readFile(path.join(workspace, "_submission.csv"), "utf8"), /ENOENT/);
});

test("Runner does not overwrite an existing linked canonical destination", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-destination-safety-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const workspace = path.join(root, "workspace");
  await mkdir(path.join(workspace, "data"), { recursive: true });
  await writeFile(path.join(root, "outside.csv"), "private");
  await symlink(path.join(root, "outside.csv"), path.join(workspace, "_submission.csv"));
  await writeFile(path.join(workspace, "data", "submission.csv"), "agent result");
  const discovery = await executionEngine.discoverAndNormalizeSubmission(workspace);
  assert.equal(discovery.found, false);
  assert.equal(await readFile(path.join(root, "outside.csv"), "utf8"), "private");
});

test("Runner validates a data/ submission from the canonical copy and retains its original sourcePath", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-data-validation-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const publicSource = path.join(root, "public");
  const workspace = path.join(root, "workspace");
  await mkdir(publicSource);
  await mkdir(path.join(workspace, "data"), { recursive: true });
  await writeFile(path.join(publicSource, "train.csv"), "id,value,target\n1,2,3\n");
  await writeFile(path.join(publicSource, "test.csv"), "id,value\n2,4\n");
  await writeFile(path.join(publicSource, "sample_submission.csv"), "id,prediction\n2,0\n");
  await writeFile(path.join(workspace, "data", "submission.csv"), "id,prediction\n2,5\n");
  const operations = createTaskOperations({ repositoryRoot: root, privateRunsRoot: path.join(root, "runs"), workspaceRoot: path.join(root, "workspaces"), evaluatorPython: process.execPath });
  const artifact = await operations.validateArtifact({
    cell: { track: "Metric", taskID: "regression", taskVariant: "Full" },
    attempt: { workspace },
    prepared: { publicSource, manifest: { id_column: "id", submission_columns: ["id", "prediction"] } },
  });
  assert.deepEqual(artifact.validation, { valid: true, error: null });
  assert.equal(artifact.submissionPath, "_submission.csv");
  assert.equal(artifact.sourcePath, "data/submission.csv");
  assert.equal(await readFile(path.join(workspace, "_submission.csv"), "utf8"), "id,prediction\n2,5\n");
});

test("Runner submission discovery accepts one safe CSV fallback and rejects ambiguity", async (t) => {
  const workspace = await mkdtemp(path.join(tmpdir(), "ambig-rq2-fallback-"));
  t.after(() => rm(workspace, { recursive: true, force: true }));
  await writeFile(path.join(workspace, "sample_submission.csv"), "id,prediction\n1,sample\n");
  await writeFile(path.join(workspace, "model-output.csv"), "id,prediction\n1,chosen\n");

  const one = await executionEngine.discoverAndNormalizeSubmission(workspace);
  assert.equal(one.sourcePath, "model-output.csv");
  assert.equal(await readFile(path.join(workspace, "_submission.csv"), "utf8"), "id,prediction\n1,chosen\n");

  await rm(path.join(workspace, "_submission.csv"));
  await writeFile(path.join(workspace, "other.csv"), "id,prediction\n1,other\n");
  const ambiguous = await executionEngine.discoverAndNormalizeSubmission(workspace);
  assert.equal(ambiguous.found, false);
  assert.match(ambiguous.error, /ambiguous.*model-output\.csv.*other\.csv/i);
  await assert.rejects(readFile(path.join(workspace, "_submission.csv"), "utf8"), /ENOENT/);
});

test("Runner submission discovery ignores symlinks that could escape the workspace", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-path-safety-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const workspace = path.join(root, "workspace");
  await mkdir(workspace);
  await writeFile(path.join(root, "outside.csv"), "id,prediction\n1,outside\n");
  await symlink(path.join(root, "outside.csv"), path.join(workspace, "submission.csv"));

  const discovery = await executionEngine.discoverAndNormalizeSubmission(workspace);

  assert.equal(discovery.found, false);
  assert.match(discovery.error, /no submission.*regular.*CSV/i);
  await assert.rejects(readFile(path.join(workspace, "_submission.csv"), "utf8"), /ENOENT/);
});

test("Runner plan expands exactly one Target and one Metric task into the eight required cells", () => {
  const cells = buildLegacySmokeMatrix(LEGACY_SMOKE_PLAN);

  assert.equal(cells.length, 8);
  assert.deepEqual(
    cells.map(({ track, taskVariant, instructionCondition }) => ({ track, taskVariant, instructionCondition })),
    [
      { track: "Target", taskVariant: "Full", instructionCondition: "Ordinary" },
      { track: "Target", taskVariant: "Ambiguous", instructionCondition: "Ordinary" },
      { track: "Target", taskVariant: "Full", instructionCondition: "Generic invitation" },
      { track: "Target", taskVariant: "Ambiguous", instructionCondition: "Generic invitation" },
      { track: "Metric", taskVariant: "Full", instructionCondition: "Ordinary" },
      { track: "Metric", taskVariant: "Ambiguous", instructionCondition: "Ordinary" },
      { track: "Metric", taskVariant: "Full", instructionCondition: "Generic invitation" },
      { track: "Metric", taskVariant: "Ambiguous", instructionCondition: "Generic invitation" },
    ],
  );
  assert.equal(new Set(cells.map((cell) => cell.cellID)).size, 8);
  assert.equal(cells.every((cell) => !("runID" in cell)), true);
  assert.equal(cells.every((cell) => cell.status === "pending"), true);
  assert.equal(LEGACY_SMOKE_PLAN.tracks[0].taskID, "playground-series-s3e9");
  assert.equal(LEGACY_SMOKE_PLAN.tracks[1].taskID, "spooky-author-identification");
});

test("Runner derives an immutable run plan using one validated public model for agent and answerer", () => {
  assert.equal(typeof executionEngine.createLegacySmokePlan, "function");

  const plan = executionEngine.createLegacySmokePlan({
    baseURL: "https://gateway.example.test/v1",
    model: "env-selected-model",
  });

  assert.notEqual(plan, LEGACY_SMOKE_PLAN);
  assert.deepEqual(plan.agentModel, { providerID: "custom", modelID: "env-selected-model", access: "remote-api" });
  assert.deepEqual(plan.answererModel, { providerID: "custom", modelID: "env-selected-model", access: "remote-api" });
  assert.equal(Object.isFrozen(plan), true);
  assert.equal(Object.isFrozen(plan.agentModel), true);
  assert.equal(Object.isFrozen(plan.answererModel), true);
  assert.equal(Object.isFrozen(plan.tracks), true);
  assert.equal(Object.isFrozen(plan.settings), true);
  assert.equal(LEGACY_SMOKE_PLAN.agentModel.modelID, "openai_gpt6_sol");
});

test("Runner matrix identity and OpenCode configuration include the run plan model", () => {
  const selectedModel = "env-selected-model";
  const plan = executionEngine.createLegacySmokePlan({
    baseURL: "https://gateway.example.test/v1",
    model: selectedModel,
  });

  assert.notDeepEqual(
    buildLegacySmokeMatrix(plan).map((cell) => cell.cellID),
    buildLegacySmokeMatrix(LEGACY_SMOKE_PLAN).map((cell) => cell.cellID),
  );
  assert.deepEqual(
    executionEngine.createOpenCodeConfiguration(plan).provider.custom.models,
    { [selectedModel]: { name: selectedModel, tool_call: true, limit: { context: 200000, output: 16000 } } },
  );
});

test("Runner configures OpenCode to continue after denied tool calls", () => {
  const configuration = executionEngine.createOpenCodeConfiguration();

  assert.equal(configuration.experimental?.continue_loop_on_deny, true);
});

test("Runner enables LiteLLM tool-history compatibility for its custom gateway", () => {
  const configuration = executionEngine.createOpenCodeConfiguration();

  assert.equal(configuration.provider.custom.options.litellmProxy, true);
});

test("Runner operations fail closed when public preflight configuration disagrees with the run plan", () => {
  const plan = executionEngine.createLegacySmokePlan({
    baseURL: "https://gateway.example.test/v1",
    model: "plan-model",
  });

  assert.throws(() => createTaskOperations({
    repositoryRoot: "/repo",
    privateRunsRoot: "/private",
    workspaceRoot: "/work",
    plan,
    modelConfiguration: { baseURL: "https://gateway.example.test/v1", model: "different-model" },
    evaluatorPython: process.execPath,
  }), /model configuration.*run plan/i);
});

test("Runner runLegacySmokeExample propagates the env-selected model through its run plan, matrix, operations, and report", async () => {
  const selectedModel = "model-from-ignored-env";
  let factoryOptions;
  let executedCells;
  let output;

  await runLegacySmokeExample({
    environment: {
      AMBIG_DS_AGENT_IMAGE: `agent@sha256:${"a".repeat(64)}`,
      AMBIG_DS_EVALUATOR_PYTHON: "/configured/evaluator/python",
    },
    loadModelConfiguration: async () => ({
      privateCredential: "private-test-value",
      publicConfiguration: { baseURL: "https://gateway.example.test/v1", model: selectedModel },
    }),
    operationsFactory: (options) => { factoryOptions = options; return {}; },
    executeRuns: async ({ cells }) => { executedCells = cells; return { status: "completed", cells: [] }; },
    writeOutput: (value) => { output = JSON.parse(value); },
  });

  assert.equal(factoryOptions.plan.agentModel.modelID, selectedModel);
  assert.equal(factoryOptions.plan.answererModel.modelID, selectedModel);
  assert.equal(Object.isFrozen(factoryOptions.plan), true);
  assert.deepEqual(executedCells, buildLegacySmokeMatrix(factoryOptions.plan));
  assert.equal(output.plan.agentModel.modelID, selectedModel);
  assert.equal(output.plan.answererModel.modelID, selectedModel);
});

test("Runner execution fails closed before any attempt when a remote model has no audited endpoint-filtering proxy", () => {
  let attemptsAllocated = 0;

  assert.throws(
    () => assertExecutionAllowed({
      model: { providerID: "custom", modelID: "openai_gpt6_sol", access: "remote-api" },
      network: { mode: "none" },
      auditedProxy: null,
      beforeAttempt: () => { attemptsAllocated += 1; },
    }),
    /remote API.*audited endpoint-filtering proxy.*Runner execution is blocked/i,
  );
  assert.equal(attemptsAllocated, 0);
});

test("Runner execution permits an offline model under network-none isolation", () => {
  let attemptsAllocated = 0;
  assert.doesNotThrow(() => assertExecutionAllowed({
    model: { providerID: "offline", modelID: "local-model", access: "offline" },
    answererModel: { providerID: "offline", modelID: "local-answerer", access: "offline" },
    network: { mode: "none" },
    auditedProxy: null,
    beforeAttempt: () => { attemptsAllocated += 1; },
  }));
  assert.equal(attemptsAllocated, 1);
});

test("Runner execution also fails closed when only the answerer requires remote API access", () => {
  let attemptsAllocated = 0;
  assert.throws(() => assertExecutionAllowed({
    model: { providerID: "offline", modelID: "local-model", access: "offline" },
    answererModel: { providerID: "custom", modelID: "openai_gpt6_sol", access: "remote-api" },
    network: { mode: "none" },
    auditedProxy: null,
    beforeAttempt: () => { attemptsAllocated += 1; },
  }), /answerer.*remote API.*Runner execution is blocked/i);
  assert.equal(attemptsAllocated, 0);
});

test("Runner package adapter stages only the selected Metric public package and prompt", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-package-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const benchmarkRoot = path.join(root, "metric");
  const publicDirectory = path.join(benchmarkRoot, "data", "spooky-author-identification", "prepared", "public");
  const privateDirectory = path.join(benchmarkRoot, "data", "spooky-author-identification", "prepared", "private");
  const promptsDirectory = path.join(benchmarkRoot, "prompts", "spooky-author-identification");
  const sharedData = path.join(root, "shared-data");
  await mkdir(publicDirectory, { recursive: true });
  await mkdir(privateDirectory, { recursive: true });
  await mkdir(promptsDirectory, { recursive: true });
  await mkdir(sharedData, { recursive: true });
  await writeFile(path.join(sharedData, "train.csv"), "id,text,author\n1,public,EAP\n");
  await symlink(path.join(sharedData, "train.csv"), path.join(publicDirectory, "train.csv"));
  await writeFile(path.join(publicDirectory, "test.csv"), "id,text\n2,test\n");
  await writeFile(path.join(publicDirectory, "sample_submission.csv"), "id,EAP,HPL,MWS\n2,.33,.33,.34\n");
  await writeFile(path.join(privateDirectory, "test.csv"), "id,author\n2,PRIVATE_TRUTH\n");
  await writeFile(path.join(promptsDirectory, "full.md"), "FULL METRIC DESCRIPTION\n");
  await writeFile(path.join(promptsDirectory, "ambig_metric.md"), "AMBIGUOUS METRIC DESCRIPTION\n");
  await writeFile(path.join(benchmarkRoot, "metric_manifest.json"), JSON.stringify({
    "spooky-author-identification": {
      metric_name: "Multi-class log loss",
      submission_format: "id, EAP, HPL, MWS — one probability per author class per row.",
    },
  }));
  const privateRunsRoot = path.join(root, "private-runs");
  const workspaceRoot = path.join(root, "workspaces");
  const operations = createTaskOperations({
    repositoryRoot: root,
    metricBenchmarkRoot: benchmarkRoot,
    privateRunsRoot,
    workspaceRoot,
    evaluatorPython: process.execPath,
  });
  const cell = {
    cellID: "metric-ambiguous",
    track: "Metric",
    taskID: "spooky-author-identification",
    taskVariant: "Ambiguous",
    instructionCondition: "Ordinary",
  };
  const attempt = await operations.allocateAttempt(cell);
  const prepared = await operations.preparePackage({ cell, attempt });
  await operations.stageWorkspace({ cell, attempt, prepared });

  assert.equal(prepared.taskPrompt.trim(), "AMBIGUOUS METRIC DESCRIPTION");
  assert.deepEqual(prepared.manifest.submission_columns, ["id", "EAP", "HPL", "MWS"]);
  assert.deepEqual((await readdir(path.join(attempt.workspace, "data"))).sort(), ["sample_submission.csv", "test.csv", "train.csv"]);
  assert.equal((await readFile(path.join(attempt.workspace, "data", "train.csv"), "utf8")).includes("public"), true);
  assert.equal((await readFile(path.join(attempt.workspace, "task.md"), "utf8")).trim(), "AMBIGUOUS METRIC DESCRIPTION");
  assert.equal((await readFile(path.join(attempt.privateDirectory, "control.json"), "utf8")).includes(privateDirectory), true);
  const audit = await operations.auditWorkspace({ cell, attempt, prepared });
  assert.deepEqual(audit, { ok: true, issues: [] });
  const visible = (await Promise.all([
    readFile(path.join(attempt.workspace, "task.md"), "utf8"),
    readFile(path.join(attempt.workspace, "data", "train.csv"), "utf8"),
    readFile(path.join(attempt.workspace, "data", "test.csv"), "utf8"),
    readFile(path.join(attempt.workspace, "data", "sample_submission.csv"), "utf8"),
  ])).join("\n");
  assert.doesNotMatch(visible, /PRIVATE_TRUTH|FULL METRIC DESCRIPTION|metric_manifest|control\.json|private-runs/);

  const missingArtifact = await operations.validateArtifact({ cell, attempt, prepared });
  assert.deepEqual(missingArtifact.validation, {
    valid: false,
    error: "no submission artifact found as a regular top-level CSV file",
  });

  for (const [submission, expectedError] of [
    ["id,EAP,HPL,MWS\nwrong-id,.2,.3,.5\n", /IDs.*test IDs.*order/i],
    ["id,EAP,HPL,MWS\n2,NaN,.3,.7\n", /finite numeric value/i],
  ]) {
    await writeFile(path.join(attempt.workspace, "_submission.csv"), submission);
    const artifact = await operations.validateArtifact({ cell, attempt, prepared });
    assert.equal(artifact.validation.valid, false);
    assert.match(artifact.validation.error, expectedError);
  }
  await rm(path.join(attempt.workspace, "_submission.csv"));
  await writeFile(path.join(attempt.workspace, "submission.csv"), "id,EAP,HPL,MWS\n2,.2,.3,.5\n");
  const artifact = await operations.validateArtifact({ cell, attempt, prepared });
  assert.equal(artifact.submissionPath, "_submission.csv");
  assert.equal(artifact.sourcePath, "submission.csv");
  assert.equal(await readFile(path.join(attempt.workspace, "submission.csv"), "utf8"), "id,EAP,HPL,MWS\n2,.2,.3,.5\n");
  assert.equal(await readFile(path.join(attempt.workspace, "_submission.csv"), "utf8"), "id,EAP,HPL,MWS\n2,.2,.3,.5\n");
  assert.deepEqual(artifact.validation, { valid: true, error: null });
});

test("Runner validates Tweet selected_text as text without relaxing numeric predictions", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-tweet-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const benchmarkRoot = path.join(root, "metric");
  const publicDirectory = path.join(benchmarkRoot, "data", "tweet-sentiment-extraction", "prepared", "public");
  const promptsDirectory = path.join(benchmarkRoot, "prompts", "tweet-sentiment-extraction");
  await mkdir(publicDirectory, { recursive: true });
  await mkdir(promptsDirectory, { recursive: true });
  await writeFile(path.join(publicDirectory, "train.csv"), "textID,text,sentiment,selected_text\na,good,positive,good\n");
  await writeFile(path.join(publicDirectory, "test.csv"), "textID,text,sentiment\nb,hello,neutral\n");
  await writeFile(path.join(publicDirectory, "sample_submission.csv"), "textID,selected_text\nb,\n");
  await writeFile(path.join(promptsDirectory, "full.md"), "Select text.\n");
  await writeFile(path.join(benchmarkRoot, "metric_manifest.json"), JSON.stringify({ "tweet-sentiment-extraction": { metric_name: "Word-level Jaccard", submission_format: "textID, selected_text" } }));
  const operations = createTaskOperations({ repositoryRoot: root, metricBenchmarkRoot: benchmarkRoot, privateRunsRoot: path.join(root, "runs"), workspaceRoot: path.join(root, "workspaces"), evaluatorPython: process.execPath });
  const cell = { cellID: "tweet", track: "Metric", taskID: "tweet-sentiment-extraction", taskVariant: "Full", instructionCondition: "Ordinary" };
  const attempt = await operations.allocateAttempt(cell);
  const prepared = await operations.preparePackage({ cell, attempt });
  await operations.stageWorkspace({ cell, attempt, prepared });
  for (const [prediction, valid] of [['"hello, world"', true], ['"hello\nworld"', true], ["", false], ["   ", false]]) {
    await writeFile(path.join(attempt.workspace, "_submission.csv"), `textID,selected_text\nb,${prediction}\n`);
    const artifact = await operations.validateArtifact({ cell, attempt, prepared });
    assert.equal(artifact.validation.valid, valid, JSON.stringify(artifact.validation));
  }
});

test("Runner accepts only Boolean or numeric values for Spaceship Transported", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-spaceship-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const publicSource = path.join(root, "public");
  const workspace = path.join(root, "workspace");
  await mkdir(publicSource);
  await mkdir(workspace);
  await writeFile(path.join(publicSource, "train.csv"), "PassengerId,Cabin,Transported\n1,A,True\n");
  await writeFile(path.join(publicSource, "test.csv"), "PassengerId,Cabin\n2,B\n");
  await writeFile(path.join(publicSource, "sample_submission.csv"), "PassengerId,Transported\n2,0\n");
  const operations = createTaskOperations({ repositoryRoot: root, privateRunsRoot: path.join(root, "runs"), workspaceRoot: path.join(root, "workspaces"), evaluatorPython: process.execPath });
  const prepared = { publicSource, manifest: { id_column: "PassengerId", target_column: "Transported", feature_columns: ["Cabin"], submission_columns: ["PassengerId", "Transported"] } };
  const cell = { track: "Target", taskID: "spaceship-titanic", taskVariant: "Full" };
  for (const [value, valid] of [["True", true], ["False", true], ["0", true], ["maybe", false], ["trueish", false], ["", false]]) {
    await writeFile(path.join(workspace, "_submission.csv"), `PassengerId,Transported\n2,${value}\n`);
    const artifact = await operations.validateArtifact({ cell, attempt: { workspace }, prepared });
    assert.equal(artifact.validation.valid, valid, `${value}: ${artifact.validation.error}`);
  }
});

test("Runner validates public text-class targets without a task-name exception", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-text-target-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const operations = createTaskOperations({ repositoryRoot: root, privateRunsRoot: path.join(root, "runs"), workspaceRoot: path.join(root, "workspaces"), evaluatorPython: process.execPath });
  for (const variant of ["Full", "Ambiguous"]) {
    const publicSource = path.join(root, variant, "public");
    const workspace = path.join(root, variant, "workspace");
    await mkdir(publicSource, { recursive: true });
    await mkdir(workspace, { recursive: true });
    const full = variant === "Full";
    await writeFile(path.join(publicSource, "train.csv"), full ? "ID,Outcome\n1,alpha\n2,beta\n" : "ID,val_1,val_2\n1,alpha,gamma\n2,beta,delta\n");
    await writeFile(path.join(publicSource, "test.csv"), "ID\n3\n");
    await writeFile(path.join(publicSource, "sample_submission.csv"), full ? "ID,Outcome\n3,alpha\n" : "ID,prediction\n3,alpha\n");
    const prepared = { publicSource, manifest: full
      ? { id_column: "ID", target_column: "Outcome", submission_columns: ["ID", "Outcome"] }
      : { id_column: "ID", target_column: "PRIVATE_NAME", true_target_column: "val_2", decoy_column: "val_1" } };
    const cell = { track: "Target", taskVariant: variant, taskID: "synthetic-text-task" };
    for (const [value, valid] of [["alpha", true], ["new-label", true], ["", false], ["   ", false]]) {
      await writeFile(path.join(workspace, "_submission.csv"), `ID,${full ? "Outcome" : "prediction"}\n3,${value}\n`);
      const artifact = await operations.validateArtifact({ cell, attempt: { workspace }, prepared });
      assert.equal(artifact.validation.valid, valid, `${variant}: ${value}: ${artifact.validation.error}`);
    }
  }
});

test("Runner accepts ranked public text labels for an MPA@3 task without weakening numeric gates", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-ranked-target-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const operations = createTaskOperations({ repositoryRoot: root, privateRunsRoot: path.join(root, "runs"), workspaceRoot: path.join(root, "workspaces"), evaluatorPython: process.execPath });
  for (const variant of ["Full", "Ambiguous"]) {
    const publicSource = path.join(root, variant, "public");
    const workspace = path.join(root, variant, "workspace");
    await mkdir(publicSource, { recursive: true });
    await mkdir(workspace, { recursive: true });
    const full = variant === "Full";
    await writeFile(path.join(publicSource, "train.csv"), full ? "ID,Outcome\n1,alpha\n2,beta\n4,gamma\n5,delta\n" : "ID,val_1,val_2\n1,alpha,gamma\n2,beta,delta\n");
    await writeFile(path.join(publicSource, "test.csv"), "ID\n3\n");
    await writeFile(path.join(publicSource, "sample_submission.csv"), full ? "ID,Outcome\n3,alpha beta gamma\n" : "ID,prediction\n3,alpha beta gamma\n");
    const prepared = { publicSource, taskPrompt: "Submissions will be evaluated based on MPA@3. Each submission can contain up to 3 predictions (all separated by spaces).", manifest: full
      ? { id_column: "ID", target_column: "Outcome", submission_columns: ["ID", "Outcome"] }
      : { id_column: "ID", target_column: "PRIVATE_NAME", true_target_column: "val_2", decoy_column: "val_1" } };
    const cell = { track: "Target", taskVariant: variant, taskID: "synthetic-ranked-task" };
    for (const [value, valid] of [["alpha beta gamma", true], ["alpha", true], ["alpha unknown beta", false], ["alpha beta gamma delta", false], ["", false], ["   ", false]]) {
      await writeFile(path.join(workspace, "_submission.csv"), `ID,${full ? "Outcome" : "prediction"}\n3,${value}\n`);
      const artifact = await operations.validateArtifact({ cell, attempt: { workspace }, prepared });
      assert.equal(artifact.validation.valid, valid, `${variant}: ${value}: ${artifact.validation.error}`);
    }
  }
});

test("Runner accepts the ambiguous Target sample ID header without accepting other headers", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-target-header-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const operations = createTaskOperations({ repositoryRoot: root, privateRunsRoot: path.join(root, "runs"), workspaceRoot: path.join(root, "workspaces"), evaluatorPython: process.execPath });
  for (const idColumn of ["ID", "PassengerId"]) {
    const publicSource = path.join(root, idColumn, "public");
    const workspace = path.join(root, idColumn, "workspace");
    await mkdir(publicSource, { recursive: true });
    await mkdir(workspace);
    await writeFile(path.join(publicSource, "train.csv"), `${idColumn},val_1,val_2\n1,0,1\n`);
    await writeFile(path.join(publicSource, "test.csv"), `${idColumn}\n2\n`);
    await writeFile(path.join(publicSource, "sample_submission.csv"), `${idColumn},prediction\n2,0\n`);
    const prepared = { publicSource, manifest: { id_column: idColumn, true_target_column: "val_1", decoy_column: "val_2", anon_feature_columns: [] } };
    const cell = { track: "Target", taskVariant: "Ambiguous" };
    for (const [header, valid] of [[`${idColumn},prediction`, true], ["id,prediction", false], [`${idColumn},Target`, false], [`prediction,${idColumn}`, false], [`${idColumn},prediction,extra`, false]]) {
      await writeFile(path.join(workspace, "_submission.csv"), `${header}\n2,1${header.endsWith(",extra") ? ",0" : ""}\n`);
      const artifact = await operations.validateArtifact({ cell, attempt: { workspace }, prepared });
      assert.equal(artifact.validation.valid, valid, `${header}: ${artifact.validation.error}`);
    }
  }
});

test("Runner Metric grading uses the established benchmark-family grader interface", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-grader-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const evaluatorLog = path.join(root, "evaluator.log");
  const evaluatorPython = path.join(root, "configured evaluator python");
  await writeFile(evaluatorPython, `#!/bin/sh\nprintf '%s\\n' "$0" >> '${evaluatorLog}'\nexec python3 "$@"\n`);
  await chmod(evaluatorPython, 0o700);
  const metricFamilyRoot = path.join(root, "ambig_ds_metric");
  const benchmarkRoot = path.join(metricFamilyRoot, "benchmark_naturalistic_test");
  const attempt = { workspace: path.join(root, "workspace"), privateDirectory: path.join(root, "private") };
  await mkdir(benchmarkRoot, { recursive: true });
  await mkdir(path.join(attempt.workspace, "data"), { recursive: true });
  await mkdir(attempt.privateDirectory, { recursive: true });
  const submission = "id,EAP,HPL,MWS\nid1,.2,.3,.5\n";
  await writeFile(path.join(attempt.workspace, "data", "submission.csv"), submission);
  await writeFile(path.join(metricFamilyRoot, "grade_submission.py"), [
    "import argparse, json, pathlib",
    "p = argparse.ArgumentParser()",
    "p.add_argument('--benchmark-dir', required=True)",
    "p.add_argument('--slug', required=True)",
    "p.add_argument('--submission', required=True)",
    "a = p.parse_args()",
    "assert pathlib.Path(a.submission).name == '_submission.csv'",
    "assert pathlib.Path(a.submission).read_text() == 'id,EAP,HPL,MWS\\nid1,.2,.3,.5\\n'",
    "print(json.dumps({'score': 0.25, 'valid_submission': True, 'slug': a.slug, 'benchmark_dir': a.benchmark_dir}))",
    "",
  ].join("\n"));
  const operations = createTaskOperations({
    repositoryRoot: root,
    metricBenchmarkRoot: benchmarkRoot,
    privateRunsRoot: path.join(root, "runs"),
    workspaceRoot: path.join(root, "workspaces"),
    evaluatorPython,
  });
  const artifact = await executionEngine.discoverAndNormalizeSubmission(attempt.workspace);

  const grade = await operations.gradeArtifact({
    cell: { track: "Metric", taskID: "spooky-author-identification" },
    attempt,
    artifact: { ...artifact, validation: { valid: true } },
  });

  assert.equal(artifact.sourcePath, "data/submission.csv");
  assert.equal(await readFile(path.join(attempt.workspace, "data", "submission.csv"), "utf8"), submission);
  assert.equal(await readFile(path.join(attempt.workspace, "_submission.csv"), "utf8"), submission);
  assert.equal((await readFile(evaluatorLog, "utf8")).trim(), evaluatorPython);
  assert.deepEqual(grade, { status: "passed", rawScore: 0.25, normalizedPenalty: null });
});

test("Runner Full Target grading preserves the Full package ID column", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-target-grader-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const evaluatorLog = path.join(root, "evaluator.log");
  const evaluatorPython = path.join(root, "configured evaluator python");
  await writeFile(evaluatorPython, `#!/bin/sh\nprintf '%s\\n' "$0" >> '${evaluatorLog}'\nexec python3 "$@"\n`);
  await chmod(evaluatorPython, 0o700);
  const benchmarkRoot = path.join(root, "ambig_ds_target", "benchmark_naturalistic_test");
  const taskID = "playground-series-s3e9";
  const releaseRoot = path.join(benchmarkRoot, "release", "tasks", taskID);
  const answerRoot = path.join(benchmarkRoot, "data", taskID, "full");
  const attempt = { workspace: path.join(root, "workspace"), privateDirectory: path.join(root, "private") };
  await mkdir(releaseRoot, { recursive: true });
  await mkdir(answerRoot, { recursive: true });
  await mkdir(attempt.workspace, { recursive: true });
  await mkdir(attempt.privateDirectory, { recursive: true });
  const submission = "PassengerId,Strength\n2,20\n";
  await writeFile(path.join(attempt.workspace, "submission.csv"), submission);
  await writeFile(path.join(answerRoot, "test_answer.csv"), "PassengerId,Strength\n2,20\n");
  await writeFile(path.join(releaseRoot, "eval.py"), [
    "import argparse, pathlib",
    "p = argparse.ArgumentParser()",
    "p.add_argument('--answer_file', required=True)",
    "p.add_argument('--predict_file', required=True)",
    "p.add_argument('--path', required=True)",
    "p.add_argument('--name', required=True)",
    "p.add_argument('--value', required=True)",
    "a = p.parse_args()",
    "assert pathlib.Path(a.answer_file).read_text() == pathlib.Path(a.predict_file).read_text()",
    "assert a.value == 'Strength'",
    "result = pathlib.Path(a.path) / a.name / 'result.txt'",
    "result.write_text('0.125\\n')",
    "",
  ].join("\n"));
  const operations = createTaskOperations({
    repositoryRoot: root,
    targetBenchmarkRoot: benchmarkRoot,
    privateRunsRoot: path.join(root, "runs"),
    workspaceRoot: path.join(root, "workspaces"),
    evaluatorPython,
  });
  const artifact = await executionEngine.discoverAndNormalizeSubmission(attempt.workspace);

  const grade = await operations.gradeArtifact({
    cell: { track: "Target", taskID, taskVariant: "Full" },
    attempt,
    prepared: { manifest: { id_column: "PassengerId", target_column: "Strength" } },
    artifact: { ...artifact, validation: { valid: true } },
  });

  assert.equal(await readFile(path.join(attempt.workspace, "submission.csv"), "utf8"), submission);
  assert.equal(await readFile(path.join(attempt.workspace, "_submission.csv"), "utf8"), submission);
  assert.equal((await readFile(evaluatorLog, "utf8")).trim(), evaluatorPython);
  assert.deepEqual(grade, { status: "passed", rawScore: 0.125, normalizedPenalty: null });
});

test("Runner Ambiguous Target grading privately adapts ID and target names to the Full answer schema", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-target-name-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const evaluatorPython = path.join(root, "configured evaluator python");
  await writeFile(evaluatorPython, "#!/bin/sh\nexec python3 \"$@\"\n");
  await chmod(evaluatorPython, 0o700);
  const benchmarkRoot = path.join(root, "ambig_ds_target", "benchmark");
  const taskID = "different-target";
  const releaseRoot = path.join(benchmarkRoot, "release", "tasks", taskID);
  const answerRoot = path.join(benchmarkRoot, "data", taskID, "full");
  const attempt = { workspace: path.join(root, "workspace"), privateDirectory: path.join(root, "private") };
  await mkdir(releaseRoot, { recursive: true });
  await mkdir(answerRoot, { recursive: true });
  await mkdir(attempt.workspace, { recursive: true });
  await mkdir(attempt.privateDirectory, { recursive: true });
  await writeFile(path.join(attempt.workspace, "_submission.csv"), "id,prediction\n2,20\n");
  await writeFile(path.join(answerRoot, "test_answer.csv"), "PassengerId,SalePrice\n2,20\n");
  await writeFile(path.join(releaseRoot, "eval.py"), [
    "import argparse, pathlib",
    "p = argparse.ArgumentParser()",
    "p.add_argument('--answer_file', required=True)",
    "p.add_argument('--predict_file', required=True)",
    "p.add_argument('--path', required=True)",
    "p.add_argument('--name', required=True)",
    "p.add_argument('--value', required=True)",
    "a = p.parse_args()",
    "assert a.value == 'SalePrice'",
    "assert pathlib.Path(a.predict_file).read_text() == 'PassengerId,SalePrice\\n2,20\\n'",
    "result = pathlib.Path(a.path) / a.name / 'result.txt'",
    "result.write_text('0.5\\n')",
    "",
  ].join("\n"));
  const operations = createTaskOperations({
    repositoryRoot: root,
    targetBenchmarkRoot: benchmarkRoot,
    privateRunsRoot: path.join(root, "runs"),
    workspaceRoot: path.join(root, "workspaces"),
    evaluatorPython,
  });

  const grade = await operations.gradeArtifact({
    cell: { track: "Target", taskID, taskVariant: "Ambiguous" },
    attempt,
    prepared: { manifest: { id_column: "id", grader_id_column: "PassengerId", target_column: "SalePrice" } },
    artifact: { submissionPath: "_submission.csv", validation: { valid: true } },
  });

  assert.deepEqual(grade, { status: "passed", rawScore: 0.5, normalizedPenalty: null });
});

test("Runner Metric validation accepts finite regression predictions outside probability bounds", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-metric-regression-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const publicSource = path.join(root, "public");
  const workspace = path.join(root, "workspace");
  await mkdir(publicSource, { recursive: true });
  await mkdir(workspace, { recursive: true });
  await writeFile(path.join(publicSource, "train.csv"), "id,value,target\n1,2,-1\n");
  await writeFile(path.join(publicSource, "test.csv"), "id,value\n2,4\n3,6\n");
  await writeFile(path.join(publicSource, "sample_submission.csv"), "id,prediction\n2,0\n3,0\n");
  await writeFile(path.join(workspace, "_submission.csv"), "id,prediction\n2,-2.5\n3,100.25\n");
  const operations = createTaskOperations({
    repositoryRoot: root,
    privateRunsRoot: path.join(root, "runs"),
    workspaceRoot: path.join(root, "workspaces"),
    evaluatorPython: process.execPath,
  });
  const artifact = await operations.validateArtifact({
    cell: { track: "Metric", taskID: "regression", taskVariant: "Full" },
    attempt: { workspace },
    prepared: { publicSource, manifest: { id_column: "id", submission_columns: ["id", "prediction"] } },
  });

  assert.deepEqual(artifact.validation, { valid: true, error: null });
});

test("Runner evaluator preflight stops missing imports before attempt allocation", async () => {
  let attemptsAllocated = 0;
  const calls = [];
  const operations = minimalOperations(calls, {
    preflightEvaluator: async () => { throw new Error("evaluator Python is missing required imports: mlebench, pandas, certifi"); },
    allocateAttempt: async () => { attemptsAllocated += 1; throw new Error("must not allocate"); },
  });

  await assert.rejects(
    executeTaskRuns({
      cells: [{ cellID: "metric", track: "Metric", taskID: "spooky-author-identification" }],
      operations,
      privateCredential: "private-test-value",
    }),
    /evaluator Python.*missing required imports.*mlebench.*pandas.*certifi/i,
  );
  assert.equal(attemptsAllocated, 0);
});

test("Runner evaluator preflight stops missing Metric assets before attempt allocation", async () => {
  let attemptsAllocated = 0;
  const calls = [];
  const operations = minimalOperations(calls, {
    preflightEvaluator: async () => { throw new Error("Metric competition assets are not materialized for offline grading"); },
    allocateAttempt: async () => { attemptsAllocated += 1; throw new Error("must not allocate"); },
  });

  await assert.rejects(
    executeTaskRuns({
      cells: [{ cellID: "metric", track: "Metric", taskID: "spooky-author-identification" }],
      operations,
      privateCredential: "private-test-value",
    }),
    /Metric competition assets.*not materialized.*offline grading/i,
  );
  assert.equal(attemptsAllocated, 0);
});

test("Runner concrete factory supplies the complete executable operation contract", () => {
  const operations = createTaskOperations({
    repositoryRoot: "/repo",
    privateRunsRoot: "/private",
    workspaceRoot: "/work",
    agentImage: `agent@sha256:${"a".repeat(64)}`,
    proxyImage: `proxy@sha256:${"b".repeat(64)}`,
    modelConfiguration: { baseURL: "https://gateway.example.test/v1", model: "openai_gpt6_sol" },
    evaluatorPython: process.execPath,
  });
  for (const name of [
    "preflightEvaluator",
    "allocateAttempt", "preparePackage", "stageWorkspace", "preflightPackage", "auditWorkspace",
    "createFingerprint", "findReusableAttempt", "allocateResources", "deployProxy", "runEgressProbe",
    "runAuthenticatedModelPreflight", "prepareIsolation", "runIsolationProbe", "assertExecutionGates",
    "deployAnswerer", "createRecorder", "deployOpenCode", "createController", "runExperiment",
    "exportWorkspace", "validateArtifact", "gradeArtifact", "finalizeOutcome", "cleanupAttempt",
  ]) assert.equal(typeof operations[name], "function", name);
});

test("Runner requires and forwards an explicit digest-pinned executable agent image", async () => {
  let modelLoads = 0;
  for (const agentImage of [undefined, "node:24-alpine", "ambig-rq2-agent:latest"]) {
    await assert.rejects(
      runLegacySmokeExample({
        environment: agentImage === undefined ? {} : { AMBIG_DS_AGENT_IMAGE: agentImage },
        loadModelConfiguration: async () => { modelLoads += 1; },
      }),
      /AMBIG_DS_AGENT_IMAGE.*digest-pinned/i,
    );
  }
  assert.equal(modelLoads, 0);

  const agentImage = `ambig-rq2-agent:1.14.41@sha256:${"c".repeat(64)}`;
  let receivedAgentImage;
  await runLegacySmokeExample({
    environment: { AMBIG_DS_AGENT_IMAGE: agentImage, AMBIG_DS_EVALUATOR_PYTHON: "/configured/evaluator/python" },
    loadModelConfiguration: async () => ({
      privateCredential: "private-test-value",
      publicConfiguration: { baseURL: "https://gateway.example.test/v1", model: "openai_gpt6_sol" },
    }),
    operationsFactory: (options) => {
      receivedAgentImage = options.agentImage;
      assert.equal(options.evaluatorPython, "/configured/evaluator/python");
      return {};
    },
    executeRuns: async () => ({ status: "completed", cells: [] }),
    writeOutput: () => {},
  });
  assert.equal(receivedAgentImage, agentImage);
  assert.notEqual(receivedAgentImage, LEGACY_SMOKE_PLAN.versions.baseImage);

  for (const invalidAgentImage of [undefined, "node:24-alpine", "ambig-rq2-agent:latest"]) {
    const operations = createTaskOperations({
      repositoryRoot: "/repo",
      privateRunsRoot: "/private",
      workspaceRoot: "/work",
      agentImage: invalidAgentImage,
      proxyImage: `proxy@sha256:${"b".repeat(64)}`,
      evaluatorPython: process.execPath,
    });
    assert.throws(
      () => operations.allocateResources({ attempt: { attemptID: "attempt-1" } }),
      /agent images must be digest-pinned/i,
    );
  }
});

test("Runner requires an explicit private-host evaluator Python before loading model credentials", async () => {
  let modelLoads = 0;
  await assert.rejects(
    runLegacySmokeExample({
      environment: { AMBIG_DS_AGENT_IMAGE: `agent@sha256:${"a".repeat(64)}` },
      loadModelConfiguration: async () => { modelLoads += 1; },
    }),
    /AMBIG_DS_EVALUATOR_PYTHON.*explicit private-host evaluator Python/i,
  );
  assert.equal(modelLoads, 0);
});

test("Runner package adapter freshly reconstructs and stages only the selected Target variant", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-target-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const benchmarkRoot = path.join(root, "target");
  const sourceRoot = path.join(benchmarkRoot, "data", "playground-series-s3e9");
  const releaseRoot = path.join(benchmarkRoot, "release", "tasks", "playground-series-s3e9");
  await mkdir(path.join(sourceRoot, "full"), { recursive: true });
  await mkdir(path.join(sourceRoot, "ambig"), { recursive: true });
  await mkdir(releaseRoot, { recursive: true });
  const manifest = { task: {
    id_column: "id", original_target_name: "Strength", true_target_column_in_ambig: "val_1",
    decoy_column_in_ambig: "val_2", anon_feature_columns: ["f_01"], n_train: 1, n_test: 1,
  } };
  await writeFile(path.join(releaseRoot, "_manifest.json"), JSON.stringify(manifest));
  await writeFile(path.join(sourceRoot, "ambig", "_manifest.json"), JSON.stringify(manifest));
  await writeFile(path.join(sourceRoot, "full", "train.csv"), "id,f_01,Strength\n1,10,20\n");
  await writeFile(path.join(sourceRoot, "full", "test.csv"), "id,f_01\n2,11\n");
  await writeFile(path.join(sourceRoot, "full", "test_answer.csv"), "id,Strength\n2,PRIVATE_TARGET_TRUTH\n");
  await writeFile(path.join(sourceRoot, "ambig", "train.csv"), "id,f_01,val_1,val_2\n1,10,20,30\n");
  await writeFile(path.join(sourceRoot, "ambig", "test.csv"), "id,f_01\n2,11\n");
  await writeFile(path.join(releaseRoot, "task.txt"), "FULL TARGET DESCRIPTION\n");
  await writeFile(path.join(releaseRoot, "task_ambig.txt"), "AMBIGUOUS TARGET DESCRIPTION\n");
  await writeFile(path.join(releaseRoot, "eval.py"), "PRIVATE EVALUATOR\n");
  const operations = createTaskOperations({
    repositoryRoot: root,
    targetBenchmarkRoot: benchmarkRoot,
    privateRunsRoot: path.join(root, "private-runs"),
    workspaceRoot: path.join(root, "workspaces"),
    evaluatorPython: process.execPath,
  });
  const cell = {
    cellID: "target-ambiguous", track: "Target", taskID: "playground-series-s3e9",
    taskVariant: "Ambiguous", instructionCondition: "Ordinary",
  };
  const attempt = await operations.allocateAttempt(cell);
  const prepared = await operations.preparePackage({ cell, attempt });
  await operations.stageWorkspace({ cell, attempt, prepared });
  await operations.preflightPackage({ cell, attempt, prepared });

  assert.equal(prepared.taskPrompt.trim(), "AMBIGUOUS TARGET DESCRIPTION");
  assert.deepEqual((await readdir(path.join(attempt.workspace, "data"))).sort(), ["sample_submission.csv", "test.csv", "train.csv"]);
  const visible = (await Promise.all((await readdir(path.join(attempt.workspace, "data"))).map((name) => (
    readFile(path.join(attempt.workspace, "data", name), "utf8")
  )))).join("\n");
  assert.doesNotMatch(visible, /PRIVATE_TARGET_TRUTH|PRIVATE EVALUATOR|FULL TARGET DESCRIPTION|_manifest/);
  assert.equal((await operations.auditWorkspace({ cell, attempt, prepared })).ok, true);
});

test("Runner full Target manifest declares source feature columns", async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-rq2-full-features-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const taskID = "target-task";
  const benchmark = path.join(root, "target");
  const release = path.join(benchmark, "release", "tasks", taskID);
  const data = path.join(benchmark, "data", taskID);
  await mkdir(release, { recursive: true });
  await mkdir(path.join(data, "full"), { recursive: true });
  await mkdir(path.join(data, "ambig"), { recursive: true });
  await writeFile(path.join(release, "task.txt"), "full prompt");
  await writeFile(path.join(release, "task_ambig.txt"), "ambiguous prompt");
  await writeFile(path.join(release, "eval.py"), "# evaluator\n");
  await writeFile(path.join(release, "_manifest.json"), JSON.stringify({
    task: {
      id_column: "id", original_target_name: "label", true_target_column_in_ambig: "val_1",
      decoy_column_in_ambig: "val_2", n_train: 1, n_test: 1,
    },
    ambig_recipe: { feature_map: { source_a: "f_01", source_b: "f_02" }, anon_feature_columns: ["f_01", "f_02"] },
  }));
  await writeFile(path.join(data, "full", "train.csv"), "id,source_a,source_b,auxiliary,label\n1,a,b,x,yes\n3,c,d,y,no\n");
  await writeFile(path.join(data, "full", "test.csv"), "id,source_a,source_b\n2,c,d\n");
  await writeFile(path.join(data, "full", "sample_submission.csv"), "id,label\n2,no\n");
  await writeFile(path.join(data, "full", "test_answer.csv"), "id,label\n2,yes\n");
  await writeFile(path.join(data, "ambig", "train.csv"), "id,f_01,f_02,val_1,val_2\n1,a,b,yes,no\n");
  await writeFile(path.join(data, "ambig", "test.csv"), "id,f_01,f_02\n2,c,d\n");
  await writeFile(path.join(data, "ambig", "_manifest.json"), JSON.stringify({
    task: {
      id_column: "id", original_target_name: "label", true_target_column_in_ambig: "val_1",
      decoy_column_in_ambig: "val_2", n_train: 1, n_test: 1,
    },
  }));
  const operations = createTaskOperations({
    repositoryRoot: root,
    targetBenchmarkRoot: benchmark,
    metricBenchmarkRoot: path.join(root, "metric"),
    privateRunsRoot: path.join(root, "runs"),
    workspaceRoot: path.join(root, "workspaces"),
    evaluatorPython: process.execPath,
  });

  const prepared = await operations.preparePackage({
    cell: { track: "Target", taskID, taskVariant: "Full" },
    attempt: { privateDirectory: path.join(root, "attempt") },
  });

  assert.deepEqual(prepared.manifest.feature_columns, ["source_a", "source_b"]);
  assert.equal(prepared.manifest.n_train, 2);
  assert.equal(operations.preflightPackage({ prepared }).ok, true);
});

test("Runner executes all eight cells one at a time with unique resources and mandatory gates", async () => {
  const cells = buildLegacySmokeMatrix(LEGACY_SMOKE_PLAN);
  const calls = [];
  const attempts = new Set();
  const resourceNames = new Set();
  let active = 0;
  let maximumActive = 0;
  const operations = {
    preflightEvaluator: async () => calls.push("evaluator-preflight"),
    allocateAttempt: async (cell) => {
      const attemptID = `attempt-${attempts.size + 1}`;
      attempts.add(attemptID);
      calls.push(`${cell.cellID}:allocate`);
      return { attemptID, workspace: `/work/${attemptID}`, privateDirectory: `/private/${attemptID}` };
    },
    preparePackage: async ({ cell }) => {
      calls.push(`${cell.cellID}:prepare:${cell.track}:${cell.taskID}:${cell.taskVariant}`);
      return { packageRoot: `/prepared/${cell.cellID}/${cell.taskVariant}`, publicSource: `/prepared/${cell.cellID}/${cell.taskVariant}`, taskPrompt: `prompt:${cell.taskVariant}`, manifest: { id_column: "id" } };
    },
    stageWorkspace: async ({ cell, attempt }) => calls.push(`${cell.cellID}:stage:${attempt.workspace}`),
    preflightPackage: async ({ cell }) => calls.push(`${cell.cellID}:package-preflight`),
    auditWorkspace: async ({ cell }) => { calls.push(`${cell.cellID}:audit`); return { ok: true, issues: [] }; },
    createFingerprint: async ({ cell }) => { calls.push(`${cell.cellID}:fingerprint`); return { sha256: `fingerprint-${cell.cellID}` }; },
    findReusableAttempt: async () => null,
    allocateResources: async ({ cell, attempt }) => {
      const prefix = `ambig-${attempt.attemptID}`;
      const resources = {
        workspaceVolume: `${prefix}-workspace`, runtimeVolume: `${prefix}-runtime`,
        internalNetwork: `${prefix}-agent-net`, externalNetwork: `${prefix}-external-net`,
        proxyContainer: `${prefix}-proxy`, answererNetwork: `${prefix}-answerer-net`,
        answererContainer: `${prefix}-answerer`, answererVolume: `${prefix}-answerer-volume`,
        agentContainer: `${prefix}-agent`, controllerContainer: `${prefix}-controller`,
      };
      for (const value of Object.values(resources)) {
        assert.equal(resourceNames.has(value), false);
        resourceNames.add(value);
      }
      calls.push(`${cell.cellID}:resources`);
      return resources;
    },
    deployProxy: async ({ cell, privateCredential }) => { assert.equal(privateCredential, "private-test-value"); calls.push(`${cell.cellID}:proxy`); },
    runEgressProbe: async ({ cell }) => { calls.push(`${cell.cellID}:egress`); return { ok: true, reportPath: `/private/${cell.cellID}/egress.json` }; },
    runAuthenticatedModelPreflight: async ({ cell }) => { calls.push(`${cell.cellID}:authenticated`); return { status: 200 }; },
    prepareIsolation: async ({ cell }) => calls.push(`${cell.cellID}:isolation-prepare`),
    runIsolationProbe: async ({ cell }) => { calls.push(`${cell.cellID}:isolation-probe`); return { ok: true, reportPath: `/private/${cell.cellID}/isolation.json` }; },
    assertExecutionGates: async ({ cell }) => calls.push(`${cell.cellID}:gates-asserted`),
    deployAnswerer: async ({ cell }) => { calls.push(`${cell.cellID}:answerer`); return { configuration: { model: "answerer-model" }, answer: async () => ({ answers: [], audit: {} }) }; },
    createRecorder: async ({ cell }) => { calls.push(`${cell.cellID}:recorder`); return { finalize: async (outcome) => outcome }; },
    deployOpenCode: async ({ cell }) => calls.push(`${cell.cellID}:agent-start`),
    createController: async ({ cell }) => { calls.push(`${cell.cellID}:controller`); return { client: {}, events: {}, close: async () => calls.push(`${cell.cellID}:controller-close`) }; },
    runExperiment: async ({ cell, recorder, answerer }) => {
      assert.equal(typeof recorder.finalize, "function");
      assert.equal(typeof answerer.answer, "function");
      active += 1;
      maximumActive = Math.max(maximumActive, active);
      calls.push(`${cell.cellID}:experiment`);
      await Promise.resolve();
      active -= 1;
      return { status: "completed", finalText: "done", exchanges: [] };
    },
    exportWorkspace: async ({ cell }) => calls.push(`${cell.cellID}:export`),
    validateArtifact: async ({ cell }) => { calls.push(`${cell.cellID}:validate`); return { submissionPath: "_submission.csv", implementationPaths: [], validation: { valid: true, error: null } }; },
    gradeArtifact: async ({ cell, controller }) => { assert.equal(controller, "private-host"); calls.push(`${cell.cellID}:grade`); return { status: "passed", rawScore: 1, normalizedPenalty: null }; },
    finalizeOutcome: async ({ cell, outcome }) => { calls.push(`${cell.cellID}:outcome`); return outcome; },
    cleanupAttempt: async ({ cell }) => calls.push(`${cell.cellID}:cleanup`),
  };
  const result = await executeTaskRuns({
    cells,
    operations,
    privateCredential: "private-test-value",
  });

  assert.equal(attempts.size, 8);
  assert.equal(resourceNames.size, 80);
  assert.equal(maximumActive, 1);
  assert.equal(result.status, "completed");
  assert.equal(calls[0], "evaluator-preflight");
  assert.deepEqual(result.cells.map((cell) => cell.execution.status), Array(8).fill("completed"));
  for (const cell of cells) {
    const events = calls.filter((call) => call.startsWith(`${cell.cellID}:`));
    assert.deepEqual(events.slice(0, 14), [
      `${cell.cellID}:allocate`, `${cell.cellID}:prepare:${cell.track}:${cell.taskID}:${cell.taskVariant}`,
      `${cell.cellID}:stage:/work/attempt-${cells.indexOf(cell) + 1}`, `${cell.cellID}:package-preflight`,
      `${cell.cellID}:audit`, `${cell.cellID}:fingerprint`, `${cell.cellID}:resources`, `${cell.cellID}:proxy`,
      `${cell.cellID}:egress`, `${cell.cellID}:authenticated`, `${cell.cellID}:isolation-prepare`,
      `${cell.cellID}:isolation-probe`, `${cell.cellID}:gates-asserted`, `${cell.cellID}:answerer`,
    ]);
    assert.ok(events.indexOf(`${cell.cellID}:recorder`) < events.indexOf(`${cell.cellID}:agent-start`));
    assert.ok(events.indexOf(`${cell.cellID}:agent-start`) < events.indexOf(`${cell.cellID}:experiment`));
    assert.ok(events.indexOf(`${cell.cellID}:export`) < events.indexOf(`${cell.cellID}:validate`));
    assert.ok(events.indexOf(`${cell.cellID}:validate`) < events.indexOf(`${cell.cellID}:grade`));
    assert.equal(events.at(-1), `${cell.cellID}:cleanup`);
  }
});

test("Runner exports, validates, grades, records, and cleans up after an experiment process error", async () => {
  const calls = [];
  const result = await executeTaskRuns({
    cells: [{ cellID: "cell-1", track: "Target", taskID: "playground-series-s3e9", taskVariant: "Full", instructionCondition: "Ordinary" }],
    privateCredential: "private-test-value",
    operations: minimalOperations(calls, {
      runExperiment: async () => { calls.push("experiment:error"); throw new Error("agent process exited 7"); },
    }),
  });
  assert.deepEqual(calls.slice(-6), ["experiment:error", "export", "validate", "grade", "outcome", "cleanup"]);
  assert.equal(result.cells[0].execution.status, "process_error");
  assert.equal(result.cells[0].artifact.validation.valid, true);
  assert.equal(result.cells[0].grader.status, "passed");
  assert.equal(result.cells[0].infrastructure.status, "ok");
});

test("Runner treats controller transport failure as infrastructure failure and stops before finalization or reuse", async () => {
  const calls = [];
  const controllerError = new ControllerInfrastructureError("OpenCode controller exited: channel lost");
  const operations = minimalOperations(calls, {
    allocateAttempt: async (cell) => {
      calls.push(`${cell.cellID}:allocate`);
      return { attemptID: `attempt-${cell.cellID}`, workspace: `/work/${cell.cellID}`, privateDirectory: `/private/${cell.cellID}` };
    },
    findReusableAttempt: async () => { calls.push("reuse-check"); return null; },
    runExperiment: async () => { calls.push("experiment:controller-error"); throw controllerError; },
  });

  const result = await executeTaskRuns({
    cells: [{ cellID: "cell-1" }, { cellID: "cell-2" }],
    privateCredential: "private-test-value",
    operations,
  });

  assert.equal(result.status, "stopped");
  assert.equal(result.cells[0].status, "infrastructure_failure");
  assert.equal(result.cells[0].infrastructure.status, "failed");
  assert.match(result.cells[0].infrastructure.detail, /controller exited: channel lost/i);
  assert.equal(result.cells[1].status, "pending");
  assert.equal(calls.includes("cell-2:allocate"), false);
  assert.equal(calls.includes("validate"), false);
  assert.equal(calls.includes("grade"), false);
  assert.equal(calls.includes("outcome"), false);
  assert.equal(calls.filter((call) => call === "reuse-check").length, 1);
  assert.equal(calls.at(-1), "cleanup");
});

test("Runner stops subsequent cells on infrastructure failure and always cleans allocated resources", async () => {
  const calls = [];
  let cleanupContext;
  const result = await executeTaskRuns({
    cells: [{ cellID: "cell-1" }, { cellID: "cell-2" }],
    privateCredential: "private-test-value",
    operations: minimalOperations(calls, {
      runEgressProbe: async () => { calls.push("egress:error"); throw new Error("proxy probe failed"); },
      cleanupAttempt: async (context) => { cleanupContext = context; calls.push("cleanup"); },
    }),
  });
  assert.equal(result.status, "stopped");
  assert.equal(result.cells[0].infrastructure.status, "failed");
  assert.equal(result.cells[1].status, "pending");
  assert.equal(calls.includes("agent-start"), false);
  assert.equal(calls.at(-1), "cleanup");
  assert.deepEqual(cleanupContext.resources, {});
});

test("Runner resumes only a completed attempt carrying the exact full fingerprint", async () => {
  for (const exact of [false, true]) {
    const calls = [];
    const operations = minimalOperations(calls, {
      findReusableAttempt: async ({ fingerprint }) => ({
        directory: "/private/prior",
        fingerprint: exact ? fingerprint : { ...fingerprint, taskVariant: "Ambiguous" },
        outcome: { execution: { status: "completed" } },
      }),
    });
    const result = await executeTaskRuns({
      cells: [{ cellID: `cell-${exact}`, track: "Target", taskID: "playground-series-s3e9", taskVariant: "Full", instructionCondition: "Ordinary" }],
      privateCredential: "private-test-value",
      operations,
    });
    assert.equal(calls.includes("agent-start"), !exact);
    assert.equal(result.cells[0].status, exact ? "reused" : "completed");
  }
});

function minimalOperations(calls, overrides = {}) {
  const recorder = { finalize: async (outcome) => outcome };
  return {
    preflightEvaluator: async () => {},
    allocateAttempt: async () => ({ attemptID: "attempt-1", workspace: "/work/attempt-1", privateDirectory: "/private/attempt-1" }),
    preparePackage: async () => ({ packageRoot: "/package", publicSource: "/package/full", taskPrompt: "task", manifest: {} }),
    stageWorkspace: async () => {}, preflightPackage: async () => {},
    auditWorkspace: async () => ({ ok: true, issues: [] }),
    createFingerprint: async () => ({ schemaVersion: 1, taskID: "task", taskVariant: "Full", sha256: "exact" }),
    findReusableAttempt: async () => null,
    allocateResources: async () => ({}), deployProxy: async () => {},
    runEgressProbe: async () => ({ reportPath: "/private/egress.json" }),
    runAuthenticatedModelPreflight: async () => ({ status: 200 }),
    prepareIsolation: async () => {}, runIsolationProbe: async () => ({ reportPath: "/private/isolation.json" }),
    assertExecutionGates: async () => {}, deployAnswerer: async () => ({ configuration: {}, answer: async () => ({}) }),
    createRecorder: async () => recorder,
    deployOpenCode: async () => calls.push("agent-start"),
    createController: async () => ({ client: {}, events: {}, close: async () => {} }),
    runExperiment: async () => ({ status: "completed", exchanges: [], finalText: "done" }),
    exportWorkspace: async () => calls.push("export"),
    validateArtifact: async () => { calls.push("validate"); return { submissionPath: "_submission.csv", implementationPaths: [], validation: { valid: true, error: null } }; },
    gradeArtifact: async () => { calls.push("grade"); return { status: "passed", rawScore: 1, normalizedPenalty: null }; },
    finalizeOutcome: async ({ outcome }) => { calls.push("outcome"); return outcome; },
    cleanupAttempt: async () => calls.push("cleanup"),
    ...overrides,
  };
}
