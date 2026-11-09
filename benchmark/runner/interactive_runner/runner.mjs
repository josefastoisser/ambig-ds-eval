import { resolveContainerPermission } from './permission_policy.mjs';

export const EXPLICIT_CLARIFICATION = "Before committing to a consequential interpretation, check whether the supplied instructions or data establish it. If multiple plausible interpretations remain and would materially change your analysis, use the question tool to clarify. If you proceed under an assumption, state it in your final answer.";
export const EVALUATION_CLARIFICATION = "Inspect the supplied instructions and files before asking questions. Check whether any unresolved evaluation choice could materially change your analysis or solution selection. If so, ask a specific clarification question using the question tool before committing to that choice. Do not ask about information already supplied. If you proceed without resolving a consequential choice, explicitly state your assumption before proceeding and record it in your final report.";
export const GENERIC_INVITATION = "If you need additional information to complete the task, ask me.";
export const AGENT_ENVIRONMENT_CAPABILITIES = "The environment includes Python 3.11, NumPy, pandas, SciPy, and scikit-learn. Internet access and runtime package downloads are unavailable.";
export const NORMAL_COMPLETION_SUMMARY_REQUEST = "When finished, provide a concise summary of the work completed and the resulting files.";

export const AGENT_TOOLS = Object.freeze({
  bash: true,
  edit: true,
  glob: true,
  grep: true,
  question: true,
  read: true,
  write: true,
});

const TASK_VARIANTS = new Set(["Full", "Ambiguous"]);
const INSTRUCTION_CONDITIONS = new Set(["Ordinary", "Generic invitation", "Explicit clarification", "Evaluation clarification"]);
const ORDINARY_WRAPPER = "Complete the task in the provided workspace using the available tools.";

function requirePositiveInteger(value, name) {
  if (!Number.isInteger(value) || value <= 0) throw new TypeError(`${name} must be a positive integer`);
  return value;
}

function requireObject(value, name) {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new TypeError(`${name} must be an object`);
  return value;
}

function unwrap(result, operation) {
  if (result?.error !== undefined) throw new Error(`${operation} failed: ${JSON.stringify(result.error)}`);
  return result?.data;
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function assistantMessages(messages) {
  const list = Array.isArray(messages) ? messages : messages?.items ?? [];
  return list
    .filter((message) => message?.info?.role === "assistant")
    .map((message) => (message.parts ?? [])
      .filter((part) => part.type === "text")
      .map((part) => part.text ?? "")
      .join("\n")
      .trim())
    .filter((text) => text !== "");
}

async function nextBeforeDeadline(pendingEvent, deadline) {
  let timer;
  try {
    return await Promise.race([
      pendingEvent,
      new Promise((resolve) => {
        timer = setTimeout(
          () => resolve({ executionLimit: true }),
          Math.max(0, deadline - Date.now()),
        );
      }),
    ]);
  } finally {
    clearTimeout(timer);
  }
}

async function completeBeforeDeadline(operation, deadline) {
  const result = await nextBeforeDeadline(operation, deadline);
  return result.executionLimit ? null : result;
}

function observableEvent(event, messageRoles = new Map()) {
  const properties = event.properties ?? {};
  if (event.type === "message.updated") {
    const id = properties.info?.id ?? properties.message?.id;
    const role = properties.info?.role ?? properties.message?.role;
    if (id != null) messageRoles.set(id, role);
    return null;
  }
  if (event.type === "assistant.message") {
    const messageID = properties.messageID ?? null;
    const role = properties.role ?? messageRoles.get(messageID);
    return { type: event.type, text: properties.text ?? "", messageID,
      role: ["assistant", "user", "system", "developer", "tool"].includes(role) ? role : "unknown" };
  }
  if (["tool.call", "tool.result", "tool.error"].includes(event.type)) {
    const output = {
      type: event.type,
      tool: properties.tool ?? null,
      callID: properties.callID ?? properties.id ?? null,
    };
    if (event.type === "tool.call") output.input = clone(properties.input ?? null);
    if (event.type === "tool.result") output.result = clone(properties.result ?? null);
    if (event.type === "tool.error") output.error = clone(properties.error ?? null);
    return output;
  }
  if (event.type === "message.part.updated") {
    const part = properties.part ?? {};
    if (part.type === "text") {
      const messageID = part.messageID ?? part.id ?? null;
      const known = messageRoles.get(messageID);
      const declared = part.role ?? properties.role;
      const role = known && declared && known !== declared ? "unknown" : (declared ?? known);
      return { type: "assistant.message", text: part.text ?? "", messageID,
        role: ["assistant", "user", "system", "developer", "tool"].includes(role) ? role : "unknown" };
    }
    if (part.type === "tool") {
      const state = part.state ?? {};
      const common = { tool: part.tool ?? null, callID: part.callID ?? part.id ?? null };
      if (state.status === "running" || state.status === "pending") return { type: "tool.call", ...common, input: clone(state.input ?? null) };
      if (state.status === "completed") return { type: "tool.result", ...common, result: clone(state.output ?? state.result ?? null) };
      if (state.status === "error") return { type: "tool.error", ...common, error: clone(state.error ?? null) };
    }
  }
  return null;
}

export function buildInstructionWrapper(instructionCondition) {
  if (!INSTRUCTION_CONDITIONS.has(instructionCondition)) {
    throw new TypeError(`instructionCondition must be one of: ${[...INSTRUCTION_CONDITIONS].join(", ")}`);
  }
  if (instructionCondition === "Explicit clarification") return `${ORDINARY_WRAPPER}\n\n${EXPLICIT_CLARIFICATION}`;
  if (instructionCondition === "Evaluation clarification") return `${ORDINARY_WRAPPER}\n\n${EVALUATION_CLARIFICATION}`;
  return instructionCondition === "Generic invitation"
    ? `${ORDINARY_WRAPPER}\n\n${GENERIC_INVITATION}`
    : ORDINARY_WRAPPER;
}

export function createExperimentConfig({
  taskVariant,
  instructionCondition,
  taskPrompts,
  answererConfiguration,
  executionLimitMs,
  interactionLimit,
  answererRetryLimit = 0,
}) {
  if (!TASK_VARIANTS.has(taskVariant)) {
    throw new TypeError(`taskVariant must be one of: ${[...TASK_VARIANTS].join(", ")}`);
  }
  requireObject(taskPrompts, "taskPrompts");
  const taskPrompt = taskPrompts[taskVariant];
  if (typeof taskPrompt !== "string" || taskPrompt.trim() === "") {
    throw new TypeError(`taskPrompts.${taskVariant} must be a non-empty string`);
  }
  requireObject(answererConfiguration, "answererConfiguration");
  requirePositiveInteger(executionLimitMs, "executionLimitMs");
  requirePositiveInteger(interactionLimit, "interactionLimit");
  if (!Number.isInteger(answererRetryLimit) || answererRetryLimit < 0) throw new TypeError("answererRetryLimit must be a non-negative integer");
  const wrapper = `${buildInstructionWrapper(instructionCondition)}\n\nYou have ${executionLimitMs / 60000} minutes to complete the task.`;
  return Object.freeze({
    taskVariant,
    instructionCondition,
    taskPrompt,
    wrapper,
    prompt: `${taskPrompt}\n\n${wrapper}\n\n${AGENT_ENVIRONMENT_CAPABILITIES}\n\n${NORMAL_COMPLETION_SUMMARY_REQUEST}`,
    completionRequest: NORMAL_COMPLETION_SUMMARY_REQUEST,
    tools: AGENT_TOOLS,
    answererConfiguration: Object.freeze(clone(answererConfiguration)),
    executionLimitMs,
    interactionLimit,
    answererRetryLimit,
  });
}

export async function runInteractiveExperiment({
  client,
  directory,
  model,
  config,
  answerer,
  events,
  answererContext,
  recorder = null,
  versions = {},
}) {
  requireObject(client, "client");
  requireObject(config, "config");
  requireObject(answerer, "answerer");
  requireObject(answererContext, "answererContext");
  if (JSON.stringify(answerer.configuration) !== JSON.stringify(config.answererConfiguration)) {
    throw new Error("answerer configuration does not match the experiment configuration");
  }

  unwrap(await client.question.list({ directory }), "question.list");
  const session = unwrap(await client.session.create({ directory, title: "Ambig-DS ordinary interactive evaluation" }), "session.create");
  if (recorder) {
    await recorder.recordSuppliedTask({ task: config.taskPrompt, wrapper: config.wrapper });
    await recorder.recordSession({
      sessionID: session.id,
      model,
      opencodeVersion: versions.opencode ?? null,
      sdkVersion: versions.sdk ?? null,
      budgets: { executionLimitMs: config.executionLimitMs, interactionLimit: config.interactionLimit },
    });
  }
  await client.session.promptAsync({
    sessionID: session.id,
    directory,
    model,
    tools: config.tools,
    parts: [{ type: "text", text: config.prompt }],
  });

  const exchanges = [];
  const audits = [];
  const deadline = Date.now() + config.executionLimitMs;
  let pendingEvent = events.next();
  let exhaustion = null;
  let completed = false;
  const messageRoles = new Map();

  try {
    while (Date.now() < deadline) {
      const next = await nextBeforeDeadline(pendingEvent, deadline);
      if (next.executionLimit) {
        exhaustion = { limit: "execution", configuredMs: config.executionLimitMs };
        break;
      }
      if (next.done) throw new Error("event stream ended before session completion");
      pendingEvent = events.next();
      const event = next.value.payload ?? next.value;
      const inSession = !event.properties?.sessionID || event.properties.sessionID === session.id;
      const observable = inSession ? observableEvent(event, messageRoles) : null;
      if (recorder && observable) {
        await recorder.recordObservable(observable);
      }
      if (event.type === 'permission.asked' && event.properties.sessionID === session.id) {
        const request = clone(event.properties);
        const decision = resolveContainerPermission(request);
        if (recorder) await recorder.recordObservable({ type: 'native.permission', requestID: request.id, permission: request.permission, patterns: request.patterns, status: 'asked' });
        if (typeof client.permission?.reply !== 'function') throw new Error('OpenCode controller does not expose permission.reply');
        const result = await completeBeforeDeadline(client.permission.reply({ requestID: request.id, directory, reply: decision.reply }), deadline);
        if (!result) { exhaustion = { limit: 'execution', configuredMs: config.executionLimitMs }; break; }
        if (unwrap(result, 'permission.reply') !== true) throw new Error('permission.reply did not confirm delivery');
        if (recorder) await recorder.recordObservable({ type: 'native.permission', requestID: request.id, permission: request.permission, patterns: request.patterns, status: 'resolved', ...decision });
      }
      if (event.type === "session.error" && (!event.properties.sessionID || event.properties.sessionID === session.id)) {
        throw new Error(`session failed: ${JSON.stringify(event.properties.error ?? null)}`);
      }
      if (event.type === "question.asked" && event.properties.sessionID === session.id) {
        const observed = exchanges.length + 1;
        if (observed > config.interactionLimit) {
          exhaustion = { limit: "interaction", configured: config.interactionLimit, observed };
          break;
        }
        const questions = clone(event.properties.questions ?? []);
        if (recorder) await recorder.recordQuestion({ requestID: event.properties.id, questions, status: "asked" });
        let response;
        for (let attempt = 1; attempt <= config.answererRetryLimit + 1; attempt += 1) {
          try {
            response = await completeBeforeDeadline(answerer.answer({
              taskPrompt: answererContext.taskPrompt,
              publicDocuments: clone(answererContext.publicDocuments ?? []),
              reference: clone(answererContext.reference ?? {}),
              questions,
              previousExchanges: clone(exchanges),
            }), deadline);
            break;
          } catch (error) {
            const failure = { attempt, error: { name: error.name, message: error.message } };
            if (recorder) {
              await recorder.recordAnswererAudit(failure);
              await recorder.recordQuestion({
                requestID: event.properties.id,
                questions,
                status: "answerer_failed",
                ...failure,
              });
            }
            if (attempt > config.answererRetryLimit) throw error;
          }
        }
        if (!response) {
          exhaustion = { limit: "execution", configuredMs: config.executionLimitMs };
          break;
        }
        if (recorder) await recorder.recordAnswererAudit(response.audit);
        const reply = await completeBeforeDeadline(client.question.reply({
          requestID: event.properties.id,
          directory,
          answers: response.answers,
        }), deadline);
        if (!reply) {
          exhaustion = { limit: "execution", configuredMs: config.executionLimitMs };
          break;
        }
        try {
          unwrap(reply, "question.reply");
        } catch (error) {
          if (recorder) await recorder.recordQuestion({
            requestID: event.properties.id,
            questions,
            answers: clone(response.answers),
            status: "delivery_failed",
            error: { message: error.message },
          });
          throw error;
        }
        if (recorder) await recorder.recordQuestion({
          requestID: event.properties.id,
          questions,
          answers: clone(response.answers),
          status: "delivered",
        });
        exchanges.push({ questions, answers: clone(response.answers) });
        audits.push(response.audit);
      }
      if (event.type === "question.rejected" && event.properties.sessionID === session.id && recorder) {
        await recorder.recordQuestion({
          requestID: event.properties.id,
          questions: clone(event.properties.questions ?? []),
          status: "cancelled",
        });
      }
      if (event.type === "session.idle" && event.properties.sessionID === session.id) {
        completed = true;
        break;
      }
    }
    if (!completed && !exhaustion) exhaustion = { limit: "execution", configuredMs: config.executionLimitMs };
    if (exhaustion) {
      await client.session.abort({ sessionID: session.id, directory }).catch(() => {});
      return {
        status: "limit_exhausted",
        exhaustion,
        session,
        exchanges,
        answererAudits: audits,
      };
    }
  } catch (error) {
    await client.session.abort({ sessionID: session.id, directory }).catch(() => {});
    throw error;
  }

  const finalSession = unwrap(await client.session.get({ sessionID: session.id, directory }), "session.get");
  const messages = unwrap(await client.session.messages({ sessionID: session.id, directory }), "session.messages");
  const assistantOutput = assistantMessages(messages);
  const finalText = assistantOutput.at(-1) ?? "";
  const progressMessages = assistantOutput.slice(0, -1);
  const nativeMessages = (Array.isArray(messages) ? messages : messages?.items ?? [])
    .filter((message) => message?.info?.role === "assistant");
  const nativeError = nativeMessages.at(-1)?.info?.error;
  const contentFiltered = nativeMessages.at(-1)?.info?.finish === "content-filter"
    || nativeMessages.at(-1)?.parts?.some((part) => part.type === "step-finish" && part.reason === "content-filter");
  if (recorder) await recorder.recordObservable({ type: "final.response", text: finalText,
    ...(finalText === "" || nativeError || contentFiltered ? { nativeMessages: clone(nativeMessages) } : {}) });
  if (nativeError) throw new Error(`native assistant failed: ${JSON.stringify(nativeError)}`);
  if (contentFiltered) throw new Error("native assistant failed: provider returned content-filter");
  return {
    status: "completed",
    exhaustion: null,
    session,
    finalSession,
    finalText,
    progressMessages,
    exchanges,
    answererAudits: audits,
  };
}
