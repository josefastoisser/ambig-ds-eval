import { spawnSync } from "node:child_process";
import { createHash, randomUUID as nodeRandomUUID } from "node:crypto";
import {
  appendFile,
  cp,
  lstat,
  mkdir,
  open,
  readFile,
  readdir,
  realpath,
  unlink,
  writeFile,
} from "node:fs/promises";
import { closeSync, createReadStream, openSync, readSync } from "node:fs";
import { StringDecoder } from "node:string_decoder";
import path from "node:path";

const CONTROL_FILE_NAMES = new Set(["_meta.json", "_sandbox_deny_paths.json", "control.json"]);
const GRADER_ONLY_FILE_NAMES = new Set(["test_answer.csv"]);
const PUBLIC_TASK_FILE_NAMES = Object.freeze(["train.csv", "test.csv", "sample_submission.csv"]);
const PUBLIC_IMAGE_DIRECTORY_NAMES = Object.freeze(["train_images", "test_images"]);

function stable(value) {
  if (Array.isArray(value)) return value.map(stable);
  if (!value || typeof value !== "object") return value;
  return Object.fromEntries(Object.keys(value).sort().map((key) => [key, stable(value[key])]));
}

function stableJSON(value) {
  return JSON.stringify(stable(value));
}

function digest(value) {
  return createHash("sha256").update(value).digest("hex");
}

async function pathExists(file) {
  try {
    await lstat(file);
    return true;
  } catch (error) {
    if (error.code === "ENOENT") return false;
    throw error;
  }
}

async function listTree(root, relative = "") {
  const directory = path.join(root, relative);
  const entries = await readdir(directory, { withFileTypes: true });
  const output = [];
  for (const entry of entries.sort((left, right) => left.name.localeCompare(right.name))) {
    const child = path.join(relative, entry.name);
    output.push(child);
    if (entry.isDirectory() && !entry.isSymbolicLink()) output.push(...await listTree(root, child));
  }
  return output;
}

async function hashTree(root) {
  const resolved = path.resolve(root);
  const files = [];
  for (const relative of await listTree(resolved)) {
    const file = path.join(resolved, relative);
    const info = await lstat(file);
    if (info.isSymbolicLink()) {
      throw new Error(`package contains a symbolic link: ${relative}`);
    }
    if (info.isFile()) {
      const hash = createHash("sha256");
      for await (const chunk of createReadStream(file)) hash.update(chunk);
      files.push({ path: relative, sha256: hash.digest("hex") });
    }
  }
  return digest(stableJSON(files));
}

async function stagedFileInventory(root) {
  const files = [];
  for (const relative of await listTree(root)) {
    const file = path.join(root, relative);
    const info = await lstat(file);
    if (info.isSymbolicLink()) throw new Error(`staged workspace contains a symbolic link: ${relative}`);
    if (!info.isFile()) continue;
    const hash = createHash("sha256");
    for await (const chunk of createReadStream(file)) hash.update(chunk);
    files.push({ path: relative.split(path.sep).join("/"), size: info.size, sha256: hash.digest("hex") });
  }
  return files.sort((left, right) => left.path < right.path ? -1 : left.path > right.path ? 1 : 0);
}

function parseCsv(text, fileName) {
  const input = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  const rows = [];
  let values = [];
  let value = "";
  let quoted = false;
  let closedQuote = false;
  const finishRecord = () => {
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
      if (character === ",") {
        values.push(value);
        value = "";
        closedQuote = false;
      } else if (character === "\n") finishRecord();
      else throw new Error(`${fileName} contains invalid characters after a quoted field`);
    } else if (character === '"') {
      if (value !== "") throw new Error(`${fileName} contains a quote in an unquoted field`);
      quoted = true;
    } else if (character === ",") {
      values.push(value);
      value = "";
    } else if (character === "\n") finishRecord();
    else value += character;
  }
  if (quoted) throw new Error(`${fileName} contains an unterminated quoted field`);
  if (values.length > 0 || value !== "" || closedQuote) finishRecord();
  if (rows.length === 0) throw new Error(`${fileName} is empty`);
  const columns = rows[0];
  if (new Set(columns).size !== columns.length) throw new Error(`${fileName} has duplicate columns`);
  const records = rows.slice(1).map((values, index) => {
    if (values.length !== columns.length) throw new Error(`${fileName} row ${index + 2} has the wrong number of columns`);
    return Object.fromEntries(columns.map((column, columnIndex) => [column, values[columnIndex]]));
  });
  return { columns, records };
}

// Yield one validated CSV record at a time. The decoder and parser state survive
// chunk boundaries (including CRLF, escaped quotes and UTF-8 characters).
function* csvRows(file, name) {
  const fd = openSync(file, "r");
  try {
    const decoder = new StringDecoder("utf8");
    const buffer = Buffer.allocUnsafe(64 * 1024);
    let fields = [], field = "", quoted = false, closed = false, pendingQuote = false;
    let pendingCR = false, count = 0;
    const finish = () => {
      fields.push(field);
      const row = fields;
      fields = []; field = ""; closed = false;
      if (row.length === 1 && row[0] === "") return null;
      count += 1;
      return row;
    };
    let size;
    do {
      size = readSync(fd, buffer, 0, buffer.length, null);
      const text = size ? decoder.write(buffer.subarray(0, size)) : decoder.end();
      for (let index = 0; index < text.length; index += 1) {
        let character = text[index];
        if (pendingCR) {
          pendingCR = false;
          if (character === "\n") continue;
        }
        if (character === "\r") { character = "\n"; pendingCR = true; }
        if (pendingQuote) {
          pendingQuote = false;
          if (character === '"') { field += '"'; continue; }
          quoted = false; closed = true;
        }
        if (quoted) {
          if (character === '"') pendingQuote = true;
          else field += character;
        } else if (closed) {
          if (character === ",") { fields.push(field); field = ""; closed = false; }
          else if (character === "\n") { const row = finish(); if (row) yield row; }
          else throw new Error(`${name} contains invalid characters after a quoted field`);
        } else if (character === '"') {
          if (field !== "") throw new Error(`${name} contains a quote in an unquoted field`);
          quoted = true;
        } else if (character === ",") { fields.push(field); field = ""; }
        else if (character === "\n") { const row = finish(); if (row) yield row; }
        else field += character;
      }
    } while (size);
    if (pendingQuote) { quoted = false; closed = true; }
    if (quoted) throw new Error(`${name} contains an unterminated quoted field`);
    if (fields.length || field !== "" || closed) { const row = finish(); if (row) yield row; }
    if (!count) throw new Error(`${name} is empty`);
  } finally { closeSync(fd); }
}

function csvTable(file, name) {
  let rows;
  try { rows = csvRows(file, name); }
  catch (error) { if (error.code === "ENOENT") throw new Error(`${name} is missing`); throw error; }
  let columns;
  try { columns = rows.next().value; }
  catch (error) { rows.return(); if (error.code === "ENOENT") throw new Error(`${name} is missing`); throw error; }
  if (!columns) { rows.return(); throw new Error(`${name} is empty`); }
  if (new Set(columns).size !== columns.length) { rows.return(); throw new Error(`${name} has duplicate columns`); }
  return {
    columns,
    *[Symbol.iterator]() {
      let index = 1;
      try {
        for (const values of rows) {
          index += 1;
          if (values.length !== columns.length) throw new Error(`${name} row ${index} has the wrong number of columns`);
          yield values;
        }
      } finally { rows.return(); }
    },
  };
}

function requireManifestString(manifest, key) {
  if (typeof manifest[key] !== "string" || manifest[key] === "") throw new Error(`manifest ${key} must be a non-empty string`);
  return manifest[key];
}

function sameSequence(left, right) {
  return left.length === right.length && left.every((value, index) => value === right[index]);
}

export async function allocateAttempt({ privateRunsRoot, workspaceRoot, randomUUID = nodeRandomUUID }) {
  await mkdir(path.resolve(privateRunsRoot), { recursive: true });
  await mkdir(path.resolve(workspaceRoot), { recursive: true });
  for (let count = 0; count < 100; count += 1) {
    const attemptID = randomUUID();
    const privateDirectory = path.join(path.resolve(privateRunsRoot), `attempt-${attemptID}`);
    const workspace = path.join(path.resolve(workspaceRoot), `ws-${attemptID}`);
    try {
      await mkdir(privateDirectory, { recursive: false });
      try {
        await mkdir(workspace, { recursive: false });
      } catch (error) {
        throw new Error(`could not allocate neutral workspace ${workspace}: ${error.message}`);
      }
      return { attemptID, privateDirectory, workspace };
    } catch (error) {
      if (error.code !== "EEXIST") throw error;
    }
  }
  throw new Error("could not allocate a unique attempt after 100 tries");
}

export async function stagePublicWorkspace({ workspace, publicSource, taskText, privateDirectory, privateMetadata }) {
  const source = await realpath(publicSource);
  const destination = path.resolve(workspace);
  if (destination === source || destination.startsWith(`${source}${path.sep}`)) {
    throw new Error("workspace must not be inside the shared public source");
  }
  await mkdir(destination, { recursive: true });
  const dataDirectory = path.join(destination, "data");
  await mkdir(dataDirectory, { recursive: false });
  for (const name of PUBLIC_TASK_FILE_NAMES) {
    await cp(path.join(source, name), path.join(dataDirectory, name), {
      dereference: true,
      errorOnExist: true,
      force: false,
    });
  }
  // Image assets are public inputs, but only copy regular files from the two
  // known input directories; never dereference a link into private material.
  for (const name of PUBLIC_IMAGE_DIRECTORY_NAMES) {
    const imageSource = path.join(source, name);
    if (!await pathExists(imageSource)) continue;
    if (!(await lstat(imageSource)).isDirectory()) throw new Error(`${name} must be a directory`);
    const imageDestination = path.join(dataDirectory, name);
    await mkdir(imageDestination);
    for (const entry of await readdir(imageSource, { withFileTypes: true })) {
      if (entry.isSymbolicLink()) continue;
      if (!entry.isFile() || !/\.(?:png|jpe?g)$/i.test(entry.name)) continue;
      await cp(path.join(imageSource, entry.name), path.join(imageDestination, entry.name), {
        dereference: false, errorOnExist: true, force: false,
      });
    }
  }
  await writeFile(path.join(destination, "task.md"), `${taskText.replace(/\s+$/, "")}\n`, { flag: "wx" });
  await mkdir(privateDirectory, { recursive: true });
  const stagedFiles = await stagedFileInventory(destination);
  await writeFile(path.join(privateDirectory, "control.json"), `${JSON.stringify({ ...privateMetadata, stagedFiles }, null, 2)}\n`, { flag: "wx" });
}

export async function cleanupFinalizedInputCopies({ workspace, publicSource, privateDirectory }) {
  const outcome = JSON.parse(await readFile(path.join(privateDirectory, "outcome.json"), "utf8"));
  const complete = JSON.parse(await readFile(path.join(privateDirectory, "complete.json"), "utf8"));
  if (complete.status !== "complete" || !["passed", "failed"].includes(outcome.grader?.status)
      || outcome.failure?.infrastructure !== false) return;
  const workspaceInfo = await lstat(workspace);
  if (!workspaceInfo.isDirectory() || workspaceInfo.isSymbolicLink()) throw new Error("input cleanup requires a real workspace directory");
  const workspaceRoot = await realpath(workspace);
  const sourceRoot = await realpath(publicSource);
  const inside = (file, root) => file.startsWith(`${root}${path.sep}`);
  if (workspaceRoot === sourceRoot
      || inside(workspaceRoot, sourceRoot) || inside(sourceRoot, workspaceRoot)) {
    throw new Error("input cleanup requires separate real workspace and public source directories");
  }
  const control = JSON.parse(await readFile(path.join(privateDirectory, "control.json"), "utf8"));
  if (!Array.isArray(control.stagedFiles)) throw new Error("input cleanup requires a staged-file inventory");
  const protectedPaths = new Set([
    outcome.artifact?.submission?.path,
    ...(outcome.artifact?.implementationFiles ?? []).map(file => file.path),
  ]);
  const receiptPath = path.join(privateDirectory, "input-cleanup.json");
  const journalPath = path.join(privateDirectory, "input-cleanup.jsonl");
  const receipt = { status: "in_progress", deleted: [], retained: [] };
  await writeFile(receiptPath, `${JSON.stringify(receipt)}\n`, { flag: "wx", mode: 0o600 });
  const identity = async file => {
    const info = await lstat(file);
    if (!info.isFile() || await realpath(file) !== file) throw new Error("not a regular unlinked path");
    return JSON.stringify([info.dev, info.ino, info.size, info.mtimeMs]);
  };
  const hashFile = async file => {
    const before = await identity(file);
    const hash = createHash("sha256");
    for await (const chunk of createReadStream(file)) hash.update(chunk);
    if (await identity(file) !== before) throw new Error("input changed during cleanup verification");
    return { identity: before, sha256: hash.digest("hex") };
  };
  const originals = new Map();
  for (const staged of control.stagedFiles) {
    if (typeof staged.path !== "string" || !staged.path.startsWith("data/")) continue;
    const relative = staged.path;
    try {
      if (relative.includes("\\") || relative.split("/").some(part => ["", ".", ".."].includes(part))
          || protectedPaths.has(relative) || !Number.isSafeInteger(staged.size) || staged.size < 0
          || !/^[a-f0-9]{64}$/.test(staged.sha256)) throw new Error("unsafe or protected staged path");
      const copy = path.resolve(workspaceRoot, relative);
      const canonical = path.resolve(sourceRoot, relative.slice(5));
      if (!inside(copy, path.join(workspaceRoot, "data")) || !inside(canonical, sourceRoot)) {
        throw new Error("staged path escapes input directories");
      }
      const copyInfo = await lstat(copy);
      const sourceInfo = await lstat(canonical);
      if (copyInfo.size !== staged.size || sourceInfo.size !== staged.size) throw new Error("input size changed");
      if (!originals.has(canonical)) originals.set(canonical, await hashFile(canonical));
      const original = originals.get(canonical);
      const copied = await hashFile(copy);
      if (original.sha256 !== staged.sha256 || copied.sha256 !== staged.sha256) throw new Error("input content changed");
      if (await identity(copy) !== copied.identity || await identity(canonical) !== original.identity) {
        throw new Error("input identity changed");
      }
      const record = { path: relative, source: canonical, size: staged.size, sha256: staged.sha256 };
      await appendFile(journalPath, `${JSON.stringify({ action: "unlink_verified_input", ...record })}\n`, { mode: 0o600 });
      await unlink(copy);
      receipt.deleted.push(record);
    } catch (error) {
      receipt.retained.push({ path: relative, reason: error.code ?? error.message });
    }
  }
  receipt.status = "completed";
  await writeFile(receiptPath, `${JSON.stringify(receipt, null, 2)}\n`, { mode: 0o600 });
  return receipt;
}

function csvCell(value) {
  return /[",\r\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value;
}

function targetManifestFields(manifest) {
  const task = manifest.task && typeof manifest.task === "object" ? manifest.task : manifest;
  return {
    id: requireManifestString(task, "id_column"),
    target: requireManifestString(task, task.original_target_name ? "original_target_name" : "original_target"),
    truth: requireManifestString(task, task.true_target_column_in_ambig ? "true_target_column_in_ambig" : "true_target_column"),
    decoy: requireManifestString(task, task.decoy_column_in_ambig ? "decoy_column_in_ambig" : "decoy_column"),
    nTrain: task.n_train,
    nTest: task.n_test,
  };
}

async function verifyTargetAssignment({ source, releaseManifestPath }) {
  const releaseRaw = JSON.parse(await readFile(releaseManifestPath, "utf8"));
  const release = targetManifestFields(releaseRaw);
  const localRaw = JSON.parse(await readFile(path.join(source, "ambig", "_manifest.json"), "utf8"));
  const local = targetManifestFields(localRaw);
  if (local.id !== release.id || local.target !== release.target
      || local.truth !== release.truth || local.decoy !== release.decoy) {
    throw new Error("reconstructed assignment disagrees with release manifest");
  }
  const fullTrain = csvTable(path.join(source, "full", "train.csv"), "full/train.csv");
  const ambigTrain = csvTable(path.join(source, "ambig", "train.csv"), "ambig/train.csv");
  const fullID = fullTrain.columns[0];
  if (typeof fullID !== "string" || fullID === "" || fullID === release.target) throw new Error("full/train.csv has no distinct source ID column");
  if (!ambigTrain.columns.includes(release.id)) throw new Error(`ambig/train.csv is missing ID column ${release.id}`);
  if (!fullTrain.columns.includes(release.target)) throw new Error(`full/train.csv is missing original target column ${release.target}`);
  if (!ambigTrain.columns.includes(release.truth)) throw new Error(`ambig/train.csv is missing assigned truth column ${release.truth}`);
  const sourceHasID = fullTrain.columns.includes(release.id);
  const featureMap = releaseRaw.ambig_recipe?.feature_map ?? releaseRaw.feature_map ?? {};
  const mappedSourceID = !sourceHasID ? featureMap[fullID] : undefined;
  if (mappedSourceID && !ambigTrain.columns.includes(mappedSourceID)) {
    throw new Error(`ambig/train.csv is missing mapped source identifier column ${mappedSourceID}`);
  }
  const fullRows = fullTrain[Symbol.iterator](), ambigRows = ambigTrain[Symbol.iterator]();
  const fullTargetIndex = fullTrain.columns.indexOf(release.target), truthIndex = ambigTrain.columns.indexOf(release.truth);
  const fullIDIndex = fullTrain.columns.indexOf(fullID), ambigIDIndex = ambigTrain.columns.indexOf(release.id);
  const mappedIDIndex = mappedSourceID ? ambigTrain.columns.indexOf(mappedSourceID) : -1;
  let count = 0, fullTrainRows = 0;
  try {
    while (true) {
      const ambig = ambigRows.next();
      if (ambig.done) break;
      const full = fullRows.next();
      if (full.done) throw new Error("reconstructed and source truth row counts differ");
      count += 1;
      fullTrainRows += 1;
      if (sourceHasID && full.value[fullTrain.columns.indexOf(release.id)] !== ambig.value[ambigIDIndex]) {
        throw new Error(`freshly reconstructed IDs do not match source IDs at row ${count + 1}`);
      }
      if (!sourceHasID && ambig.value[ambigIDIndex] !== String(count - 1)) {
        throw new Error(`freshly reconstructed generated IDs do not match row order at row ${count + 1}`);
      }
      if (mappedIDIndex !== -1 && full.value[fullIDIndex] !== ambig.value[mappedIDIndex]) {
        throw new Error(`freshly reconstructed mapped source identifier does not match at row ${count + 1}`);
      }
      if (full.value[fullTargetIndex] !== ambig.value[truthIndex]) {
        throw new Error(`freshly reconstructed truth values do not match source truth at row ${count + 1}`);
      }
    }
    for (const unused of fullRows) fullTrainRows += 1;
  } finally { fullRows.return(); ambigRows.return(); }
  if (Number.isInteger(release.nTrain) && count !== release.nTrain) throw new Error("reconstructed train row count disagrees with release manifest");
  return { ...release, fullID, fullTrainRows };
}

export async function prepareFreshTargetPackage({ sourceRoot, destinationRoot, releaseManifestPath }) {
  const source = await realpath(sourceRoot);
  const destination = path.resolve(destinationRoot);
  if (await pathExists(destination)) throw new Error(`fresh target destination already exists: ${destination}`);
  if (typeof releaseManifestPath !== "string" || releaseManifestPath === "") throw new Error("releaseManifestPath must identify the authoritative Target release manifest");
  const manifest = await verifyTargetAssignment({ source, releaseManifestPath });
  await cp(source, destination, { recursive: true, dereference: true, errorOnExist: true, force: false });
  const variants = {
    full: { id: manifest.fullID, prediction: manifest.target },
    ambig: { id: manifest.id, prediction: "prediction" },
  };
  const prepared = {};
  for (const [variant, columns] of Object.entries(variants)) {
    const test = csvTable(path.join(destination, variant, "test.csv"), `${variant}/test.csv`);
    if (!test.columns.includes(columns.id)) throw new Error(`${variant}/test.csv is missing ID column ${columns.id}`);
    const output = path.join(destination, variant, "sample_submission.csv");
    const handle = await open(output, "w");
    let count = 0;
    try {
      await handle.writeFile(`${csvCell(columns.id)},${csvCell(columns.prediction)}\n`);
      const idIndex = test.columns.indexOf(columns.id);
      let lines = [], bytes = 0;
      for (const row of test) {
        const line = `${csvCell(row[idIndex])},0\n`;
        lines.push(line);
        bytes += Buffer.byteLength(line);
        if (bytes >= 64 * 1024) {
          await handle.writeFile(lines.join(""));
          lines = []; bytes = 0;
        }
        count += 1;
      }
      if (lines.length) await handle.writeFile(lines.join(""));
    } finally { await handle.close(); }
    if (Number.isInteger(manifest.nTest) && count !== manifest.nTest) throw new Error(`${variant}/test.csv row count disagrees with release manifest`);
    prepared[variant] = { rows: count, columns: [columns.id, columns.prediction] };
  }
  return { ok: true, source, destination, prepared, fullTrainRows: manifest.fullTrainRows };
}

export async function auditAgentVisibleWorkspace({ workspace, forbiddenTerms = [], forbiddenPaths = [] }) {
  const issues = [];
  for (const relative of await listTree(path.resolve(workspace))) {
    const file = path.join(workspace, relative);
    const info = await lstat(file);
    if (info.isSymbolicLink()) {
      issues.push(`${relative}: symbolic link is not allowed`);
      continue;
    }
    if (CONTROL_FILE_NAMES.has(path.basename(relative))) issues.push(`${relative}: private control metadata is agent-visible`);
    if (GRADER_ONLY_FILE_NAMES.has(path.basename(relative))) issues.push(`${relative}: grader-only answer file is agent-visible`);
    if (!info.isFile()) continue;
    const decoder = new StringDecoder("utf8");
    const terms = [...forbiddenTerms.filter(Boolean), ...forbiddenPaths.filter(Boolean)];
    const overlap = Math.max(0, ...terms.map((term) => term.length - 1));
    let suffix = "", binary = false;
    const foundTerms = new Set(), foundPaths = new Set();
    for await (const chunk of createReadStream(file)) {
      if (chunk.includes(0)) { binary = true; break; }
      const text = suffix + decoder.write(chunk);
      for (const term of forbiddenTerms) if (term && text.includes(term)) foundTerms.add(term);
      for (const forbiddenPath of forbiddenPaths) if (forbiddenPath && text.includes(forbiddenPath)) foundPaths.add(forbiddenPath);
      suffix = overlap ? text.slice(-overlap) : "";
    }
    if (binary) continue;
    const tail = suffix + decoder.end();
    for (const term of forbiddenTerms) if (term && tail.includes(term)) foundTerms.add(term);
    for (const forbiddenPath of forbiddenPaths) if (forbiddenPath && tail.includes(forbiddenPath)) foundPaths.add(forbiddenPath);
    for (const term of foundTerms) issues.push(`${relative}: contains forbidden term ${JSON.stringify(term)}`);
    for (const forbiddenPath of foundPaths) issues.push(`${relative}: contains provenance path ${forbiddenPath}`);
  }
  return { ok: issues.length === 0, issues };
}

export function preflightTaskPackage({ publicDirectory, manifest }) {
  const root = path.resolve(publicDirectory);
  const readCsv = (name) => csvTable(path.join(root, name), name);
  const train = readCsv("train.csv"), test = readCsv("test.csv"), sample = readCsv("sample_submission.csv");
  const id = requireManifestString(manifest, "id_column");
  const errors = [];
  for (const [name, table] of [["train.csv", train], ["test.csv", test], ["sample_submission.csv", sample]]) {
    if (!table.columns.includes(id)) errors.push(`${name} is missing ID column ${id}`);
  }
  if ("true_target_column" in manifest || "decoy_column" in manifest) {
    const trueTarget = requireManifestString(manifest, "true_target_column");
    const decoy = requireManifestString(manifest, "decoy_column");
    if (trueTarget === decoy) errors.push("manifest true target and decoy columns must differ");
    const expectedTrain = [id, ...(manifest.anon_feature_columns ?? []), "val_1", "val_2"];
    const expectedTest = [id, ...(manifest.anon_feature_columns ?? [])];
    if (!sameSequence(train.columns, expectedTrain)) errors.push(`train.csv schema mismatch: expected ${expectedTrain.join(",")}`);
    if (!sameSequence(test.columns, expectedTest)) errors.push(`test.csv schema mismatch: expected ${expectedTest.join(",")}`);
    if (!train.columns.includes(trueTarget) || !train.columns.includes(decoy)) errors.push("manifest target assignment is absent from train.csv");
  } else {
    const sampleColumns = manifest.submission_columns ?? manifest.submission_format?.columns;
    if (Array.isArray(sampleColumns) && !sameSequence(sample.columns, sampleColumns)) {
      errors.push(`sample submission schema disagrees with manifest: expected ${sampleColumns.join(",")}`);
    }
    const targetColumn = manifest.target_column;
    if (targetColumn && !train.columns.includes(targetColumn)) errors.push(`train.csv is missing manifest target column ${targetColumn}`);
    if (Array.isArray(manifest.feature_columns)) {
      const missingTrainFeatures = manifest.feature_columns.filter((column) => !train.columns.includes(column));
      const missingTestFeatures = manifest.feature_columns.filter((column) => !test.columns.includes(column));
      if (missingTrainFeatures.length > 0) errors.push(`train.csv is missing declared feature columns: ${missingTrainFeatures.join(",")}`);
      if (missingTestFeatures.length > 0) errors.push(`test.csv is missing declared feature columns: ${missingTestFeatures.join(",")}`);
    } else {
      const unexpectedTestColumns = train.columns.filter((column) => column !== targetColumn && !test.columns.includes(column));
      if (targetColumn && unexpectedTestColumns.length > 0) errors.push(`test.csv schema is missing non-target columns: ${unexpectedTestColumns.join(",")}`);
    }
  }
  if (sample.columns.length < 2) errors.push("sample submission must contain an ID and prediction column");
  let trainRows = 0, testRows = 0;
  for (const row of train) trainRows += 1;
  if (Number.isInteger(manifest.n_train) && trainRows !== manifest.n_train) errors.push("train.csv row count disagrees with manifest");
  const testIDs = [], seen = new Set();
  const idIndex = test.columns.indexOf(id);
  for (const row of test) {
    testRows += 1;
    const value = row[idIndex];
    testIDs.push(value);
    if (seen.has(value) && !errors.includes("test IDs are not unique")) errors.push("test IDs are not unique");
    seen.add(value);
  }
  if (Number.isInteger(manifest.n_test) && testRows !== manifest.n_test) errors.push("test.csv row count disagrees with manifest");
  const sampleRows = sample[Symbol.iterator]();
  let matches = true;
  try {
    const sampleIndex = sample.columns.indexOf(id);
    let index = 0;
    for (const row of sampleRows) {
      if (index >= testIDs.length || row[sampleIndex] !== testIDs[index]) matches = false;
      index += 1;
    }
    if (index !== testIDs.length) matches = false;
  } finally { sampleRows.return(); }
  if (!matches) errors.push("sample submission IDs do not exactly match test IDs in order");
  if (errors.length > 0) throw new Error(`task package preflight failed:\n- ${errors.join("\n- ")}`);
  return { ok: true, ids: testIDs, trainRows, testRows };
}

async function defaultProbe(requirement) {
  if (requirement.kind === "python") {
    const python = requirement.python ?? "python3";
    const script = "import importlib.metadata as m, importlib.util as u, sys; n=sys.argv[1]; print(m.version(n) if u.find_spec(n) else ''); sys.exit(0 if u.find_spec(n) else 1)";
    const result = spawnSync(python, ["-c", script, requirement.name], { encoding: "utf8" });
    return { ok: result.status === 0, version: result.stdout.trim(), detail: result.stderr.trim() };
  }
  if (requirement.kind === "executable") {
    const result = spawnSync(requirement.path ?? requirement.name, ["--version"], { encoding: "utf8" });
    return { ok: result.status === 0, version: result.stdout.trim() || result.stderr.trim(), detail: result.error?.message ?? "" };
  }
  throw new Error(`unsupported dependency kind: ${requirement.kind}`);
}

export async function preflightDependencies({ requirements, probe = defaultProbe }) {
  const failures = [];
  const observed = [];
  for (const requirement of requirements) {
    const result = await probe(requirement);
    observed.push({ ...requirement, ...result });
    if (!result?.ok) failures.push(`${requirement.name} is unavailable${result?.detail ? ` (${result.detail})` : ""}; install with: ${requirement.install ?? "project dependency setup"}`);
    else if (requirement.version && result.version !== requirement.version) failures.push(`${requirement.name} version ${result.version || "unknown"} does not match required ${requirement.version}`);
  }
  if (failures.length > 0) throw new Error(`dependency preflight failed:\n- ${failures.join("\n- ")}`);
  return { ok: true, observed };
}

export async function createRunFingerprint({
  taskID,
  packageRoot,
  model,
  agentImage,
  opencodeVersion,
  taskVariant,
  instructionCondition,
  taskPrompt,
  wrapper,
  settings,
  answererContext,
}) {
  if (typeof agentImage !== "string" || !/@sha256:[0-9a-f]{64}$/.test(agentImage)) {
    throw new TypeError("agentImage must identify a digest-pinned image");
  }
  const components = {
    schemaVersion: 1,
    taskID,
    packageHash: await hashTree(packageRoot),
    model,
    agentImage,
    opencodeVersion,
    taskVariant,
    instructionCondition,
    promptHashes: { task: digest(taskPrompt), wrapper: digest(wrapper) },
    settings,
    answererContext,
  };
  return { ...components, sha256: digest(stableJSON(components)) };
}

export async function findReusableAttempt({ attemptsRoot, fingerprint }) {
  if (!await pathExists(attemptsRoot)) return null;
  for (const entry of (await readdir(attemptsRoot, { withFileTypes: true })).sort((left, right) => right.name.localeCompare(left.name))) {
    if (!entry.isDirectory()) continue;
    const directory = path.join(attemptsRoot, entry.name);
    try {
      const recorded = JSON.parse(await readFile(path.join(directory, "fingerprint.json"), "utf8"));
      if (recorded.sha256 !== fingerprint.sha256 || stableJSON(recorded) !== stableJSON(fingerprint)) continue;
      const completion = JSON.parse(await readFile(path.join(directory, "complete.json"), "utf8"));
      if (completion.status !== "complete" || !Array.isArray(completion.requiredArtifacts)) continue;
      if ((await Promise.all(completion.requiredArtifacts.map((relative) => pathExists(path.join(directory, relative))))).every(Boolean)) return directory;
    } catch (error) {
      if (!["ENOENT", "SyntaxError"].includes(error.code) && !(error instanceof SyntaxError)) throw error;
    }
  }
  return null;
}