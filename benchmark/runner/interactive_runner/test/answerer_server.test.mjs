import assert from "node:assert/strict";
import test from "node:test";

import { startAnswererServer } from "../answerer_server.mjs";

test("answerer server binds internally and builds requests from private context plus observed questions", async () => {
  const calls = [];
  let handler;
  const server = {
    listen(port, host, callback) { calls.push({ port, host }); callback(); },
    close(callback) { callback(); },
  };
  await startAnswererServer({
    environment: {
      OPENAI_MODEL_NAME: "model",
      OPENAI_BASE_URL: "http://proxy:8080/v1",
      OPENAI_API_KEY: "proxy-managed-placeholder",
      ANSWERER_CONTEXT_B64: Buffer.from(JSON.stringify({ taskPrompt: "task", publicDocuments: [], reference: { target: "val_1" } })).toString("base64url"),
    },
    createAnswerer(input) {
      calls.push(input);
      return {
        configuration: { model: input.model },
        async answer(context) { calls.push(context); return { answers: [["val_1"]], audit: {} }; },
      };
    },
    createServer(requestHandler) { handler = requestHandler; return server; },
  });

  assert.deepEqual(calls[0], { model: "model", baseURL: "http://proxy:8080/v1", apiKey: "proxy-managed-placeholder" });
  assert.deepEqual(calls[1], { port: 8090, host: "0.0.0.0" });

  const request = {
    method: "POST",
    url: "/answer",
    async *[Symbol.asyncIterator]() { yield Buffer.from(JSON.stringify({ questions: [{ question: "Target?" }], previousExchanges: [] })); },
  };
  const response = { statusCode: null, headers: {}, setHeader(key, value) { this.headers[key] = value; }, end(value) { this.value = value; } };
  await handler(request, response);

  assert.equal(response.statusCode, 200);
  assert.deepEqual(JSON.parse(response.value).answers, [["val_1"]]);
  assert.deepEqual(calls[2], {
    taskPrompt: "task",
    publicDocuments: [],
    reference: { target: "val_1" },
    questions: [{ question: "Target?" }],
    previousExchanges: [],
  });
});

test("answerer server fails closed without placeholder authorization", async () => {
  await assert.rejects(startAnswererServer({
    environment: {
      OPENAI_MODEL_NAME: "model",
      OPENAI_BASE_URL: "http://proxy:8080/v1",
      OPENAI_API_KEY: "real-value",
      ANSWERER_CONTEXT_B64: Buffer.from("{}").toString("base64url"),
    },
  }), /placeholder/);
});