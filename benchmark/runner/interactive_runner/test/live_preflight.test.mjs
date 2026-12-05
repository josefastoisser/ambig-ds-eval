import assert from "node:assert/strict";
import test from "node:test";

import { authenticatedProbeProgram, validateRedactedAuthenticatedResult } from "../live_preflight.mjs";

test("authenticated probe source and validated report cannot contain or emit the credential", () => {
  const secret = "sensitive-unit-test-value";
  const program = authenticatedProbeProgram();
  assert.equal(program.includes(secret), false);
  assert.equal(program.includes("temperature"), false);
  assert.equal(program.includes("max_tokens"), false);
  const report = validateRedactedAuthenticatedResult({ status: 200, authenticated: true, responseShape: "chat-completion" }, secret);
  assert.deepEqual(report, { status: 200, authenticated: true, responseShape: "chat-completion" });
  assert.equal(JSON.stringify(report).includes(secret), false);
  assert.throws(() => validateRedactedAuthenticatedResult({ status: 200, authenticated: true, responseShape: secret }, secret), /credential leakage/i);
});
