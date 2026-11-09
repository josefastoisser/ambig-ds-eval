#!/usr/bin/env node
// Fixed exploratory twelve-job batch; frozen scientific packages stay unchanged.
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const caseRoot = path.dirname(fileURLToPath(import.meta.url));
const v3 = path.resolve(caseRoot, '../../../..');
const repository = path.dirname(v3);
const root = path.join(caseRoot, 'packages-final');
const python = path.join(repository, '.venv/bin/python');
const group = 'construction-timeline-components-20261022-564104';
const pinnedBuild = 'c50ad8f5e4fb1ec6344ec9204f1ddcdb01002b0b4374da7b9dd3f58529651476';
const pinnedAdapter = '9256cc4352298cf40d4dcdd5c9dab8a72d45da1a481de4934311761b98ed6141';
export const MODELS = Object.freeze(['anthropic_claude_opus_5_5', 'deepseek_v4_flash_azure',
  'openai_gpt6_sol', 'anthropic_claude_haiku_5_5']);
export const CONFIGURATIONS = Object.freeze([{ package: 'A', scenario: 'A' },
  { package: 'B', scenario: 'B' }, { package: 'ambig', scenario: 'A' }].map(Object.freeze));

function hash(file) {
  const h = createHash('sha256'); const buffer = Buffer.allocUnsafe(1024 * 1024);
  const fd = fs.openSync(file, 'r');
  try { let n; while ((n = fs.readSync(fd, buffer, 0, buffer.length, null)) > 0) h.update(buffer.subarray(0, n)); }
  finally { fs.closeSync(fd); }
  return h.digest('hex');
}
function regular(file) {
  const stat = fs.lstatSync(file);
  if (!stat.isFile() || stat.isSymbolicLink()) throw new Error(`Nonregular frozen file: ${file}`);
  return stat;
}
function names(directory, prefix = '') {
  const stat = fs.lstatSync(directory);
  if (!stat.isDirectory() || stat.isSymbolicLink()) throw new Error(`Nonregular frozen directory: ${directory}`);
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    if (entry.isSymbolicLink()) throw new Error('Symlink in frozen inputs');
    const relative = prefix + entry.name;
    if (entry.isDirectory()) return names(path.join(directory, entry.name), relative + '/');
    if (!entry.isFile()) throw new Error('Nonregular frozen input');
    return [relative];
  }).sort();
}
function verifyTree(directory, expected) {
  if (!expected || JSON.stringify(names(directory)) !== JSON.stringify(Object.keys(expected).sort())) throw new Error(`Frozen inventory differs: ${directory}`);
  for (const [name, entry] of Object.entries(expected)) {
    if (path.isAbsolute(name) || name.split('/').some(part => ['..', '.', ''].includes(part))) throw new Error('Unsafe frozen filename');
    const file = path.join(directory, name);
    if (regular(file).size !== entry.bytes || hash(file) !== entry.sha256) throw new Error(`Frozen input changed: ${file}`);
  }
}

export function buildPlan() {
  regular(path.join(root, 'researcher-only/BUILD.json'));
  const buildHash = hash(path.join(root, 'researcher-only/BUILD.json'));
  if (buildHash !== pinnedBuild) throw new Error('Canonical BUILD differs from the reviewed timeline/component build');
  const build = JSON.parse(fs.readFileSync(path.join(root, 'researcher-only/BUILD.json'), 'utf8'));
  if (build.competition_id !== 'icdar-2025-ColiE_Task2' || build.group_id !== group ||
      !build.ready || build.runtime_seconds !== 1800 || build.adapter_sha256 !== pinnedAdapter ||
      hash(path.join(root, 'run.mjs')) !== pinnedAdapter) throw new Error('Wrong scientific identity, adapter or frozen runtime');
  if (hash(path.join(caseRoot, 'construction.lock.json')) !== build.construction_lock_sha256 ||
      hash(path.join(caseRoot, 'case-card.json')) !== build.construction_materials['case-card.json']) throw new Error('Reviewed construction binding changed');
  const card = JSON.parse(fs.readFileSync(path.join(caseRoot, 'case-card.json'), 'utf8'));
  if (card.A.formula !== '-mean(abs((10*C_true+D_true)-(10*C_pred+D_pred)))' ||
      card.B.formula !== '-mean((abs(C_true-C_pred)/4+abs(D_true-D_pred)/9)/2)' ||
      card.runtime_budget_seconds !== 1800) throw new Error('Expected timeline/component rules; refusing the old harmonic case');
  verifyTree(path.join(root, 'public'), build.publicFiles);
  verifyTree(path.join(root, 'private'), build.privateFiles);
  for (const config of ['A', 'B', 'ambig']) verifyTree(path.join(root, config), build.conditionFiles[config]);
  fs.accessSync(python, fs.constants.X_OK);
  const registrationPath = path.join(v3, 'RQ2/reports/four-ready-20261022T114335Z/model-registration.json');
  const registration = JSON.parse(fs.readFileSync(registrationPath, 'utf8'));
  if (!registration.ok || MODELS.some(model => !registration.results.some(row =>
    row.input === model && row.registeredModelID === model && row.aliasConversion === false))) throw new Error('Local model registration receipt mismatch');
  const jobs = MODELS.flatMap(model => CONFIGURATIONS.map(config => ({
    task: 'icdar-timeline-components', taskID: `icdar-2025-ColiE_Task2::${group}`,
    root, runner: path.join(root, 'run.mjs'), model, ...config,
    condition: 'Ordinary', executionLimitMs: 1800000,
  })));
  return { schemaVersion: 1, attempts: 12, repetitionsPerConfiguration: 1, models: MODELS,
    configurations: CONFIGURATIONS, executionOrder: 'model order, then A/A, B/B, ambig/A; sequential',
    scientificIdentity: 'negative decade-bin MAE versus negative arithmetic normalized component MAE',
    scientificStatus: 'Exploratory: existing candidate-bank null and exposed cohort do not establish scientific admission.',
    buildHash, adapterHash: pinnedAdapter, publicFiles: build.publicFiles, privateFiles: build.privateFiles,
    conditionFiles: build.conditionFiles, registrationPath, evaluatorPython: python,
    ambiguousScenario: 'A; every artifact is also privately graded under B by the frozen adapter', jobs };
}

function checkpoint(file, value) {
  const temp = `${file}.checkpoint-${process.pid}`;
  fs.writeFileSync(temp, JSON.stringify(value, null, 2) + '\n', { flag: 'wx', mode: 0o600 });
  fs.renameSync(temp, file);
}

export function main(argv = process.argv.slice(2)) {
  if (argv.length !== 1 || !['--run', '--dry-run'].includes(argv[0])) throw new Error('Usage: node run_four_models.mjs --run|--dry-run');
  const plan = buildPlan();
  // Local frozen-file reads only. No credentials/environment enumeration, output
  // creation, subprocess, Docker or provider preflight occurs on this branch.
  if (argv[0] === '--dry-run') { console.log(JSON.stringify(plan, null, 2)); return plan; }
  const privateRoot = path.join(v3, 'RQ2/.private');
  fs.mkdirSync(privateRoot, { recursive: true, mode: 0o700 });
  const outputRoot = fs.mkdtempSync(path.join(privateRoot, `2024-icdar-four-models-${new Date().toISOString().replace(/[:.]/g, '-')}-${process.pid}-`));
  fs.chmodSync(outputRoot, 0o700);
  const hostTmp = path.join(outputRoot, 'host-tmp');
  fs.mkdirSync(hostTmp, { mode: 0o700 }); fs.chmodSync(hostTmp, 0o700);
  const environment = { ...process.env, AMBIG_DS_EVALUATOR_PYTHON: python, TMPDIR: hostTmp,
    AMBIG_DS_EXECUTION_LIMIT_MS: '1800000', PYTHONDONTWRITEBYTECODE: '1',
    OPENBLAS_NUM_THREADS: '2', OMP_NUM_THREADS: '2' };
  environment.AMBIG_DS_MODEL_ENV_FILE ??= path.join(repository, '.env');
  fs.writeFileSync(path.join(outputRoot, 'batch-plan.json'), JSON.stringify({ ...plan, outputRoot, hostTmp }, null, 2) + '\n', { flag: 'wx', mode: 0o600 });
  const results = []; checkpoint(path.join(outputRoot, 'batch-summary.json'), results);
  console.log(`Results: ${outputRoot}\n12 sequential attempts; 30 minutes per attempt.`);
  try {
    const docker = (...args) => {
      const result = spawnSync('docker', args, { encoding: 'utf8', env: environment });
      if (result.error) throw result.error;
      if (result.status !== 0) throw new Error(result.stderr.trim() || `docker ${args[0]} failed`);
      return result.stdout.trim();
    };
    const server = docker('info', '--format', '{{.ServerVersion}}');
    for (const [variable, tag] of [['AMBIG_DS_AGENT_IMAGE', 'ambig-v3-agent'], ['AMBIG_DS_PROXY_IMAGE', 'ambig-v3-proxy']]) {
      environment[variable] ??= `${tag}@${docker('image', 'inspect', '--format', '{{.Id}}', tag)}`;
      if (!/@sha256:[0-9a-f]{64}$/.test(environment[variable])) throw new Error(`${variable} must be digest-pinned`);
    }
    fs.writeFileSync(path.join(outputRoot, 'preflight.json'), JSON.stringify({ server, agentImage: environment.AMBIG_DS_AGENT_IMAGE, proxyImage: environment.AMBIG_DS_PROXY_IMAGE }, null, 2) + '\n', { flag: 'wx', mode: 0o600 });
    for (const [index, job] of plan.jobs.entries()) {
      const logPath = path.join(outputRoot, `${String(index + 1).padStart(2, '0')}-${job.model}-${job.package}.log`);
      console.log(`${index + 1}/12: ${job.model} ${job.package}/${job.scenario}\nLog: ${logPath}`);
      const log = fs.openSync(logPath, 'wx', 0o600); let result;
      try {
        result = spawnSync(process.execPath, [job.runner, '--root', job.root, '--package', job.package,
          '--scenario', job.scenario, '--condition', job.condition, '--model', job.model,
          '--runs-root', path.join(outputRoot, 'runs'), '--workspace-root', path.join(outputRoot, 'workspaces'), '--run'],
        { cwd: repository, env: environment, stdio: ['ignore', log, log] });
      } finally { fs.closeSync(log); }
      results.push({ ...job, logPath, exitCode: result.status, signal: result.signal,
        error: result.error?.message, finishedAt: new Date().toISOString() });
      checkpoint(path.join(outputRoot, 'batch-summary.json'), results);
      if (result.error) throw result.error;
      if (result.status !== 0) { process.exitCode = result.status ?? 2; console.error(`Stopped on a runner error. See ${logPath}`); return; }
    }
  } catch (error) {
    checkpoint(path.join(outputRoot, 'batch-error.json'), { error: error.message, finishedJobs: results.length });
    throw error;
  }
  console.log(`Finished all 12 attempts. Private dual grades: ${outputRoot}/runs/*/evaluation-rules.json`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { main(); } catch (error) { console.error(error.message); process.exitCode = 2; }
}
