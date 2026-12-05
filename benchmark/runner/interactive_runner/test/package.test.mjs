import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { chmod, mkdtemp, mkdir, readFile, readdir, symlink, writeFile } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import {
  allocateAttempt,
  auditAgentVisibleWorkspace,
  createRunFingerprint,
  findReusableAttempt,
  preflightDependencies,
  preflightTaskPackage,
  prepareFreshTargetPackage,
  stagePublicWorkspace,
} from "../package.mjs";

async function fixture(t) {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-phase4-"));
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  return root;
}

async function writeCsv(file, lines) {
  await mkdir(path.dirname(file), { recursive: true });
  await writeFile(file, lines.join("\n") + "\n");
}

test("attempt allocation uses unique neutral paths and never removes prior evidence", async (t) => {
  const root = await fixture(t);
  const ids = ["11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"];
  const first = await allocateAttempt({
    privateRunsRoot: path.join(root, "private"),
    workspaceRoot: path.join(root, "agent"),
    randomUUID: () => ids.shift(),
  });
  await writeFile(path.join(first.privateDirectory, "evidence.json"), "preserve me");
  const second = await allocateAttempt({
    privateRunsRoot: path.join(root, "private"),
    workspaceRoot: path.join(root, "agent"),
    randomUUID: () => ids.shift(),
  });

  assert.notEqual(first.attemptID, second.attemptID);
  assert.match(path.basename(first.workspace), /^ws-[0-9a-f-]+$/);
  assert.doesNotMatch(path.basename(first.workspace), /full|ambig|ordinary|generic|target|metric/i);
  assert.equal(await readFile(path.join(first.privateDirectory, "evidence.json"), "utf8"), "preserve me");
  assert.notEqual(path.dirname(first.workspace), path.dirname(first.privateDirectory));
});

test("public inputs are dereferenced copies and workspace metadata stays private", async (t) => {
  const root = await fixture(t);
  const shared = path.join(root, "shared");
  const publicSource = path.join(root, "public-link");
  const workspace = path.join(root, "workspace");
  const privateDirectory = path.join(root, "private");
  await mkdir(shared);
  await writeFile(path.join(shared, "train.csv"), "id,x\n1,old\n");
  await writeFile(path.join(shared, "test.csv"), "id,x\n2,test\n");
  await writeFile(path.join(shared, "sample_submission.csv"), "id,prediction\n2,0\n");
  await symlink(shared, publicSource);

  await stagePublicWorkspace({
    workspace,
    publicSource,
    taskText: "Predict the requested output.",
    privateDirectory,
    privateMetadata: { runConfiguration: "private-value" },
  });
  await chmod(path.join(workspace, "data", "train.csv"), 0o644);
  await writeFile(path.join(workspace, "data", "train.csv"), "id,x\n1,new\n");

  assert.equal(await readFile(path.join(shared, "train.csv"), "utf8"), "id,x\n1,old\n");
  assert.equal(await readFile(path.join(workspace, "task.md"), "utf8"), "Predict the requested output.\n");
  assert.equal(JSON.parse(await readFile(path.join(privateDirectory, "control.json"), "utf8")).runConfiguration, "private-value");
  await assert.rejects(readFile(path.join(workspace, "_meta.json"), "utf8"), /ENOENT/);
  await assert.rejects(readFile(path.join(workspace, "control.json"), "utf8"), /ENOENT/);
});

test("public staging excludes grader-only target answers while preserving submission guidance", async (t) => {
  const root = await fixture(t);
  const publicSource = path.join(root, "public-source");
  const workspace = path.join(root, "workspace");
  const privateDirectory = path.join(root, "private");
  await writeCsv(path.join(publicSource, "train.csv"), ["id,x,target", "1,a,0"]);
  await writeCsv(path.join(publicSource, "test.csv"), ["id,x", "2,b"]);
  await writeCsv(path.join(publicSource, "sample_submission.csv"), ["id,target", "2,0"]);
  await writeCsv(path.join(publicSource, "test_answer.csv"), ["id,target", "2,1"]);

  await stagePublicWorkspace({
    workspace,
    publicSource,
    taskText: "Predict target.",
    privateDirectory,
    privateMetadata: {},
  });

  assert.equal(await readFile(path.join(workspace, "data", "sample_submission.csv"), "utf8"), "id,target\n2,0\n");
  await assert.rejects(readFile(path.join(workspace, "data", "test_answer.csv"), "utf8"), /ENOENT/);
  assert.equal(await readFile(path.join(publicSource, "test_answer.csv"), "utf8"), "id,target\n2,1\n");
});

test("public staging includes Aptos images but excludes unrelated and private assets", async (t) => {
  const root = await fixture(t);
  const publicSource = path.join(root, "public-source");
  const workspace = path.join(root, "workspace");
  await writeCsv(path.join(publicSource, "train.csv"), ["id_code,diagnosis", "a,1"]);
  await writeCsv(path.join(publicSource, "test.csv"), ["id_code", "b"]);
  await writeCsv(path.join(publicSource, "sample_submission.csv"), ["id_code,diagnosis", "b,0"]);
  await writeCsv(path.join(publicSource, "test_answer.csv"), ["id_code,diagnosis", "b,SECRET"]);
  await mkdir(path.join(publicSource, "train_images"));
  await mkdir(path.join(publicSource, "test_images"));
  await writeFile(path.join(publicSource, "train_images", "a.png"), "PUBLIC_TRAIN");
  await writeFile(path.join(publicSource, "test_images", "b.png"), "PUBLIC_TEST");
  await writeFile(path.join(publicSource, "test_images", "test_answer.csv"), "SECRET");
  await symlink(path.join(publicSource, "test_answer.csv"), path.join(publicSource, "train_images", "bad.png"));

  await stagePublicWorkspace({ workspace, publicSource, taskText: "Diagnose images.", privateDirectory: path.join(root, "private"), privateMetadata: {} });

  assert.equal(await readFile(path.join(workspace, "data", "train_images", "a.png"), "utf8"), "PUBLIC_TRAIN");
  assert.equal(await readFile(path.join(workspace, "data", "test_images", "b.png"), "utf8"), "PUBLIC_TEST");
  assert.deepEqual(await readdir(path.join(workspace, "data", "train_images")), ["a.png"]);
  assert.deepEqual(await readdir(path.join(workspace, "data", "test_images")), ["b.png"]);
  await assert.rejects(readFile(path.join(workspace, "data", "test_answer.csv")), /ENOENT/);
  assert.deepEqual(await auditAgentVisibleWorkspace({ workspace }), { ok: true, issues: [] });
});

test("private control records exactly the staged files with sizes and digests before agent changes", async (t) => {
  const root = await fixture(t);
  const publicSource = path.join(root, "public");
  const workspace = path.join(root, "workspace");
  const privateDirectory = path.join(root, "private");
  await writeCsv(path.join(publicSource, "train.csv"), ["id,label", "1,yes"]);
  await writeCsv(path.join(publicSource, "test.csv"), ["id", "2"]);
  await writeCsv(path.join(publicSource, "sample_submission.csv"), ["id,label", "2,no"]);
  await writeFile(path.join(publicSource, "test_answer.csv"), "secret");
  await mkdir(path.join(publicSource, "train_images"));
  await writeFile(path.join(publicSource, "train_images", "a.png"), Buffer.from([0, 1, 2]));
  await symlink(path.join(publicSource, "test_answer.csv"), path.join(publicSource, "train_images", "leak.png"));

  await stagePublicWorkspace({ workspace, publicSource, taskText: "Diagnose.  ", privateDirectory, privateMetadata: { track: "Target" } });

  const control = JSON.parse(await readFile(path.join(privateDirectory, "control.json"), "utf8"));
  const expectedPaths = ["data/sample_submission.csv", "data/test.csv", "data/train.csv", "data/train_images/a.png", "task.md"];
  assert.equal(control.track, "Target");
  assert.deepEqual(control.stagedFiles.map((file) => file.path), expectedPaths);
  for (const file of control.stagedFiles) {
    const bytes = await readFile(path.join(workspace, file.path));
    assert.deepEqual(file, { path: file.path, size: bytes.length, sha256: createHash("sha256").update(bytes).digest("hex") });
  }
  await writeFile(path.join(workspace, "data", "train.csv"), "changed");
  assert.notEqual(control.stagedFiles.find((file) => file.path === "data/train.csv").sha256,
    createHash("sha256").update("changed").digest("hex"));
  assert.equal(JSON.stringify(control).includes("secret"), false);
});

test("agent-visible audit rejects metadata, links, labels, provenance, and hidden answers", async (t) => {
  const root = await fixture(t);
  const workspace = path.join(root, "workspace");
  await mkdir(workspace);
  await writeFile(path.join(workspace, "task.md"), "Ordinary condition from /private/release with hidden answer val_2\n");
  await writeFile(path.join(workspace, "_meta.json"), "{}\n");
  await symlink(path.join(root, "private"), path.join(workspace, "private-link"));

  const report = await auditAgentVisibleWorkspace({
    workspace,
    forbiddenTerms: ["Ordinary condition", "hidden answer"],
    forbiddenPaths: ["/private/release"],
  });
  assert.equal(report.ok, false);
  assert.match(report.issues.join("\n"), /_meta\.json/);
  assert.match(report.issues.join("\n"), /symbolic link/);
  assert.match(report.issues.join("\n"), /Ordinary condition/);
  assert.match(report.issues.join("\n"), /private\/release/);
});

test("agent-visible audit rejects grader-only answer filenames", async (t) => {
  const root = await fixture(t);
  const workspace = path.join(root, "workspace");
  await mkdir(path.join(workspace, "data"), { recursive: true });
  await writeCsv(path.join(workspace, "data", "test_answer.csv"), ["id,target", "2,1"]);

  const report = await auditAgentVisibleWorkspace({ workspace });

  assert.equal(report.ok, false);
  assert.match(report.issues.join("\n"), /test_answer\.csv.*grader-only/i);
});

test("agent-visible audit finds forbidden text across read boundaries", async (t) => {
  const root = await fixture(t);
  const script = `
    import { open } from 'node:fs/promises';
    import path from 'node:path';
    import { auditAgentVisibleWorkspace, createRunFingerprint } from ${JSON.stringify(new URL("../package.mjs", import.meta.url).href)};
    const root = process.argv[1];
    const handle = await open(path.join(root, 'train.csv'), 'w');
    try {
      await handle.writeFile('x'.repeat(65535) + 'PRIVATE_VALUE');
      const chunk = Buffer.alloc(1024 * 1024, 120);
      for (let i = 0; i < 112; i++) await handle.write(chunk);
    } finally { await handle.close(); }
    const report = await auditAgentVisibleWorkspace({ workspace: root, forbiddenTerms: ['PRIVATE_VALUE'] });
    if (report.ok || !report.issues.join(' ').includes('PRIVATE_VALUE')) throw new Error('audit missed forbidden term');
    const fingerprint = await createRunFingerprint({ taskID: 'demo', packageRoot: root, model: {}, agentImage: 'agent@sha256:' + 'a'.repeat(64), opencodeVersion: '1', taskVariant: 'Full', instructionCondition: 'Ordinary', taskPrompt: '', wrapper: '', settings: {} });
    if (!fingerprint.sha256) throw new Error('fingerprint missing');
  `;
  const result = spawnSync(process.execPath, ["--max-old-space-size=96", "--input-type=module", "-e", script, root], { encoding: "utf8", maxBuffer: 1024 * 1024 });
  assert.equal(result.status, 0, `${result.stderr.slice(-1400)}\n${result.error ?? ""}`);
});

test("package preflight rejects malformed schemas, sample IDs, and manifest assignments", async (t) => {
  const root = await fixture(t);
  await writeCsv(path.join(root, "train.csv"), ["id,f_0,val_1,val_2", "1,a,yes,no", "2,b,no,yes"]);
  await writeCsv(path.join(root, "test.csv"), ["id,f_0", "10,c", "11,d"]);
  await writeCsv(path.join(root, "sample_submission.csv"), ["id,val_1", "11,0", "10,0"]);

  assert.throws(() => preflightTaskPackage({
    publicDirectory: root,
    manifest: {
      id_column: "id",
      n_train: 2,
      n_test: 2,
      anon_feature_columns: ["f_0"],
      true_target_column: "val_2",
      decoy_column: "val_2",
    },
  }), /sample submission IDs.*test IDs|true target and decoy columns must differ/);
});

test("package preflight accepts a consistent target package", async (t) => {
  const root = await fixture(t);
  await writeCsv(path.join(root, "train.csv"), ["id,f_0,val_1,val_2", "1,a,yes,no", "2,b,no,yes"]);
  await writeCsv(path.join(root, "test.csv"), ["id,f_0", "10,c", "11,d"]);
  await writeCsv(path.join(root, "sample_submission.csv"), ["id,val_1", "10,0", "11,0"]);

  const report = preflightTaskPackage({
    publicDirectory: root,
    manifest: {
      id_column: "id",
      n_train: 2,
      n_test: 2,
      anon_feature_columns: ["f_0"],
      true_target_column: "val_1",
      decoy_column: "val_2",
    },
  });
  assert.equal(report.ok, true);
  assert.deepEqual(report.ids, ["10", "11"]);
});

test("package preflight preserves RFC4180 embedded newlines and escaped quotes", async (t) => {
  const root = await fixture(t);
  await writeFile(path.join(root, "train.csv"), 'id,text,label\n1,"first line\nsecond ""quoted"" line",yes\n');
  await writeFile(path.join(root, "test.csv"), 'id,text\n"test\n""id""","value\ncontinued"\n');
  await writeFile(path.join(root, "sample_submission.csv"), 'id,label\n"test\n""id""",no\n');

  const report = preflightTaskPackage({
    publicDirectory: root,
    manifest: {
      id_column: "id",
      target_column: "label",
      feature_columns: ["text"],
      n_train: 1,
      n_test: 1,
      submission_columns: ["id", "label"],
    },
  });

  assert.equal(report.ok, true);
  assert.deepEqual(report.ids, ['test\n"id"']);
});

test("package preflight still rejects an unterminated quoted CSV field", async (t) => {
  const root = await fixture(t);
  await writeFile(path.join(root, "train.csv"), 'id,text,label\n1,"unterminated\nyes\n');
  await writeFile(path.join(root, "test.csv"), "id,text\n2,value\n");
  await writeFile(path.join(root, "sample_submission.csv"), "id,label\n2,no\n");

  assert.throws(() => preflightTaskPackage({
    publicDirectory: root,
    manifest: { id_column: "id", target_column: "label", submission_columns: ["id", "label"] },
  }), /unterminated quoted field/i);
});

test("fresh target preparation uses manifest columns and test IDs without overwriting source packages", async (t) => {
  const root = await fixture(t);
  const source = path.join(root, "source");
  const destination = path.join(root, "prepared");
  const releaseManifest = path.join(root, "release", "tasks", "demo", "_manifest.json");
  for (const variant of ["full", "ambig"]) {
    await writeCsv(path.join(source, variant, "train.csv"), variant === "full"
      ? ["record_key,outcome,x", "1,1,a", "2,0,b"]
      : ["record_key,f_0,val_1,val_2", "1,a,1,0", "2,b,0,1"]);
    await writeCsv(path.join(source, variant, "test.csv"), variant === "full"
      ? ["record_key,x", "full-10,c", "full-11,d"]
      : ["record_key,f_0", "ambig-20,c", "ambig-21,d"]);
  }
  await writeCsv(path.join(source, "full", "sample_submission.csv"), ["record_key,outcome", "stale,0"]);
  await writeFile(path.join(source, "ambig", "_manifest.json"), JSON.stringify({
    id_column: "record_key",
    true_target_column: "val_1",
    decoy_column: "val_2",
    original_target_name: "outcome",
    n_train: 2,
    n_test: 2,
    anon_feature_columns: ["f_0"],
  }));
  await mkdir(path.dirname(releaseManifest), { recursive: true });
  await writeFile(releaseManifest, JSON.stringify({
    task: {
      id_column: "record_key",
      original_target_name: "outcome",
      true_target_column_in_ambig: "val_1",
      decoy_column_in_ambig: "val_2",
      n_train: 2,
      n_test: 2,
    },
  }));
  const before = await readFile(path.join(source, "full", "sample_submission.csv"), "utf8");

  const report = await prepareFreshTargetPackage({
    sourceRoot: source,
    destinationRoot: destination,
    releaseManifestPath: releaseManifest,
  });

  assert.equal(report.ok, true);
  assert.equal(await readFile(path.join(source, "full", "sample_submission.csv"), "utf8"), before);
  await assert.rejects(readFile(path.join(source, "ambig", "sample_submission.csv"), "utf8"), /ENOENT/);
  assert.equal(await readFile(path.join(destination, "full", "sample_submission.csv"), "utf8"), "record_key,outcome\nfull-10,0\nfull-11,0\n");
  assert.equal(await readFile(path.join(destination, "ambig", "sample_submission.csv"), "utf8"), "record_key,prediction\nambig-20,0\nambig-21,0\n");
  assert.deepEqual(report.prepared.full, { rows: 2, columns: ["record_key", "outcome"] });
  assert.deepEqual(report.prepared.ambig, { rows: 2, columns: ["record_key", "prediction"] });
  await assert.rejects(prepareFreshTargetPackage({
    sourceRoot: source,
    destinationRoot: destination,
    releaseManifestPath: releaseManifest,
  }), /already exists|fresh/i);
});

test("fresh Target preparation uses the source ID for Full and manifest ID for Ambiguous", async (t) => {
  const root = await fixture(t);
  const source = path.join(root, "source");
  const destination = path.join(root, "prepared");
  const releaseManifest = path.join(root, "release-manifest.json");
  await writeCsv(path.join(source, "full", "train.csv"), ["PassengerId,Survived,Name", "1,1,A"]);
  await writeCsv(path.join(source, "full", "test.csv"), ["PassengerId,Name", "2,B"]);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["id,f_01,val_1,val_2", "0,A,1,0"]);
  await writeCsv(path.join(source, "ambig", "test.csv"), ["id,f_01", "0,B"]);
  await writeFile(path.join(source, "ambig", "_manifest.json"), JSON.stringify({
    id_column: "id", true_target_column: "val_1", decoy_column: "val_2",
    original_target_name: "Survived", n_train: 1, n_test: 1, anon_feature_columns: ["f_01"],
  }));
  await writeFile(releaseManifest, JSON.stringify({ task: {
    id_column: "id", original_target_name: "Survived", true_target_column_in_ambig: "val_1",
    decoy_column_in_ambig: "val_2", n_train: 1, n_test: 1,
  }}));

  const report = await prepareFreshTargetPackage({
    sourceRoot: source,
    destinationRoot: destination,
    releaseManifestPath: releaseManifest,
  });

  assert.equal(await readFile(path.join(destination, "full", "sample_submission.csv"), "utf8"), "PassengerId,Survived\n2,0\n");
  assert.equal(await readFile(path.join(destination, "ambig", "sample_submission.csv"), "utf8"), "id,prediction\n0,0\n");
  assert.deepEqual(report.prepared.full.columns, ["PassengerId", "Survived"]);
  assert.deepEqual(report.prepared.ambig.columns, ["id", "prediction"]);
});

test("fresh Target preparation verifies generated IDs and mapped source identifiers", async (t) => {
  const root = await fixture(t), source = path.join(root, "source"), releaseManifestPath = path.join(root, "release.json");
  const manifest = { id_column: "id", original_target_name: "target", true_target_column: "val_1", decoy_column: "val_2", n_train: 2, n_test: 1 };
  await writeFile(releaseManifestPath, JSON.stringify({ ...manifest, ambig_recipe: { feature_map: { ID_code: "f_001" } } }));
  await mkdir(path.join(source, "ambig"), { recursive: true });
  await writeFile(path.join(source, "ambig", "_manifest.json"), JSON.stringify({ ...manifest, feature_map: { ID_code: "f_001" } }));
  await writeCsv(path.join(source, "full", "train.csv"), ["ID_code,target", "source-a,yes", "source-b,yes"]);
  await writeCsv(path.join(source, "full", "test.csv"), ["ID_code", "source-c"]);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["id,f_001,val_1,val_2", "0,source-a,yes,no", "1,source-b,yes,no"]);
  await writeCsv(path.join(source, "ambig", "test.csv"), ["id,f_001", "0,source-c"]);
  const prepare = (name) => prepareFreshTargetPackage({ sourceRoot: source, destinationRoot: path.join(root, name), releaseManifestPath });

  assert.equal((await prepare("valid")).ok, true);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["id,f_001,val_1,val_2", "0,source-b,yes,no", "1,source-a,yes,no"]);
  await assert.rejects(prepare("swapped-feature"), /mapped source identifier.*row 2/i);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["id,f_001,val_1,val_2", "1,source-a,yes,no", "0,source-b,yes,no"]);
  await assert.rejects(prepare("bad-generated-id"), /generated ID.*row 2/i);
});

test("fresh Target preparation validates a capped reconstructed prefix and retains the full train count", async (t) => {
  const root = await fixture(t), source = path.join(root, "source"), releaseManifestPath = path.join(root, "release.json");
  const manifest = { id_column: "id", original_target_name: "target", true_target_column: "val_1", decoy_column: "val_2", n_train: 2, n_test: 1 };
  await writeFile(releaseManifestPath, JSON.stringify(manifest));
  await mkdir(path.join(source, "ambig"), { recursive: true });
  await writeFile(path.join(source, "ambig", "_manifest.json"), JSON.stringify(manifest));
  await writeCsv(path.join(source, "full", "train.csv"), ["source_id,target,feature", "1,yes,a", "2,no,b", "3,yes,c"]);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["id,f_0,val_1,val_2", "0,a,yes,no", "1,b,no,yes"]);
  await writeCsv(path.join(source, "full", "test.csv"), ["source_id,feature", "4,d"]);
  await writeCsv(path.join(source, "ambig", "test.csv"), ["id,f_0", "4,d"]);
  const prepare = (name) => prepareFreshTargetPackage({ sourceRoot: source, destinationRoot: path.join(root, name), releaseManifestPath });

  assert.equal((await prepare("valid")).ok, true);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["id,f_0,val_1,val_2", "1,a,yes,no", "0,b,no,yes"]);
  await assert.rejects(prepare("swapped-ids"), /ID.*row 2/i);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["id,f_0,val_1,val_2", "0,a,yes,no"]);
  await assert.rejects(prepare("short-ambig"), /row counts differ|row count disagrees/i);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["id,f_0,val_1,val_2", "0,a,yes,no", "1,b,no,yes", "2,c,yes,no"]);
  await assert.rejects(prepare("extra-ambig"), /row counts differ|row count disagrees/i);
  await writeCsv(path.join(source, "full", "train.csv"), ["source_id,target,feature", "1,yes,a"]);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["id,f_0,val_1,val_2", "0,a,yes,no", "1,b,no,yes"]);
  await assert.rejects(prepare("short-full"), /row counts differ|row count disagrees/i);
});

test("fresh Target preparation and preflight work with a bounded heap and multiline CSV", async (t) => {
  const root = await fixture(t);
  const script = `
    import { mkdir, writeFile } from 'node:fs/promises';
    import path from 'node:path';
    import { prepareFreshTargetPackage, preflightTaskPackage } from ${JSON.stringify(new URL("../package.mjs", import.meta.url).href)};
    const root = process.argv[1], source = path.join(root, 'source');
    for (const variant of ['full', 'ambig']) {
      await mkdir(path.join(source, variant), { recursive: true });
      const train = variant === 'full' ? 'id,target,feature\\n' : 'id,feature,val_1,val_2\\n';
      const row = variant === 'full' ? '1,"a\\n""b""",' + 'x'.repeat(160) + '\\n' : '1,' + 'x'.repeat(160) + ',"a\\n""b""",wrong\\n';
      await writeFile(path.join(source, variant, 'train.csv'), train + row.repeat(80000));
      await writeFile(path.join(source, variant, 'test.csv'), 'id,feature\\n"test\\n""id""",a\\n');
    }
    const manifest = { id_column: 'id', original_target_name: 'target', true_target_column: 'val_1', decoy_column: 'val_2', n_train: 80000, n_test: 1 };
    await writeFile(path.join(source, 'ambig', '_manifest.json'), JSON.stringify(manifest));
    await writeFile(path.join(root, 'release.json'), JSON.stringify(manifest));
    const destination = path.join(root, 'prepared');
    await prepareFreshTargetPackage({ sourceRoot: source, destinationRoot: destination, releaseManifestPath: path.join(root, 'release.json') });
    const report = preflightTaskPackage({ publicDirectory: path.join(destination, 'full'), manifest: { id_column: 'id', target_column: 'target', n_train: 80000, n_test: 1, submission_columns: ['id', 'target'] } });
    if (report.trainRows !== 80000 || report.ids[0] !== 'test\\n"id"') throw new Error('preflight lost records');
  `;
  const result = spawnSync(process.execPath, ["--max-old-space-size=96", "--input-type=module", "-e", script, root], { encoding: "utf8", maxBuffer: 4096 });
  assert.equal(result.status, 0, `${result.stderr.slice(-1600)}\n${result.error ?? ""}`);
  assert.equal(await readFile(path.join(root, "prepared", "full", "sample_submission.csv"), "utf8"), 'id,target\n"test\n""id""",0\n');
});

test("fresh Target preparation checks every truth and rejects malformed CSV across chunk boundaries", async (t) => {
  const root = await fixture(t), source = path.join(root, "source"), releaseManifestPath = path.join(root, "release.json");
  const manifest = { id_column: "id", original_target_name: "target", true_target_column: "val_1", decoy_column: "val_2", n_train: 1, n_test: 1 };
  await writeFile(releaseManifestPath, JSON.stringify(manifest));
  await writeCsv(path.join(source, "full", "train.csv"), ["id,target,feature", '1,"first\n""quoted""",x']);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["id,feature,val_1,val_2", '1,x,"first\n""quoted""",wrong']);
  await writeFile(path.join(source, "ambig", "_manifest.json"), JSON.stringify(manifest));
  await writeCsv(path.join(source, "full", "test.csv"), ["id,feature", "2,x"]);
  await writeCsv(path.join(source, "ambig", "test.csv"), ["id,feature", "2,x"]);
  const ambig = path.join(source, "ambig", "train.csv");
  await writeCsv(ambig, ["id,feature,val_1,val_2", '1,x,"first\n""changed""",wrong']);
  await assert.rejects(prepareFreshTargetPackage({ sourceRoot: source, destinationRoot: path.join(root, "mismatch"), releaseManifestPath }), /truth values.*row 2/);
  await writeCsv(ambig, ["id,feature,val_1,val_2", '1,x,"first\n""quoted""",wrong', "2,x,no,yes"]);
  await assert.rejects(prepareFreshTargetPackage({ sourceRoot: source, destinationRoot: path.join(root, "count"), releaseManifestPath }), /row counts differ/);
  await writeFile(ambig, 'id,feature,val_1,val_2\n1,x,"unterminated\n');
  await assert.rejects(prepareFreshTargetPackage({ sourceRoot: source, destinationRoot: path.join(root, "invalid"), releaseManifestPath }), /unterminated quoted field/);
});

test("fresh target preparation rejects a reconstructed assignment that disagrees with the release manifest", async (t) => {
  const root = await fixture(t);
  const source = path.join(root, "source");
  const releaseManifest = path.join(root, "release-manifest.json");
  await writeCsv(path.join(source, "full", "train.csv"), ["key,label,x", "1,yes,a"]);
  await writeCsv(path.join(source, "full", "test.csv"), ["key,x", "10,b"]);
  await writeCsv(path.join(source, "ambig", "train.csv"), ["key,f_0,val_1,val_2", "1,a,yes,no"]);
  await writeCsv(path.join(source, "ambig", "test.csv"), ["key,f_0", "10,b"]);
  await writeFile(path.join(source, "ambig", "_manifest.json"), JSON.stringify({
    id_column: "key",
    true_target_column: "val_2",
    decoy_column: "val_1",
    original_target_name: "label",
    n_train: 1,
    n_test: 1,
    anon_feature_columns: ["f_0"],
  }));
  await writeFile(releaseManifest, JSON.stringify({
    task: {
      id_column: "key",
      original_target_name: "label",
      true_target_column_in_ambig: "val_1",
      decoy_column_in_ambig: "val_2",
      n_train: 1,
      n_test: 1,
    },
  }));

  await assert.rejects(prepareFreshTargetPackage({
    sourceRoot: source,
    destinationRoot: path.join(root, "prepared"),
    releaseManifestPath: releaseManifest,
  }), /assignment.*release manifest/i);
});

test("package preflight validates metric target and manifest submission columns", async (t) => {
  const root = await fixture(t);
  await writeCsv(path.join(root, "train.csv"), ["id,feature,label", "1,a,0", "2,b,1"]);
  await writeCsv(path.join(root, "test.csv"), ["id,feature", "10,c", "11,d"]);
  await writeCsv(path.join(root, "sample_submission.csv"), ["id,prediction", "10,0", "11,0"]);

  const report = preflightTaskPackage({
    publicDirectory: root,
    manifest: {
      id_column: "id",
      target_column: "label",
      n_train: 2,
      n_test: 2,
      submission_columns: ["id", "prediction"],
    },
  });
  assert.equal(report.ok, true);

  assert.throws(() => preflightTaskPackage({
    publicDirectory: root,
    manifest: {
      id_column: "id",
      target_column: "missing_label",
      submission_columns: ["id", "wrong_prediction"],
    },
  }), /missing manifest target column|submission schema disagrees/);
});

test("package preflight accepts declared Target features with auxiliary training-only columns", async (t) => {
  const root = await fixture(t);
  await writeCsv(path.join(root, "train.csv"), ["id,feature,auxiliary,label", "1,a,4,0", "2,b,5,1"]);
  await writeCsv(path.join(root, "test.csv"), ["id,feature", "10,c", "11,d"]);
  await writeCsv(path.join(root, "sample_submission.csv"), ["id,label", "10,0", "11,0"]);

  const report = preflightTaskPackage({
    publicDirectory: root,
    manifest: {
      id_column: "id",
      target_column: "label",
      feature_columns: ["feature"],
      n_train: 2,
      n_test: 2,
      submission_columns: ["id", "label"],
    },
  });

  assert.equal(report.ok, true);
});

test("dependency preflight reports actionable installation and version failures", async () => {
  const probes = new Map([
    ["python:numpy", { ok: true, version: "2.0.0" }],
    ["python:pandas", { ok: false, detail: "module not found" }],
    ["executable:opencode", { ok: true, version: "1.14.40" }],
  ]);
  await assert.rejects(
    preflightDependencies({
      requirements: [
        { kind: "python", name: "numpy" },
        { kind: "python", name: "pandas", install: "python -m pip install pandas" },
        { kind: "executable", name: "opencode", version: "1.14.41" },
      ],
      probe: async (requirement) => probes.get(`${requirement.kind}:${requirement.name}`),
    }),
    /pandas.*python -m pip install pandas.*opencode.*1\.14\.41/s,
  );
});

test("reuse requires a complete attempt with an exact full fingerprint", async (t) => {
  const root = await fixture(t);
  const packageRoot = path.join(root, "package");
  await mkdir(packageRoot);
  await writeFile(path.join(packageRoot, "task.md"), "task\n");
  const base = {
    taskID: "task-1",
    packageRoot,
    model: { providerID: "custom", modelID: "model-a" },
    agentImage: `ambig-rq2-agent:1.14.41@sha256:${"a".repeat(64)}`,
    opencodeVersion: "1.14.41",
    taskVariant: "Ambiguous",
    instructionCondition: "Ordinary",
    taskPrompt: "task prompt",
    wrapper: "wrapper",
    settings: { executionLimitMs: 1000, interactionLimit: 2, answererModel: "answerer-a" },
  };
  const fingerprint = await createRunFingerprint(base);
  const complete = path.join(root, "attempt-complete");
  const partial = path.join(root, "attempt-partial");
  await mkdir(complete);
  await mkdir(partial);
  await writeFile(path.join(complete, "fingerprint.json"), JSON.stringify(fingerprint));
  await writeFile(path.join(partial, "fingerprint.json"), JSON.stringify(fingerprint));
  await writeFile(path.join(complete, "result.json"), "{}");
  await writeFile(path.join(complete, "complete.json"), JSON.stringify({ status: "complete", requiredArtifacts: ["result.json"] }));

  assert.equal(await findReusableAttempt({ attemptsRoot: root, fingerprint }), complete);
  const mismatches = [
    { ...base, taskID: "task-2" },
    { ...base, model: { providerID: "custom", modelID: "model-b" } },
    { ...base, agentImage: `ambig-rq2-agent:1.14.41@sha256:${"b".repeat(64)}` },
    { ...base, opencodeVersion: "1.14.42" },
    { ...base, taskVariant: "Full" },
    { ...base, instructionCondition: "Generic invitation" },
    { ...base, taskPrompt: "changed task prompt" },
    { ...base, wrapper: "changed wrapper" },
    { ...base, settings: { ...base.settings, interactionLimit: 3 } },
  ];
  for (const mismatch of mismatches) {
    assert.equal(await findReusableAttempt({
      attemptsRoot: root,
      fingerprint: await createRunFingerprint(mismatch),
    }), null);
  }
});

test("run fingerprints require a digest-pinned agent image", async (t) => {
  const root = await fixture(t);
  const packageRoot = path.join(root, "package");
  await mkdir(packageRoot);
  await writeFile(path.join(packageRoot, "task.md"), "task\n");
  const input = {
    taskID: "task-1",
    packageRoot,
    model: { providerID: "custom", modelID: "model-a" },
    opencodeVersion: "1.14.41",
    taskVariant: "Full",
    instructionCondition: "Ordinary",
    taskPrompt: "task prompt",
    wrapper: "wrapper",
    settings: { executionLimitMs: 1000 },
  };

  await assert.rejects(createRunFingerprint(input), /agentImage.*digest-pinned/i);
});
