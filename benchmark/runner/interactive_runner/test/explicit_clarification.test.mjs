import assert from 'node:assert/strict';
import test from 'node:test';
import { parseCLIArguments } from '../cli.mjs';
import { createRunPlan, buildRunMatrix } from '../run_plan.mjs';
import { buildInstructionWrapper, createExperimentConfig, EXPLICIT_CLARIFICATION } from '../runner.mjs';

test('explicit clarification reaches both task prompts with native questions enabled', () => {
  const configs = ['Full', 'Ambiguous'].map(taskVariant => createExperimentConfig({
    taskVariant, instructionCondition: 'Explicit clarification',
    taskPrompts: { Full: 'specified task', Ambiguous: 'underspecified task' },
    answererConfiguration: {}, executionLimitMs: 1000, interactionLimit: 4,
  }));
  assert.equal(configs[0].wrapper, configs[1].wrapper);
  for (const config of configs) {
    assert.ok(config.prompt.includes(EXPLICIT_CLARIFICATION));
    assert.equal(config.tools.question, true);
    assert.equal(config.prompt.split(EXPLICIT_CLARIFICATION).length, 2);
  }
  assert.equal(buildInstructionWrapper('Ordinary'), 'Complete the task in the provided workspace using the available tools.');
  assert.ok(!buildInstructionWrapper('Generic invitation').includes(EXPLICIT_CLARIFICATION));
});

test('third condition parses and has distinct run IDs for each task and variant', () => {
  const options = parseCLIArguments(['--package-root', '/packages', '--task', 'sinch',
    '--variant', 'Full', '--condition', 'Explicit-clarification', '--dry-run']);
  assert.deepEqual(options.instructionConditions, ['Explicit clarification']);
  const plan = createRunPlan({
    selections: ['sinch', 'riiid', 'rossmann'].map(taskID => ({ track: 'Custom', taskID })),
    instructionConditions: ['Ordinary', 'Generic invitation', 'Explicit clarification'],
    agentModel: {}, answererModel: {}, versions: {}, settings: {},
  });
  const cells = buildRunMatrix(plan);
  assert.equal(cells.length, 18);
  assert.equal(new Set(cells.map(c => c.cellID)).size, 18);
  assert.equal(cells.filter(c => c.instructionCondition === 'Explicit clarification').length, 6);
});

test('evaluation clarification parses as an opt-in condition without altering default matrices', () => {
  const options = parseCLIArguments(['--package-root', '/packages', '--task', 'sinch',
    '--variant', 'Ambiguous', '--condition', 'Evaluation-clarification', '--dry-run']);
  assert.deepEqual(options.instructionConditions, ['Evaluation clarification']);
  const selections = [{ track: 'Custom', taskID: 'sinch' }];
  const common = { selections, taskVariants: ['Ambiguous'], agentModel: {}, answererModel: {}, versions: {}, settings: {} };
  const cells = buildRunMatrix(createRunPlan({ ...common, instructionConditions: options.instructionConditions }));
  assert.equal(cells.length, 1);
  assert.equal(cells[0].instructionCondition, 'Evaluation clarification');
  const defaults = buildRunMatrix(createRunPlan(common));
  assert.deepEqual(defaults.map(cell => cell.instructionCondition), ['Ordinary', 'Generic invitation']);
  assert.ok(defaults.every(cell => cell.cellID !== cells[0].cellID));
});
