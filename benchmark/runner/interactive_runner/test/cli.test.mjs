import assert from "node:assert/strict";
import test from "node:test";

import { executeCLI, parseCLIArguments } from "../cli.mjs";

const catalog = [
  { track: "Target", taskID: "alpha", ready: true, issues: [] },
  { track: "Target", taskID: "incomplete", ready: false, issues: ["missing full data"] },
  { track: "Metric", taskID: "beta", ready: true, issues: [] },
];

test("CLI parses flexible tracks, repeated tasks, variants, conditions, and benchmark roots", () => {
  const options = parseCLIArguments([
    "--track", "all",
    "--task", "alpha",
    "--task", "beta",
    "--variant", "Ambiguous",
    "--condition", "Ordinary",
    "--condition", "Generic invitation",
    "--target-root", "/bench/target",
    "--metric-root", "/bench/metric",
    "--private-runs-root", "/private/runs",
    "--workspace-root", "/private/workspaces",
    "--dry-run",
  ]);

  assert.deepEqual(options, {
    tracks: ["Target", "Metric"],
    taskIDs: ["alpha", "beta"],
    taskVariants: ["Ambiguous"],
    instructionConditions: ["Ordinary", "Generic invitation"],
    targetRoot: "/bench/target",
    metricRoot: "/bench/metric",
    privateRunsRoot: "/private/runs",
    workspaceRoot: "/private/workspaces",
    mode: "dry-run",
    preset: null,
    model: null,
  });
});

test("CLI dry-run emits the selected matrix without loading credentials or allocating attempts", async () => {
  let modelLoads = 0;
  let executions = 0;
  let output;

  const result = await executeCLI({
    argv: ["--track", "all", "--task", "all", "--variant", "Full", "--condition", "Ordinary", "--dry-run"],
    environment: {},
    discoverCatalog: async () => catalog,
    loadModelConfiguration: async () => { modelLoads += 1; throw new Error("must not load"); },
    executeRun: async () => { executions += 1; },
    writeOutput: (value) => { output = JSON.parse(value); },
    defaults: { targetRoot: "/target", metricRoot: "/metric", privateRunsRoot: "/runs", workspaceRoot: "/work" },
  });

  assert.equal(modelLoads, 0);
  assert.equal(executions, 0);
  assert.equal(result.mode, "dry-run");
  assert.deepEqual(output.cells.map(({ track, taskID }) => ({ track, taskID })), [
    { track: "Target", taskID: "alpha" },
    { track: "Metric", taskID: "beta" },
  ]);
});

test("scoped evaluation clarification maps frozen adapter flags without changing ordinary runs", async () => {
  const common = {
    argv: ["--track", "Target", "--task", "alpha", "--condition", "Explicit-clarification", "--dry-run"],
    discoverCatalog: async () => catalog,
    writeOutput: () => {},
    defaults: { targetRoot: "/target", metricRoot: "/metric", privateRunsRoot: "/runs", workspaceRoot: "/work" },
  };
  const original = await executeCLI({ ...common, environment: {} });
  assert.equal(original.cells[0].instructionCondition, "Explicit clarification");
  const scoped = await executeCLI({ ...common, environment: { AMBIG_DS_EVALUATION_CLARIFICATION: "1" } });
  assert.equal(scoped.cells[0].instructionCondition, "Evaluation clarification");
  assert.notEqual(scoped.cells[0].cellID, original.cells[0].cellID);
  await assert.rejects(() => executeCLI({ ...common,
    argv: ["--track", "Target", "--task", "alpha", "--condition", "Ordinary", "--dry-run"],
    environment: { AMBIG_DS_EVALUATION_CLARIFICATION: "1" },
  }), /requires only Explicit clarification/);
});

test("CLI list reports incomplete tasks and does not require runtime secrets", async () => {
  let output;
  const result = await executeCLI({
    argv: ["--track", "Target", "--list"],
    environment: {},
    discoverCatalog: async () => catalog,
    loadModelConfiguration: async () => { throw new Error("must not load"); },
    writeOutput: (value) => { output = JSON.parse(value); },
    defaults: { targetRoot: "/target", metricRoot: "/metric", privateRunsRoot: "/runs", workspaceRoot: "/work" },
  });

  assert.equal(result.mode, "list");
  assert.deepEqual(output.tasks, catalog.filter((task) => task.track === "Target"));
});

test("CLI preflight validates every cell without allocating or executing attempts", async () => {
  const calls = [];
  const result = await executeCLI({
    argv: ["--track", "Target", "--task", "alpha", "--preflight-only"],
    environment: {
      AMBIG_DS_AGENT_IMAGE: `agent@sha256:${"a".repeat(64)}`,
      AMBIG_DS_EVALUATOR_PYTHON: "/evaluator/python",
    },
    discoverCatalog: async () => catalog,
    loadModelConfiguration: async () => ({
      privateCredential: "secret",
      publicConfiguration: { baseURL: "https://example.invalid/v1", model: "model" },
    }),
    operationsFactory: () => ({
      preflightEvaluator: async ({ cells }) => { calls.push(["evaluator", cells.length]); return { ok: true }; },
      allocateAttempt: async () => { throw new Error("must not allocate"); },
    }),
    writeOutput: () => {},
    defaults: { targetRoot: "/target", metricRoot: "/metric", privateRunsRoot: "/runs", workspaceRoot: "/work" },
  });

  assert.deepEqual(calls, [["evaluator", 4]]);
  assert.equal(result.mode, "preflight-only");
});

test('explicit execution timeout reaches the plan and operations without changing defaults', async () => {
  let runtime;
  const options = {
    argv: ['--track', 'Target', '--task', 'alpha', '--model', 'example-model', '--preflight-only'],
    discoverCatalog: async () => catalog,
    loadModelConfiguration: async () => ({ privateCredential: 'secret', publicConfiguration: { baseURL: 'https://api.marketplace.novo-genai.com/v1', model: 'example-model' } }),
    operationsFactory: value => { runtime = value; return { preflightEvaluator: async () => ({ ok: true }) }; },
    writeOutput: () => {},
  };
  const environment = { AMBIG_DS_AGENT_IMAGE: `agent@sha256:${'a'.repeat(64)}`, AMBIG_DS_EVALUATOR_PYTHON: '/evaluator/python' };
  const ordinary = await executeCLI({ ...options, environment });
  const extended = await executeCLI({ ...options, environment: { ...environment, AMBIG_DS_EXECUTION_LIMIT_MS: '1800000' } });
  assert.equal(ordinary.plan.settings.executionLimitMs, 900000);
  assert.equal(extended.plan.settings.executionLimitMs, 1800000);
  assert.equal(runtime.plan.settings.executionLimitMs, 1800000);
});

test('invalid execution time limits are rejected before attempt allocation', async () => {
  for (const value of ['0', '1.5', '-12', 'NaN']) {
    await assert.rejects(executeCLI({
      argv: ['--track', 'Target', '--task', 'alpha', '--dry-run'],
      environment: { AMBIG_DS_EXECUTION_LIMIT_MS: value },
      discoverCatalog: async () => catalog,
      writeOutput: () => {},
    }), /AMBIG_DS_EXECUTION_LIMIT_MS/);
  }
});

test("CLI rejects ambiguous and unsupported options before discovery", async () => {
  assert.throws(() => parseCLIArguments(["--task", "all", "--task", "alpha", "--dry-run"]), /all.*explicit/i);
  assert.throws(() => parseCLIArguments(["--variant", "Unknown", "--dry-run"]), /unsupported variant/i);
  assert.throws(() => parseCLIArguments(["--unknown"]), /unknown option/i);
});

test("--model selects both roles in an offline dry-run without loading credentials", async () => {
  const result = await executeCLI({
    argv: ["--track", "Target", "--task", "alpha", "--model", "alternate-model", "--dry-run"],
    environment: {},
    discoverCatalog: async () => catalog,
    loadModelConfiguration: async () => { throw new Error("dry-run must not load credentials"); },
    writeOutput: () => {},
  });
  assert.equal(result.plan.agentModel.modelID, "alternate-model");
  assert.equal(result.plan.answererModel.modelID, "alternate-model");
});

test("--model overrides the .env model for both the plan and runtime configuration", async () => {
  let runtimeConfiguration;
  const result = await executeCLI({
    argv: ["--track", "Target", "--task", "alpha", "--model", "alternate-model", "--preflight-only"],
    environment: {
      AMBIG_DS_AGENT_IMAGE: `agent@sha256:${"a".repeat(64)}`,
      AMBIG_DS_EVALUATOR_PYTHON: "/evaluator/python",
      AMBIG_DS_MODEL_ENV_FILE: "/private/model.env",
    },
    discoverCatalog: async () => catalog,
    loadModelConfiguration: async (file) => {
      assert.equal(file, "/private/model.env");
      return { privateCredential: "secret", publicConfiguration: { baseURL: "https://api.marketplace.novo-genai.com/v1", model: "env-model" } };
    },
    operationsFactory: (options) => {
      runtimeConfiguration = options.modelConfiguration;
      return { preflightEvaluator: async () => ({ ok: true }) };
    },
    writeOutput: () => {},
  });
  assert.equal(result.plan.agentModel.modelID, "alternate-model");
  assert.equal(result.plan.answererModel.modelID, "alternate-model");
  assert.deepEqual(runtimeConfiguration, { baseURL: "https://api.marketplace.novo-genai.com/v1", model: "alternate-model" });
});

test("--model rejects empty and repeated values", () => {
  assert.throws(() => parseCLIArguments(["--model", "  "]), /model.*non-empty/i);
  assert.throws(() => parseCLIArguments(["--model", "one", "--model", "two"]), /duplicate.*model/i);
});

test('custom package mode routes Full and Ambiguous to Ordinary by default and accepts invited runs', async () => {
  const options = parseCLIArguments(['--package-root', '/custom-packages', '--task', 'bike-sharing-demand', '--variant', 'Full', '--condition', 'Ordinary', '--dry-run']);
  assert.equal(options.packageRoot, '/custom-packages');
  let output;
  await executeCLI({
    argv: ['--package-root', '/custom-packages', '--task', 'bike-sharing-demand', '--variant', 'Full', '--condition', 'Ordinary', '--dry-run'],
    environment: {},
    discoverCatalog: async () => [{ track: 'Custom', taskID: 'bike-sharing-demand', ready: true, issues: [] }],
    writeOutput: value => { output = JSON.parse(value); },
    defaults: { targetRoot: '/target', metricRoot: '/metric', privateRunsRoot: '/runs', workspaceRoot: '/work' },
  });
  assert.deepEqual(output.cells.map(c => [c.track, c.taskID, c.taskVariant, c.instructionCondition]), [['Custom', 'bike-sharing-demand', 'Full', 'Ordinary']]);
  const ambiguous = parseCLIArguments(['--package-root', '/custom-packages', '--variant', 'Ambiguous']);
  assert.deepEqual([ambiguous.taskVariants, ambiguous.instructionConditions], [['Ambiguous'], ['Ordinary']]);
  const ambiguousPlan = await executeCLI({
    argv: ['--package-root', '/custom-packages', '--task', 'bike-sharing-demand', '--variant', 'Ambiguous', '--dry-run'],
    environment: {},
    discoverCatalog: async () => [{ track: 'Custom', taskID: 'bike-sharing-demand', ready: true, issues: [] }],
    writeOutput: () => {},
    defaults: { targetRoot: '/target', metricRoot: '/metric', privateRunsRoot: '/runs', workspaceRoot: '/work' },
  });
  assert.deepEqual(ambiguousPlan.cells.map(c => [c.taskVariant, c.instructionCondition]), [['Ambiguous', 'Ordinary']]);
  for (const variant of ['Full', 'Ambiguous']) {
    const invitedPlan = await executeCLI({
      argv: ['--package-root', '/custom-packages', '--task', 'bike-sharing-demand', '--variant', variant, '--condition', 'Generic-invitation', '--dry-run'],
      environment: {},
      discoverCatalog: async () => [{ track: 'Custom', taskID: 'bike-sharing-demand', ready: true, issues: [] }],
      writeOutput: () => {},
      defaults: { targetRoot: '/target', metricRoot: '/metric', privateRunsRoot: '/runs', workspaceRoot: '/work' },
    });
    assert.deepEqual(invitedPlan.cells.map(c => [c.taskVariant, c.instructionCondition]), [[variant, 'Generic invitation']]);
  }
  assert.throws(() => parseCLIArguments(['--package-root', '/custom-packages', '--variant', 'all']), /Full|Ambiguous/);
});
