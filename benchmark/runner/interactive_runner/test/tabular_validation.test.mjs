import assert from 'node:assert/strict';
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { validateTabularPackage, validateTabularSubmission } from '../tabular_validation.mjs';
import { createTaskOperations, DEFAULT_RUNTIME_CONFIG } from '../execution.mjs';

async function fixture(t) {
  const root = await mkdtemp(path.join(tmpdir(), 'ambig-tabular-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  const publicSource = path.join(root, 'public');
  await mkdir(publicSource);
  await writeFile(path.join(publicSource, 'test.csv'), 'id,text\na,"two\nlines"\nb,plain\n');
  const sample = path.join(publicSource, 'sample_submission.csv');
  await writeFile(sample, 'id,prediction\na,0\nb,0\n');
  return { root, publicSource, sample, manifest: { id_column: 'id', submission_columns: ['id', 'prediction'] } };
}

test('shared CSV checks accept aligned finite predictions and multiline features', async t => {
  const prepared = await fixture(t);
  assert.deepEqual(await validateTabularPackage(prepared), { ok: true, testRows: 2 });
  assert.deepEqual(await validateTabularSubmission({ prepared, submission: prepared.sample }), { valid: true, error: null });
});

test('shared submission checks reject wrong IDs, schema, nonfinite values and extra rows', async t => {
  const prepared = await fixture(t);
  const submission = path.join(prepared.root, 'submission.csv');
  for (const [csv, error] of [
    ['id,prediction\nb,1\na,2\n', /IDs disagree/],
    ['id,other\na,1\nb,2\n', /header disagrees/],
    ['id,prediction\na,NaN\nb,2\n', /finite numbers/],
    ['id,prediction\na,1\nb,2\nc,3\n', /extra IDs/],
  ]) {
    await writeFile(submission, csv);
    await assert.rejects(validateTabularSubmission({ prepared, submission }), error);
  }
});

test('custom tasks fail closed when preparation, evaluator or grading hooks are absent', async t => {
  const prepared = await fixture(t);
  const operations = createTaskOperations({ repositoryRoot: prepared.root,
    privateRunsRoot: path.join(prepared.root, 'runs'), workspaceRoot: path.join(prepared.root, 'workspaces'),
    evaluatorPython: 'python3', modelConfiguration: { baseURL: 'https://gateway.example.test/v1', model: DEFAULT_RUNTIME_CONFIG.agentModel.modelID } });
  const cell = { track: 'Custom', taskID: 'new-task' };
  await assert.rejects(operations.preparePackage({ cell }), /must provide preparePackage/);
  assert.throws(() => operations.preflightEvaluator({ cells: [cell] }), /must provide preflightEvaluator/);
  await assert.rejects(operations.gradeArtifact({ cell, attempt: { workspace: prepared.root }, prepared,
    artifact: { validation: { valid: true }, submissionPath: 'submission.csv' } }), /must provide gradeArtifact/);
});
