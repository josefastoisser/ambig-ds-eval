import assert from 'node:assert/strict';
import test from 'node:test';
import { mkdtemp, mkdir, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { resolveContainerPermission } from '../permission_policy.mjs';
import { createAttemptRecorder } from '../recording.mjs';
import { createExperimentConfig, runInteractiveExperiment } from '../runner.mjs';

test('permission policy permits bounded library reads and rejects broad/host/private requests', () => {
  for (const pattern of ['/proc/meminfo', '/usr/local/lib/*', '/workspace/data/*', '/tmp/model.py']) assert.equal(resolveContainerPermission({ permission: 'external_directory', patterns: [pattern] }).reply, 'once');
  for (const pattern of ['/*', '/Users/*', '/runtime/*', '/opt/*', '/usr/local/lib/../../runtime/*', '/usr/local/lib/../lib/*', '/proc/*', '/tmp/../runtime/*']) assert.equal(resolveContainerPermission({ permission: 'external_directory', patterns: [pattern] }).reply, 'reject');
  assert.equal(resolveContainerPermission({ permission: 'external_directory', patterns: ['/usr/local/lib/*', '/Users/*'] }).reply, 'reject');
  assert.equal(resolveContainerPermission({ permission: 'bash', patterns: ['*'] }).reply, 'reject');
});

test('native permissions are resolved and recorded without counting as task questions', async t => {
  const root = await mkdtemp(path.join(tmpdir(), 'ambig-permission-'));
  t.after(async () => { const { rm } = await import('node:fs/promises'); await rm(root, { recursive: true, force: true }); });
  await mkdir(path.join(root, 'workspace'));
  const recorder = await createAttemptRecorder({ privateDirectory: path.join(root, 'private'), workspace: path.join(root, 'workspace') });
  const replies = [];
  const client = {
    question: { list: async () => ({ data: [] }) },
    permission: { reply: async p => { replies.push(p); return { data: true }; } },
    session: { create: async () => ({ data: { id: 's' } }), promptAsync: async () => ({}), get: async () => ({ data: {} }), messages: async () => ({ data: [] }), abort: async () => ({}) },
  };
  const events = (async function* () {
    yield { type: 'permission.asked', properties: { id: 'p0', sessionID: 'other', permission: 'external_directory', patterns: ['/proc/meminfo'] } };
    yield { type: 'permission.asked', properties: { id: 'p1', sessionID: 's', permission: 'external_directory', patterns: ['/proc/meminfo'] } };
    yield { type: 'permission.asked', properties: { id: 'p2', sessionID: 's', permission: 'external_directory', patterns: ['/Users/*'] } };
    yield { type: 'session.idle', properties: { sessionID: 's' } };
  })();
  const answerer = { configuration: { model: 'm' }, answer: async () => { throw new Error('must not call task answerer for permissions'); } };
  const config = createExperimentConfig({ taskVariant: 'Full', instructionCondition: 'Ordinary', taskPrompts: { Full: 'Train.' }, answererConfiguration: answerer.configuration, executionLimitMs: 1000, interactionLimit: 4, answererRetryLimit: 1 });
  const result = await runInteractiveExperiment({ client, directory: '/workspace', model: {}, config, answerer, events, answererContext: {}, recorder });
  assert.equal(result.status, 'completed');
  assert.deepEqual(result.exchanges, []);
  assert.deepEqual(replies.map(p => [p.requestID, p.reply]), [['p1', 'once'], ['p2', 'reject']]);
  const records = (await readFile(recorder.paths.eventsPath, 'utf8')).trim().split('\n').map(JSON.parse);
  assert.equal(records.filter(e => e.type === 'native.permission').length, 4);
  assert.equal(records.filter(e => e.type === 'native.question').length, 0);
});
