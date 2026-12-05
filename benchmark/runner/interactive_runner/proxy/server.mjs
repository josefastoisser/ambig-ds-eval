import dns from "node:dns/promises";
import fs from "node:fs";
import http from "node:http";
import https from "node:https";
import net from "node:net";

const HOP_BY_HOP = new Set(["connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade"]);
const MAX_BODY_BYTES = 16 * 1024 * 1024;

function blockedAddress(address) {
  if (net.isIPv4(address)) {
    const [a, b] = address.split(".").map(Number);
    return a === 0 || a === 10 || a === 127 || (a === 169 && b === 254) || (a === 172 && b >= 16 && b <= 31)
      || (a === 192 && b === 168) || a >= 224;
  }
  if (net.isIPv6(address)) {
    const normalized = address.toLowerCase();
    return normalized === "::" || normalized === "::1" || normalized.startsWith("fc") || normalized.startsWith("fd")
      || /^fe[89ab]/.test(normalized) || normalized.startsWith("ff");
  }
  return true;
}

async function readBody(request) {
  const chunks = [];
  let size = 0;
  for await (const chunk of request) {
    size += chunk.length;
    if (size > MAX_BODY_BYTES) throw new Error("request body too large");
    chunks.push(chunk);
  }
  return Buffer.concat(chunks);
}

function filteredHeaders(headers) {
  return Object.fromEntries(Object.entries(headers ?? {}).filter(([key]) => !HOP_BY_HOP.has(key.toLowerCase()) && key.toLowerCase() !== "authorization" && key.toLowerCase() !== "host"));
}

function defaultTransport(request) {
  return new Promise((resolve, reject) => {
    const upstream = https.request({
      hostname: request.address,
      port: request.port,
      servername: request.servername,
      method: request.method,
      path: request.path,
      headers: { ...request.headers, host: request.servername },
      lookup: (_hostname, _options, callback) => callback(null, request.address, net.isIPv6(request.address) ? 6 : 4),
    }, (response) => {
      const chunks = [];
      response.on("data", (chunk) => chunks.push(chunk));
      response.on("end", () => resolve({ status: response.statusCode, headers: filteredHeaders(response.headers), body: Buffer.concat(chunks) }));
    });
    upstream.on("error", reject);
    upstream.end(request.body);
  });
}

export function createProxyHandler({ upstreamHost, upstreamPort, listenHost, credential, allowedRoutes, resolve = (host) => dns.lookup(host, { all: true, verbatim: true }), transport = defaultTransport }) {
  if (!credential) throw new Error("proxy credential is required");
  const routes = new Set(allowedRoutes.map(({ method, path }) => `${method} ${path}`));
  return async function handler(request, response) {
    try {
      const host = String(request.headers?.host ?? "").split(":")[0].toLowerCase();
      if (host !== listenHost.toLowerCase() || request.method !== "POST" || typeof request.url !== "string" || !request.url.startsWith("/") || request.url.startsWith("//") || request.url.includes("://")) {
        response.setHeader("x-ambig-proxy-result", "policy-rejected");
        response.statusCode = 403; response.end("forbidden\n"); return;
      }
      const parsed = new URL(request.url, "http://proxy.invalid");
      if (parsed.search || parsed.hash || !routes.has(`${request.method} ${parsed.pathname}`)) {
        response.setHeader("x-ambig-proxy-result", "policy-rejected");
        response.statusCode = 403; response.end("forbidden\n"); return;
      }
      const answers = await resolve(upstreamHost);
      if (!Array.isArray(answers) || answers.length === 0 || answers.some(({ address }) => blockedAddress(address))) throw new Error("upstream DNS returned a prohibited address");
      const chosen = answers[0].address;
      const body = await readBody(request);
      const upstream = await transport({
        hostname: upstreamHost,
        address: chosen,
        port: upstreamPort,
        servername: upstreamHost,
        method: request.method,
        path: parsed.pathname,
        headers: { ...filteredHeaders(request.headers), authorization: `Bearer ${credential}` },
        body,
      });
      response.statusCode = upstream.status;
      for (const [name, value] of Object.entries(upstream.headers ?? {})) if (value !== undefined) response.setHeader(name, value);
      response.setHeader("x-ambig-proxy-result", "upstream-response");
      response.end(upstream.body);
    } catch {
      response.setHeader("x-ambig-proxy-result", "proxy-error");
      response.statusCode = 502;
      response.end("upstream unavailable\n");
    }
  };
}

function main() {
  const encoded = process.env.AMBIG_PROXY_POLICY;
  const credential = fs.readFileSync("/run/secrets/openai_api_key", "utf8").trim();
  if (!encoded || !credential) throw new Error("proxy policy and credential are required");
  const policy = JSON.parse(Buffer.from(encoded, "base64url").toString("utf8"));
  const server = http.createServer(createProxyHandler({ ...policy, credential }));
  server.on("connect", (_request, socket) => socket.destroy());
  server.on("upgrade", (_request, socket) => socket.destroy());
  server.listen(8080, "0.0.0.0");
}

if (import.meta.url === new URL(`file://${process.argv[1]}`).href) main();
