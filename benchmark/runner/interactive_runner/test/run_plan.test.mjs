import assert from "node:assert/strict";
import { mkdtemp, mkdir, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import {
  buildRunMatrix,
  createRunPlan,
  discoverTaskCatalog,
  selectTasks,
} from "../run_plan.mjs";
import { LEGACY_SMOKE_PLAN, buildLegacySmokeMatrix } from "../execution.mjs";

async function makeCatalogFixture(t) {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-run-plan-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const targetRoot = path.join(root, "target");
  const metricRoot = path.join(root, "metric");
  const targetReleaseRoot = path.join(root, "target-release");
  const metricReleaseRoot = path.join(root, "metric-release");

  await mkdir(targetReleaseRoot, { recursive: true });
  await mkdir(metricReleaseRoot, { recursive: true });
  await writeFile(path.join(targetReleaseRoot, "tasks.csv"), [
    "slug,wave",
    "target-canonical-only,test",
    "target-missing,test",
    "target-ready,test",
  ].join("\n"));
  await writeFile(path.join(metricReleaseRoot, "task_list.txt"), "metric-canonical-only\nmetric-missing\nmetric-ready\n");
  await writeFile(path.join(metricReleaseRoot, "metric_manifest.json"), JSON.stringify({
    "metric-canonical-only": {}, "metric-missing": {}, "metric-ready": {},
  }));

  await mkdir(path.join(targetRoot, "release", "tasks", "target-ready"), { recursive: true });
  await mkdir(path.join(targetRoot, "release", "tasks", "target-missing"), { recursive: true });
  await mkdir(path.join(targetRoot, "data", "target-ready", "full"), { recursive: true });
  await mkdir(path.join(targetRoot, "data", "target-ready", "ambig"), { recursive: true });
  await writeFile(path.join(targetRoot, "task_list.txt"), "target-missing\ntarget-ready\n");
  for (const task of ["target-ready", "target-missing"]) {
    const release = path.join(targetRoot, "release", "tasks", task);
    await writeFile(path.join(release, "task.txt"), "full");
    await writeFile(path.join(release, "task_ambig.txt"), "ambiguous");
    await writeFile(path.join(release, "eval.py"), "# evaluator\n");
    await writeFile(path.join(release, "_manifest.json"), JSON.stringify({ task: { id_column: "id", original_target_name: "target" } }));
  }
  for (const variant of ["full", "ambig"]) {
    const data = path.join(targetRoot, "data", "target-ready", variant);
    await writeFile(path.join(data, "train.csv"), "id,value,target\n1,2,3\n");
    await writeFile(path.join(data, "test.csv"), "id,value\n2,4\n");
  }
  await writeFile(path.join(targetRoot, "data", "target-ready", "full", "sample_submission.csv"), "id,target\n2,0\n");
  await writeFile(path.join(targetRoot, "data", "target-ready", "full", "test_answer.csv"), "id,target\n2,3\n");
  await writeFile(path.join(targetRoot, "data", "target-ready", "ambig", "_manifest.json"), "{}\n");

  await mkdir(path.join(metricRoot, "prompts", "metric-ready"), { recursive: true });
  await mkdir(path.join(metricRoot, "prompts", "metric-missing"), { recursive: true });
  await mkdir(path.join(metricRoot, "data", "metric-ready", "prepared", "public"), { recursive: true });
  await mkdir(path.join(metricRoot, "data", "metric-ready", "prepared", "private"), { recursive: true });
  await writeFile(path.join(metricRoot, "task_list.txt"), "metric-missing\nmetric-ready\n");
  await writeFile(path.join(metricRoot, "metric_manifest.json"), JSON.stringify({ "metric-ready": {}, "metric-missing": {} }));
  for (const task of ["metric-ready", "metric-missing"]) {
    await writeFile(path.join(metricRoot, "prompts", task, "full.md"), "full");
    await writeFile(path.join(metricRoot, "prompts", task, "ambig_metric.md"), "ambiguous");
  }
  const publicData = path.join(metricRoot, "data", "metric-ready", "prepared", "public");
  await writeFile(path.join(publicData, "train.csv"), "id,value,target\n1,2,3\n");
  await writeFile(path.join(publicData, "test.csv"), "id,value\n2,4\n");
  await writeFile(path.join(publicData, "sample_submission.csv"), "id,prediction\n2,0\n");

  return { targetRoot, metricRoot, targetReleaseRoot, metricReleaseRoot };
}

test("canonical discovery does not hide release tasks absent from local benchmark lists", async (t) => {
  const roots = await makeCatalogFixture(t);
  const catalog = await discoverTaskCatalog(roots);

  assert.deepEqual(catalog.map(({ track, taskID, ready }) => ({ track, taskID, ready })), [
    { track: "Target", taskID: "target-canonical-only", ready: false },
    { track: "Target", taskID: "target-missing", ready: false },
    { track: "Target", taskID: "target-ready", ready: true },
    { track: "Metric", taskID: "metric-canonical-only", ready: false },
    { track: "Metric", taskID: "metric-missing", ready: false },
    { track: "Metric", taskID: "metric-ready", ready: true },
  ]);
  assert.deepEqual(catalog[0].issues[0], {
    code: "missing_local_asset",
    asset: "full prompt",
    path: path.join(roots.targetRoot, "release", "tasks", "target-canonical-only", "task.txt"),
  });
  assert.equal(catalog[4].issues.every((issue) => issue.code === "missing_local_asset"), true);
  assert.match(catalog[4].issues.map((issue) => issue.asset).join("; "), /prepared public|prepared private/i);
});


test("task selection supports all, track filters, explicit IDs, and rejects incomplete tasks", () => {
  const catalog = [
    { track: "Target", taskID: "b", ready: true, issues: [] },
    { track: "Target", taskID: "a", ready: false, issues: [{ code: "missing_local_asset", asset: "data", path: "/data" }] },
    { track: "Metric", taskID: "c", ready: true, issues: [] },
  ];

  assert.deepEqual(selectTasks({ catalog, tracks: ["Target"], taskIDs: ["all"] }), [
    { track: "Target", taskID: "b" },
  ]);
  assert.deepEqual(selectTasks({ catalog, tracks: ["Target", "Metric"], taskIDs: ["c", "b"] }), [
    { track: "Target", taskID: "b" },
    { track: "Metric", taskID: "c" },
  ]);
  assert.throws(() => selectTasks({ catalog, tracks: ["Target"], taskIDs: ["a"] }), /not runnable.*missing data/i);
  assert.throws(() => selectTasks({ catalog, tracks: ["Target"], taskIDs: ["unknown"] }), /unknown task/i);
  assert.throws(() => selectTasks({ catalog, tracks: ["Target"], taskIDs: ["b", "b"] }), /duplicate task/i);
});

test("a run plan expands selected tasks over only the requested conditions", () => {
  const plan = createRunPlan({
    selections: [
      { track: "Target", taskID: "alpha" },
      { track: "Metric", taskID: "beta" },
    ],
    taskVariants: ["Ambiguous"],
    instructionConditions: ["Ordinary", "Generic invitation"],
    agentModel: LEGACY_SMOKE_PLAN.agentModel,
    answererModel: LEGACY_SMOKE_PLAN.answererModel,
    versions: LEGACY_SMOKE_PLAN.versions,
    settings: LEGACY_SMOKE_PLAN.settings,
  });
  const cells = buildRunMatrix(plan);

  assert.equal(Object.isFrozen(plan), true);
  assert.equal(Object.isFrozen(plan.selections), true);
  assert.deepEqual(cells.map(({ track, taskID, taskVariant, instructionCondition }) => ({ track, taskID, taskVariant, instructionCondition })), [
    { track: "Target", taskID: "alpha", taskVariant: "Ambiguous", instructionCondition: "Ordinary" },
    { track: "Target", taskID: "alpha", taskVariant: "Ambiguous", instructionCondition: "Generic invitation" },
    { track: "Metric", taskID: "beta", taskVariant: "Ambiguous", instructionCondition: "Ordinary" },
    { track: "Metric", taskID: "beta", taskVariant: "Ambiguous", instructionCondition: "Generic invitation" },
  ]);
  assert.equal(new Set(cells.map((cell) => cell.cellID)).size, 4);
});

test("the Runner compatibility preset has the exact existing eight-cell identity", () => {
  const plan = createRunPlan({ preset: "legacy-smoke", basePlan: LEGACY_SMOKE_PLAN });
  assert.deepEqual(buildRunMatrix(plan), buildLegacySmokeMatrix(LEGACY_SMOKE_PLAN));
});
