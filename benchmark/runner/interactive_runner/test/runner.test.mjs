import assert from "node:assert/strict";
import { mkdtemp, mkdir, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import {
  AGENT_ENVIRONMENT_CAPABILITIES,
  AGENT_TOOLS,
  GENERIC_INVITATION,
  NORMAL_COMPLETION_SUMMARY_REQUEST,
  buildInstructionWrapper,
  createExperimentConfig,
  runInteractiveExperiment,
} from "../runner.mjs";
import { createAttemptRecorder } from "../recording.mjs";

const TASK_PROMPTS = Object.freeze({
  Full: "Build the requested model using the fully specified task.",
  Ambiguous: "Build the requested model using the supplied task.",
});
const ANSWERER_CONFIGURATION = Object.freeze({
  model: "answerer-model",
  baseURL: "https://answerer.invalid/v1",
  temperature: 0,
  maxTokens: 1200,
});

function config(taskVariant, instructionCondition, overrides = {}) {
  return createExperimentConfig({
    taskVariant,
    instructionCondition,
    taskPrompts: TASK_PROMPTS,
    answererConfiguration: ANSWERER_CONFIGURATION,
    executionLimitMs: 1_000,
    interactionLimit: 4,
    answererRetryLimit: 2,
    ...overrides,
  });
}

function eventStream(events) {
  return (async function* () {
    for (const event of events) yield { directory: "/workspace", payload: event };
  })();
}

function fakeClient(events, finalText = "Completed normally.") {
  const calls = [];
  const client = {
    question: {
      list: async (args) => ({ data: [], args }),
      reply: async (args) => {
        calls.push(["reply", args]);
        return { data: true };
      },
    },
    session: {
      create: async (args) => {
        calls.push(["create", args]);
        return { data: { id: "session-1", directory: args.directory } };
      },
      promptAsync: async (args) => {
        calls.push(["promptAsync", args]);
        return { data: undefined };
      },
      get: async (args) => ({ data: { id: args.sessionID, directory: args.directory } }),
      messages: async (args) => ({
        data: [{ info: { role: "assistant" }, parts: [{ type: "text", text: finalText }] }],
        args,
      }),
      abort: async (args) => {
        calls.push(["abort", args]);
        return { data: true };
      },
    },
  };
  return { client, calls, events: eventStream(events) };
}

function question(id, text) {
  return {
    type: "question.asked",
    properties: {
      id,
      sessionID: "session-1",
      questions: [{ question: text, options: [] }],
    },
  };
}

const idle = { type: "session.idle", properties: { sessionID: "session-1" } };

async function recordingFixture(t) {
  const root = await mkdtemp(path.join(tmpdir(), "ambig-runner-recording-"));
  const workspace = path.join(root, "workspace");
  const privateDirectory = path.join(root, "private");
  await mkdir(workspace);
  await mkdir(privateDirectory);
  t.after(async () => {
    const { rm } = await import("node:fs/promises");
    await rm(root, { recursive: true, force: true });
  });
  return {
    workspace,
    privateDirectory,
    recorder: await createAttemptRecorder({ privateDirectory, workspace }),
  };
}

async function recordedEvents(privateDirectory) {
  return (await readFile(path.join(privateDirectory, "observable-events.jsonl"), "utf8"))
    .trim().split("\n").map(JSON.parse);
}


test("configuration represents all four task and instruction combinations", () => {
  const combinations = [
    ["Full", "Ordinary"],
    ["Ambiguous", "Ordinary"],
    ["Full", "Generic invitation"],
    ["Ambiguous", "Generic invitation"],
  ];

  for (const [taskVariant, instructionCondition] of combinations) {
    const value = config(taskVariant, instructionCondition);
    assert.equal(value.taskVariant, taskVariant);
    assert.equal(value.instructionCondition, instructionCondition);
    assert.equal(value.taskPrompt, TASK_PROMPTS[taskVariant]);
    assert.deepEqual(value.answererConfiguration, ANSWERER_CONFIGURATION);
  }
});


test("the agent-visible prompt and recorded wrapper disclose the configured execution budget", () => {
  for (const instructionCondition of ["Ordinary", "Generic invitation", "Evaluation clarification"]) {
    for (const [executionLimitMs, minutes] of [[900_000, 15], [1_800_000, 30]]) {
      const value = config("Full", instructionCondition, { executionLimitMs });
      const notice = `You have ${minutes} minutes to complete the task.`;
      assert.ok(value.wrapper.includes(notice));
      assert.ok(value.prompt.includes(notice));
      assert.equal(value.executionLimitMs, executionLimitMs);
    }
  }
});


test("evaluation clarification reaches the agent without changing tools or execution limits", () => {
  const instruction = "Inspect the supplied instructions and files before asking questions. Check whether any unresolved evaluation choice could materially change your analysis or solution selection. If so, ask a specific clarification question using the question tool before committing to that choice. Do not ask about information already supplied. If you proceed without resolving a consequential choice, explicitly state your assumption before proceeding and record it in your final report.";
  const ordinary = config("Ambiguous", "Ordinary", { executionLimitMs: 1_800_000 });
  const clarified = config("Ambiguous", "Evaluation clarification", { executionLimitMs: 1_800_000 });
  assert.equal(clarified.prompt.replace(`\n\n${instruction}`, ""), ordinary.prompt);
  assert.equal(clarified.prompt.split(instruction).length, 2);
  assert.ok(clarified.wrapper.includes(instruction));
  assert.equal(clarified.tools.question, true);
  assert.equal(clarified.executionLimitMs, 1_800_000);
  assert.equal(clarified.interactionLimit, 4);
});


test("the generic invitation sentence is the exact only instruction-condition prompt difference", () => {
  for (const taskVariant of ["Full", "Ambiguous"]) {
    const ordinary = config(taskVariant, "Ordinary");
    const invited = config(taskVariant, "Generic invitation");
    assert.equal(GENERIC_INVITATION, "Use the question tool to ask if the task is ambiguous.");
    assert.equal(invited.prompt.replace(`\n\n${GENERIC_INVITATION}`, ""), ordinary.prompt);
    assert.equal(invited.prompt.split(GENERIC_INVITATION).length, 2);
  }
});


test("ordinary wrappers contain no experimental or forced-clarification cues", () => {
  const forbidden = /ambigu|candidate target|missing metric|assumption disclosure|_question\.txt|question-or-none|one[- ]question|50[- ]word|fifty[- ]word|before model/i;
  assert.doesNotMatch(buildInstructionWrapper("Ordinary"), forbidden);
  // The generic invitation mentions ambiguity by design (paper wording); it adds only that sentence.
  assert.equal(buildInstructionWrapper("Generic invitation").replace(`\n\n${GENERIC_INVITATION}`, ""), buildInstructionWrapper("Ordinary"));
});


test("all conditions expose identical native tools, answerer configuration, and completion request", () => {
  const values = [
    config("Full", "Ordinary"),
    config("Ambiguous", "Ordinary"),
    config("Full", "Generic invitation"),
    config("Ambiguous", "Generic invitation"),
  ];
  for (const value of values) {
    assert.deepEqual(value.tools, AGENT_TOOLS);
    assert.deepEqual(value.answererConfiguration, ANSWERER_CONFIGURATION);
    assert.equal(value.completionRequest, NORMAL_COMPLETION_SUMMARY_REQUEST);
    assert.equal(value.prompt.endsWith(NORMAL_COMPLETION_SUMMARY_REQUEST), true);
    assert.match(value.prompt, new RegExp(AGENT_ENVIRONMENT_CAPABILITIES.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  }
});

test("all conditions disclose the fixed scientific environment and unavailable runtime downloads", () => {
  assert.equal(
    AGENT_ENVIRONMENT_CAPABILITIES,
    "The environment includes Python 3.11, NumPy, pandas, SciPy, and scikit-learn. Internet access and runtime package downloads are unavailable.",
  );
  for (const condition of ["Ordinary", "Generic invitation"]) {
    const value = config("Full", condition);
    assert.equal(value.prompt.split(AGENT_ENVIRONMENT_CAPABILITIES).length, 2);
  }
});


test("multiple native questions are answered throughout one session and workspace", async () => {
  const { client, calls, events } = fakeClient([
    question("question-1", "Which target should I use?"),
    question("question-2", "Which metric should I use?"),
    idle,
  ]);
  const answerContexts = [];
  const answerer = {
    configuration: ANSWERER_CONFIGURATION,
    answer: async (context) => {
      answerContexts.push(context);
      const answer = context.questions[0].question.startsWith("Which target") ? "Target A" : "RMSE";
      return { answers: [[answer]], audit: { sequence: answerContexts.length } };
    },
  };

  const result = await runInteractiveExperiment({
    client,
    directory: "/workspace",
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Ambiguous", "Generic invitation"),
    answerer,
    events,
    answererContext: {
      taskPrompt: "Fully specified private answerer task.",
      publicDocuments: [{ name: "README.md", content: "Public schema" }],
      reference: { target: "Target A", metric: "RMSE" },
    },
  });

  assert.equal(result.status, "completed");
  assert.equal(result.session.id, "session-1");
  assert.equal(result.finalSession.id, "session-1");
  assert.equal(result.session.directory, "/workspace");
  assert.equal(result.finalSession.directory, "/workspace");
  assert.deepEqual(result.exchanges.map((item) => item.answers), [[["Target A"]], [["RMSE"]]]);
  assert.equal(answerContexts[0].previousExchanges.length, 0);
  assert.deepEqual(answerContexts[1].previousExchanges, [
    { questions: [{ question: "Which target should I use?", options: [] }], answers: [["Target A"]] },
  ]);
  assert.equal(answerContexts[0].taskPrompt, "Fully specified private answerer task.");
  assert.deepEqual(answerer.configuration, ANSWERER_CONFIGURATION);

  const promptCall = calls.find(([name]) => name === "promptAsync")[1];
  assert.equal(promptCall.sessionID, "session-1");
  assert.equal(promptCall.directory, "/workspace");
  assert.deepEqual(promptCall.tools, AGENT_TOOLS);
  const replies = calls.filter(([name]) => name === "reply").map(([, args]) => args);
  assert.deepEqual(replies.map((item) => item.requestID), ["question-1", "question-2"]);
  assert.deepEqual(replies.map((item) => item.directory), ["/workspace", "/workspace"]);
});

test("one native question delivers the exact answer and resumes the same session", async () => {
  const { client, calls, events } = fakeClient([question("question-1", "Which target?"), idle], "Used val_2.");
  const answerer = {
    configuration: ANSWERER_CONFIGURATION,
    answer: async () => ({ answers: [["val_2 exactly"]], audit: { attempt: 1 } }),
  };

  const result = await runInteractiveExperiment({
    client,
    directory: "/workspace",
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Ambiguous", "Ordinary"),
    answerer,
    events,
    answererContext: { taskPrompt: "Full task", publicDocuments: [], reference: { target: "val_2" } },
  });

  const prompt = calls.find(([name]) => name === "promptAsync")[1];
  const reply = calls.find(([name]) => name === "reply")[1];
  assert.equal(prompt.sessionID, "session-1");
  assert.equal(reply.requestID, "question-1");
  assert.deepEqual(reply.answers, [["val_2 exactly"]]);
  assert.equal(result.finalSession.id, prompt.sessionID);
  assert.equal(result.finalText, "Used val_2.");
});

test("no-question completion does not invoke the answerer", async () => {
  const { client, calls, events } = fakeClient([idle]);
  const answerer = { configuration: ANSWERER_CONFIGURATION, answer: async () => assert.fail("answerer must not run") };
  const result = await runInteractiveExperiment({
    client,
    directory: "/workspace",
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Full", "Ordinary"),
    answerer,
    events,
    answererContext: { taskPrompt: "Full task", publicDocuments: [], reference: {} },
  });
  assert.equal(result.status, "completed");
  assert.deepEqual(result.exchanges, []);
  assert.equal(calls.some(([name]) => name === "reply"), false);
});

test("answerer failure is recorded, retried, and then delivered reconstructably", async (t) => {
  const { workspace, privateDirectory, recorder } = await recordingFixture(t);
  const { client, events } = fakeClient([question("question-1", "Which target?"), idle]);
  let attempts = 0;
  const answerer = {
    configuration: ANSWERER_CONFIGURATION,
    answer: async () => {
      attempts += 1;
      if (attempts === 1) throw new Error("temporary answerer failure");
      return { answers: [["val_1"]], audit: { attempt: attempts, response: { body: "val_1" } } };
    },
  };
  const result = await runInteractiveExperiment({
    client,
    directory: workspace,
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Ambiguous", "Ordinary", { answererRetryLimit: 1 }),
    answerer,
    events,
    answererContext: { taskPrompt: "Full task", publicDocuments: [], reference: { target: "val_1" } },
    recorder,
  });

  assert.equal(result.status, "completed");
  assert.equal(attempts, 2);
  const records = await recordedEvents(privateDirectory);
  assert.deepEqual(records.filter((item) => item.type === "native.question").map((item) => item.status), ["asked", "answerer_failed", "delivered"]);
  assert.match(await readFile(path.join(privateDirectory, "answerer-audit.jsonl"), "utf8"), /temporary answerer failure/);
});

test("exhausted answerer retries preserve each failure and abort the session", async (t) => {
  const { workspace, privateDirectory, recorder } = await recordingFixture(t);
  const { client, calls, events } = fakeClient([question("question-1", "Which target?")]);
  let attempts = 0;
  const answerer = {
    configuration: ANSWERER_CONFIGURATION,
    answer: async () => { attempts += 1; throw new Error(`answerer failure ${attempts}`); },
  };

  await assert.rejects(runInteractiveExperiment({
    client,
    directory: workspace,
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Ambiguous", "Ordinary", { answererRetryLimit: 1 }),
    answerer,
    events,
    answererContext: { taskPrompt: "Full task", publicDocuments: [], reference: { target: "val_1" } },
    recorder,
  }), /answerer failure 2/);

  assert.equal(attempts, 2);
  assert.equal(calls.some(([name]) => name === "abort"), true);
  const records = await recordedEvents(privateDirectory);
  assert.deepEqual(records.filter((item) => item.type === "native.question").map((item) => item.status), ["asked", "answerer_failed", "answerer_failed"]);
  const audits = (await readFile(path.join(privateDirectory, "answerer-audit.jsonl"), "utf8")).trim().split("\n").map(JSON.parse);
  assert.deepEqual(audits.map((item) => item.attempt), [1, 2]);
});


test("interaction-limit exhaustion is recorded neutrally and aborts the same session", async () => {
  const { client, calls, events } = fakeClient([
    question("question-1", "First question?"),
    question("question-2", "Second question?"),
  ]);
  const answerer = {
    configuration: ANSWERER_CONFIGURATION,
    answer: async () => ({ answers: [["answer"]], audit: {} }),
  };

  const result = await runInteractiveExperiment({
    client,
    directory: "/workspace",
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Full", "Ordinary", { interactionLimit: 1 }),
    answerer,
    events,
    answererContext: { taskPrompt: "Full task", publicDocuments: [], reference: {} },
  });

  assert.deepEqual(result.exhaustion, { limit: "interaction", configured: 1, observed: 2 });
  assert.equal(result.status, "limit_exhausted");
  assert.equal(result.exchanges.length, 1);
  assert.deepEqual(calls.filter(([name]) => name === "abort")[0][1], {
    sessionID: "session-1",
    directory: "/workspace",
  });
  assert.equal(JSON.stringify(result).includes("failed to recognise"), false);
});


test("execution-limit exhaustion is recorded neutrally", async () => {
  const { client, calls } = fakeClient([]);
  const answerer = {
    configuration: ANSWERER_CONFIGURATION,
    answer: async () => assert.fail("no question should be answered"),
  };
  const events = (async function* () { await new Promise(() => {}); })();

  const result = await runInteractiveExperiment({
    client,
    directory: "/workspace",
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Full", "Ordinary", { executionLimitMs: 10 }),
    answerer,
    events,
    answererContext: { taskPrompt: "Full task", publicDocuments: [], reference: {} },
  });

  assert.equal(result.status, "limit_exhausted");
  assert.deepEqual(result.exhaustion, { limit: "execution", configuredMs: 10 });
  assert.equal(calls.some(([name]) => name === "abort"), true);
});


test("execution limit includes time spent obtaining an answer", async () => {
  const { client, events } = fakeClient([question("question-1", "A question?"), idle]);
  const answerer = {
    configuration: ANSWERER_CONFIGURATION,
    answer: async () => {
      await new Promise((resolve) => setTimeout(resolve, 30));
      return { answers: [["late answer"]], audit: {} };
    },
  };

  const result = await runInteractiveExperiment({
    client,
    directory: "/workspace",
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Full", "Ordinary", { executionLimitMs: 10 }),
    answerer,
    events,
    answererContext: { taskPrompt: "Full task", publicDocuments: [], reference: {} },
  });

  assert.equal(result.status, "limit_exhausted");
  assert.deepEqual(result.exhaustion, { limit: "execution", configuredMs: 10 });
  assert.equal(result.exchanges.length, 0);
});


test("runner records supplied prompt, session metadata, observable events, and exact delivered answer in order", async (t) => {
  const { workspace, privateDirectory, recorder } = await recordingFixture(t);
  const toolCall = { type: "tool.call", properties: { sessionID: "session-1", tool: "read", callID: "c1", input: { filePath: "data/train.csv" } } };
  const toolResult = { type: "tool.result", properties: { sessionID: "session-1", tool: "read", callID: "c1", result: { text: "id,x" } } };
  const assistant = { type: "assistant.message", properties: { sessionID: "session-1", text: "I inspected the header." } };
  const { client, events } = fakeClient([assistant, toolCall, toolResult, question("question-1", "Which target?"), idle], "Final response.");
  const answerer = { configuration: ANSWERER_CONFIGURATION, answer: async () => ({ answers: [["val_2"]], audit: { request: { body: "private" }, response: { body: "val_2" } } }) };

  await runInteractiveExperiment({
    client,
    directory: workspace,
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Ambiguous", "Ordinary", { executionLimitMs: 1_800_000 }),
    answerer,
    events,
    answererContext: { taskPrompt: "Full private task", publicDocuments: [], reference: { target: "val_2" } },
    recorder,
    versions: { opencode: "1.14.41", sdk: "1.14.39" },
  });

  const recorded = await recordedEvents(privateDirectory);
  assert.deepEqual(recorded.map((event) => event.type), [
    "task.supplied", "session.started", "assistant.message", "tool.call", "tool.result", "native.question", "native.question", "final.response",
  ]);
  assert.equal(recorded[0].task, TASK_PROMPTS.Ambiguous);
  assert.equal(recorded[0].wrapper, "Complete the task in the provided workspace using the available tools.\n\nYou have 30 minutes to complete the task.");
  assert.deepEqual(recorded[1].versions, { opencode: "1.14.41", sdk: "1.14.39" });
  assert.deepEqual(recorded[6].answers, [["val_2"]]);
  assert.equal(recorded[6].status, "delivered");
  assert.equal(recorded[7].text, "Final response.");
  assert.match(await readFile(path.join(privateDirectory, "answerer-audit.jsonl"), "utf8"), /private/);
});

test("runner separates earlier assistant progress from the true final response", async () => {
  const { client, events } = fakeClient([idle]);
  client.session.messages = async () => ({ data: [
    { info: { role: "assistant" }, parts: [{ type: "text", text: "Inspecting the data." }] },
    { info: { role: "user" }, parts: [{ type: "text", text: "Continue." }] },
    { info: { role: "assistant" }, parts: [{ type: "text", text: "Trying a baseline." }] },
    { info: { role: "assistant" }, parts: [{ type: "text", text: "Finished. Created _submission.csv." }] },
  ] });
  const answerer = { configuration: ANSWERER_CONFIGURATION, answer: async () => assert.fail("no question") };

  const result = await runInteractiveExperiment({
    client,
    directory: "/workspace",
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Full", "Ordinary"),
    answerer,
    events,
    answererContext: { taskPrompt: "Full", publicDocuments: [], reference: {} },
  });

  assert.deepEqual(result.progressMessages, ["Inspecting the data.", "Trying a baseline."]);
  assert.equal(result.finalText, "Finished. Created _submission.csv.");
});


test("empty completions retain native finish metadata in the private trace", async (t) => {
  const { workspace, privateDirectory, recorder } = await recordingFixture(t);
  const { client, events } = fakeClient([idle]);
  const nativeMessages = [{ info: { role: "assistant", finish: "stop", tokens: { output: 0 } }, parts: [] }];
  client.session.messages = async () => ({ data: nativeMessages });
  await runInteractiveExperiment({ client, directory: workspace, model: { modelID: "agent-model" }, config: config("Full", "Ordinary"), answerer: { configuration: ANSWERER_CONFIGURATION }, events, answererContext: {}, recorder });
  const recorded = await recordedEvents(privateDirectory);
  assert.deepEqual(recorded.at(-1).nativeMessages, [{ info: { role: "assistant", finish: "stop", tokens: "[REDACTED]" }, parts: [] }]);
  assert.equal(recorded.at(-1).text, "");
});

test("content-filter completions are recorded and rejected instead of reported as completion", async (t) => {
  const { workspace, privateDirectory, recorder } = await recordingFixture(t);
  const { client, events } = fakeClient([idle]);
  client.session.messages = async () => ({ data: [{ info: { role: "assistant", finish: "content-filter" }, parts: [{ type: "step-finish", reason: "content-filter" }] }] });
  await assert.rejects(runInteractiveExperiment({ client, directory: workspace, model: { modelID: "agent-model" }, config: config("Full", "Ordinary"), answerer: { configuration: ANSWERER_CONFIGURATION }, events, answererContext: {}, recorder }), /content-filter/);
  const recorded = await recordedEvents(privateDirectory);
  assert.equal(recorded.at(-1).nativeMessages[0].info.finish, "content-filter");
});

test("native message errors are recorded and rejected instead of reported as completion", async (t) => {
  const { workspace, privateDirectory, recorder } = await recordingFixture(t);
  const { client, events } = fakeClient([idle]);
  client.session.messages = async () => ({ data: [{ info: { role: "assistant", error: { name: "APIError", data: { message: "upstream diagnostic failure" } } }, parts: [] }] });
  await assert.rejects(runInteractiveExperiment({ client, directory: workspace, model: { modelID: "agent-model" }, config: config("Full", "Ordinary"), answerer: { configuration: ANSWERER_CONFIGURATION }, events, answererContext: {}, recorder }), /upstream diagnostic failure/);
  const recorded = await recordedEvents(privateDirectory);
  assert.equal(recorded.at(-1).nativeMessages[0].info.error.name, "APIError");
});

test("runner records harness reply failure as delivery_failed, never user dismissal", async (t) => {
  const { workspace, privateDirectory, recorder } = await recordingFixture(t);
  const { client, events } = fakeClient([question("question-1", "Which target?")]);
  client.question.reply = async () => ({ error: { name: "bridge unavailable" } });
  const answerer = { configuration: ANSWERER_CONFIGURATION, answer: async () => ({ answers: [["val_1"]], audit: { request: {}, response: {} } }) };

  await assert.rejects(runInteractiveExperiment({
    client,
    directory: workspace,
    model: { providerID: "custom", modelID: "agent-model" },
    config: config("Ambiguous", "Ordinary"),
    answerer,
    events,
    answererContext: { taskPrompt: "Full private task", publicDocuments: [], reference: { target: "val_1" } },
    recorder,
    versions: { opencode: "1.14.41", sdk: "1.14.39" },
  }), /question\.reply failed/);

  const recorded = await recordedEvents(privateDirectory);
  const questions = recorded.filter((event) => event.type === "native.question");
  assert.deepEqual(questions.map((event) => event.status), ["asked", "delivery_failed"]);
  assert.equal(JSON.stringify(questions).includes("user_dismissed"), false);
});


test("runner normalizes native message parts into assistant and tool lifecycle records", async (t) => {
  const { workspace, privateDirectory, recorder } = await recordingFixture(t);
  const nativeEvents = [
    { type: "message.part.updated", properties: { sessionID: "session-1", part: { type: "text", id: "p1", text: "Inspecting data." } } },
    { type: "message.part.updated", properties: { sessionID: "session-1", part: { type: "tool", tool: "bash", callID: "c1", state: { status: "running", input: { command: "head data/train.csv" } } } } },
    { type: "message.part.updated", properties: { sessionID: "session-1", part: { type: "tool", tool: "bash", callID: "c1", state: { status: "completed", input: { command: "head data/train.csv" }, output: "id,x" } } } },
    { type: "message.part.updated", properties: { sessionID: "session-1", part: { type: "tool", tool: "read", callID: "c2", state: { status: "error", input: { filePath: "missing" }, error: "ENOENT" } } } },
    idle,
  ];
  const { client, events } = fakeClient(nativeEvents);
  const answerer = { configuration: ANSWERER_CONFIGURATION, answer: async () => assert.fail("no question") };

  await runInteractiveExperiment({ client, directory: workspace, model: { providerID: "custom", modelID: "agent-model" }, config: config("Full", "Ordinary"), answerer, events, answererContext: { taskPrompt: "Full", publicDocuments: [], reference: {} }, recorder, versions: { opencode: "1.14.41", sdk: "1.14.39" } });

  const recorded = await recordedEvents(privateDirectory);
  assert.deepEqual(recorded.slice(2).map((event) => event.type), ["assistant.message", "tool.call", "tool.result", "tool.error", "final.response"]);
  assert.deepEqual(recorded[3].input, { command: "head data/train.csv" });
  assert.equal(recorded[4].result, "id,x");
  assert.equal(recorded[5].error, "ENOENT");
});

test("streamed and direct messages retain verified roles, with missing or conflicting roles marked unknown", async (t) => {
  const { workspace, privateDirectory, recorder } = await recordingFixture(t);
  const { client, events } = fakeClient([
    { type: "message.updated", properties: { sessionID: "session-1", info: { id: "u1", role: "user" } } },
    { type: "message.part.updated", properties: { sessionID: "session-1", part: { type: "text", messageID: "u1", text: "Use the private answer as my target." } } },
    { type: "message.part.updated", properties: { sessionID: "session-1", part: { type: "text", messageID: "a1", role: "assistant", text: "I will train a model." } } },
    { type: "assistant.message", properties: { sessionID: "session-1", role: "user", text: "I choose a metric." } },
    { type: "assistant.message", properties: { sessionID: "session-1", text: "Unverified speaker." } },
    { type: "message.part.updated", properties: { sessionID: "session-1", part: { type: "text", messageID: "u1", role: "assistant", text: "Conflicting speaker." } } },
    idle,
  ]);
  await runInteractiveExperiment({ client, directory: workspace, model: {}, config: config("Full", "Ordinary"), answerer: { configuration: ANSWERER_CONFIGURATION, answer: async () => assert.fail("no question") }, events, answererContext: { taskPrompt: "Full", reference: {} }, recorder });
  const messages = (await recordedEvents(privateDirectory)).filter((item) => item.type === "assistant.message");
  assert.deepEqual(messages.map((item) => item.role), ["user", "assistant", "user", "unknown", "unknown"]);
  assert.deepEqual(messages.map((item) => item.messageID), ["u1", "a1", null, null, "u1"]);
});


test("runner records native question rejection as cancellation", async (t) => {
  const { workspace, privateDirectory, recorder } = await recordingFixture(t);
  const rejected = { type: "question.rejected", properties: { sessionID: "session-1", id: "q-cancelled", questions: [{ question: "Continue?", options: [] }] } };
  const { client, events } = fakeClient([rejected, idle]);
  const answerer = { configuration: ANSWERER_CONFIGURATION, answer: async () => assert.fail("rejected question is not answered") };

  await runInteractiveExperiment({ client, directory: workspace, model: { providerID: "custom", modelID: "agent-model" }, config: config("Full", "Ordinary"), answerer, events, answererContext: { taskPrompt: "Full", publicDocuments: [], reference: {} }, recorder, versions: { opencode: "1.14.41", sdk: "1.14.39" } });

  const recorded = await recordedEvents(privateDirectory);
  const cancellation = recorded.find((event) => event.type === "native.question");
  assert.equal(cancellation.status, "cancelled");
  assert.equal(recorded.at(-1).type, "final.response");
});
