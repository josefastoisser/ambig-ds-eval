import { spawnSync } from "node:child_process";

export function authenticatedProbeProgram() {
  return String.raw`
+const [proxy, model] = process.argv.slice(1);
+try {
+  const response = await fetch("http://" + proxy + ":8080/v1/chat/completions", {
+    method: "POST",
+    headers: { authorization: "Bearer proxy-managed-placeholder", "content-type": "application/json" },
+    body: JSON.stringify({ model, messages: [{ role: "user", content: "Reply with exactly OK." }] }),
+  });
+  let shape = "invalid";
+  try {
+    const body = await response.json();
+    if (typeof body?.choices?.[0]?.message?.content === "string") shape = "chat-completion";
+  } catch {}
+  process.stdout.write(JSON.stringify({ status: response.status, authenticated: response.status !== 401 && response.status !== 403, responseShape: shape }));
+} catch (error) {
+  process.stdout.write(JSON.stringify({ status: 0, authenticated: false, responseShape: "transport-error" }));
+  process.exitCode = 1;
+}
+`.replace(/^\+/gm, "");
}

export function validateRedactedAuthenticatedResult(result, credential) {
  const serialized = JSON.stringify(result);
  if (credential && serialized.includes(credential)) throw new Error("credential leakage detected in authenticated preflight result");
  if (!Number.isInteger(result?.status) || typeof result.authenticated !== "boolean" || typeof result.responseShape !== "string") throw new Error("invalid authenticated preflight result");
  return { status: result.status, authenticated: result.authenticated, responseShape: result.responseShape };
}

export async function runAuthenticatedModelPreflight({ policy, model, credential }) {
  const result = spawnSync("docker", [
    "run", "--rm", "--network", policy.internalNetwork, "--read-only", "--user", "65532:65532",
    "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true", "--pids-limit", "32", "--memory", "128m", "--cpus", "0.25",
    "--env", "OPENAI_API_KEY=proxy-managed-placeholder",
    policy.agentImage, "node", "--input-type=module", "--eval", authenticatedProbeProgram(), policy.proxyContainer, model,
  ], { encoding: "utf8", maxBuffer: 1024 * 1024 });
  let payload;
  try { payload = JSON.parse(result.stdout); } catch { throw new Error("authenticated model preflight returned invalid redacted output"); }
  const report = validateRedactedAuthenticatedResult(payload, credential);
  if (result.status !== 0 || report.status < 200 || report.status >= 300 || !report.authenticated || report.responseShape !== "chat-completion") {
    throw new Error(`authenticated model preflight failed (HTTP ${report.status}, shape ${report.responseShape})`);
  }
  return report;
}
