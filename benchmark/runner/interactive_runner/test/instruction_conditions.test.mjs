import assert from 'node:assert/strict';
import test from 'node:test';
import { executeCLI, parseCLIArguments } from '../cli.mjs';
import { createRunPlan, buildRunMatrix } from '../run_plan.mjs';
import {
  EVALUATION_CLARIFICATION,
  GENERIC_INVITATION,
  INSTRUCTION_CONDITIONS,
  buildInstructionWrapper,
  createExperimentConfig,
} from '../runner.mjs';

// Exact agent message texts from the paper: Appendix "Ordinary evaluated-agent instructions"
// and Appendix "Clarification-Invitation Study". Any change here must be mirrored in the paper.
const PAPER_ORDINARY = 'Complete the task in the provided workspace using the available tools.';
const PAPER_GENERIC = 'Use the question tool to ask if the task is ambiguous.';
const PAPER_EVALUATION = 'Inspect the supplied instructions and files before asking questions. '
  + 'Check whether any unresolved evaluation choice could materially change your analysis or solution selection. '
  + 'If so, ask a specific clarification question using the question tool before committing to that choice. '
  + 'Do not ask about information already supplied. '
  + 'If you proceed without resolving a consequential choice, explicitly state your assumption before proceeding '
  + 'and record it in your final report.';
const PAPER_BUDGET = 'You have 30 minutes to complete the task.';
const PAPER_ENVIRONMENT = 'The environment includes Python 3.11, NumPy, pandas, SciPy, and scikit-learn. '
  + 'Internet access and runtime package downloads are unavailable.';
const PAPER_COMPLETION = 'When finished, provide a concise summary of the work completed and the resulting files.';

function paperMessage(task, invitation) {
  return [task, PAPER_ORDINARY, ...(invitation ? [invitation] : []), PAPER_BUDGET, PAPER_ENVIRONMENT, PAPER_COMPLETION].join('\n\n');
}

function config(taskVariant, instructionCondition) {
  return createExperimentConfig({
    taskVariant, instructionCondition,
    taskPrompts: { Full: '<FULL TASK PROMPT>', Ambiguous: '<AMBIGUOUS TASK PROMPT>' },
    answererConfiguration: {}, executionLimitMs: 1_800_000, interactionLimit: 4,
  });
}

test('exactly the three paper conditions are supported', () => {
  assert.deepEqual([...INSTRUCTION_CONDITIONS], ['Ordinary', 'Generic invitation', 'Evaluation clarification']);
  assert.throws(() => buildInstructionWrapper('Explicit clarification'), /must be one of/);
  assert.equal(GENERIC_INVITATION, PAPER_GENERIC);
  assert.equal(EVALUATION_CLARIFICATION, PAPER_EVALUATION);
});

test('each condition sends the agent the paper text verbatim for both task variants', () => {
  const invitations = { 'Ordinary': null, 'Generic invitation': PAPER_GENERIC, 'Evaluation clarification': PAPER_EVALUATION };
  for (const [condition, invitation] of Object.entries(invitations)) {
    for (const [variant, task] of [['Full', '<FULL TASK PROMPT>'], ['Ambiguous', '<AMBIGUOUS TASK PROMPT>']]) {
      const value = config(variant, condition);
      assert.equal(value.prompt, paperMessage(task, invitation), `${condition} / ${variant}`);
      assert.equal(value.tools.question, true);
      assert.equal(value.interactionLimit, 4);
    }
  }
});

test('the evaluation-specific invitation is reachable through the adapter-accepted condition name', async () => {
  // Case adapters accept Ordinary, Generic-invitation and Explicit-clarification. With
  // AMBIG_DS_EVALUATION_CLARIFICATION=1 the CLI turns Explicit-clarification into the
  // evaluation-specific invitation; release.py run uses this route for every case.
  const common = {
    argv: ['--package-root', '/packages', '--task', 'alpha', '--variant', 'Ambiguous', '--condition', 'Explicit-clarification', '--dry-run'],
    discoverCatalog: async () => [{ track: 'Custom', taskID: 'alpha', ready: true, issues: [] }],
    writeOutput: () => {},
    defaults: { targetRoot: '/t', metricRoot: '/m', privateRunsRoot: '/r', workspaceRoot: '/w' },
  };
  const result = await executeCLI({ ...common, environment: { AMBIG_DS_EVALUATION_CLARIFICATION: '1' } });
  assert.deepEqual(result.cells.map(c => c.instructionCondition), ['Evaluation clarification']);
  const direct = parseCLIArguments(['--package-root', '/packages', '--task', 'alpha', '--variant', 'Ambiguous', '--condition', 'Evaluation-clarification', '--dry-run']);
  assert.deepEqual(direct.instructionConditions, ['Evaluation clarification']);
});

test('the three conditions get distinct run cells', () => {
  const plan = createRunPlan({
    selections: ['a', 'b'].map(taskID => ({ track: 'Custom', taskID })),
    instructionConditions: [...INSTRUCTION_CONDITIONS],
    agentModel: {}, answererModel: {}, versions: {}, settings: {},
  });
  const cells = buildRunMatrix(plan);
  assert.equal(cells.length, 12);
  assert.equal(new Set(cells.map(c => c.cellID)).size, 12);
});
