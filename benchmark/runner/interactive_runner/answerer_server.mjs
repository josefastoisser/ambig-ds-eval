#!/usr/bin/env node
import http from "node:http";
import { pathToFileURL } from "node:url";

import { createNativeQuestionAnswerer } from "../native_question_answerer/answerer.mjs";
import { createAnswererSidecarRequestHandler } from "./answerer_sidecar.mjs";

function parseFixedContext(encoded) {
  if (typeof encoded !== "string" || encoded === "") throw new Error("ANSWERER_CONTEXT_B64 is required");
  try {
    return JSON.parse(Buffer.from(encoded, "base64url").toString("utf8"));
  } catch {
    throw new Error("ANSWERER_CONTEXT_B64 is invalid");
  }
}

async function readJSON(request, maxBytes = 1024 * 1024) {
  const chunks = [];
  let bytes = 0;
  for await (const chunk of request) {
    bytes += chunk.length;
    if (bytes > maxBytes) throw new Error("request_too_large");
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks).toString("utf8"));
}

export async function startAnswererServer({
  environment = process.env,
  createAnswerer = createNativeQuestionAnswerer,
  createServer = http.createServer,
} = {}) {
  if (environment.OPENAI_API_KEY !== "proxy-managed-placeholder") throw new Error("answerer requires placeholder authorization");
  const fixedContext = parseFixedContext(environment.ANSWERER_CONTEXT_B64);
  const answerer = createAnswerer({
    model: environment.OPENAI_MODEL_NAME,
    baseURL: environment.OPENAI_BASE_URL,
    apiKey: environment.OPENAI_API_KEY,
  });
  const dispatch = createAnswererSidecarRequestHandler({ answerer, fixedContext });
  const server = createServer(async (request, response) => {
    try {
      const pathname = new URL(request.url, "http://answerer.invalid").pathname;
      const body = request.method === "POST" ? await readJSON(request) : null;
      const result = await dispatch({ method: request.method, pathname, body });
      response.statusCode = result.status;
      response.setHeader("content-type", "application/json");
      response.end(JSON.stringify(result.body));
    } catch {
      response.statusCode = 400;
      response.setHeader("content-type", "application/json");
      response.end(JSON.stringify({ error: "invalid_request" }));
    }
  });
  await new Promise((resolve, reject) => {
    server.once?.("error", reject);
    server.listen(8090, "0.0.0.0", resolve);
  });
  return server;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  startAnswererServer().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
