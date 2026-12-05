import { runIsolationProbe, runIsolatedAgentAndExport } from "./isolation.mjs";
import { assertFreshEgressProbe, runEgressProbe } from "./egress_proxy.mjs";

function executionResult(process) {
  if (process.timedOut) return { status: "timed_out", exitCode: process.exitCode, signal: process.signal };
  if (process.exitCode === 0) return { status: "completed", exitCode: 0, signal: process.signal };
  return { status: "process_error", exitCode: process.exitCode, signal: process.signal };
}

export async function executeRunsCheck({
  policy,
  egressPolicy = null,
  fingerprint,
  recorder,
  command,
  artifact,
  questionAnswer = { status: "none", asked: 0, delivered: 0, cancelled: 0 },
  grader = { status: "not_run", rawScore: null, normalizedPenalty: null },
  maxProbeAgeMs,
  timeoutMs,
  assertEgressProbe = assertFreshEgressProbe,
  runEgressProbe: executeEgressProbe = runEgressProbe,
  runProbe = runIsolationProbe,
  runAgentAndExport = runIsolatedAgentAndExport,
}) {
  const egress = egressPolicy === null ? null : await executeEgressProbe({
    policy: egressPolicy,
    fingerprint,
    privateDirectory: policy.privateDirectory,
  });
  const probe = await runProbe({ policy, fingerprint });
  const process = await runAgentAndExport({
    policy,
    fingerprint,
    reportPath: probe.reportPath,
    egressReportPath: egress?.reportPath ?? null,
    assertEgressProbe: egress === null ? null : (input) => assertEgressProbe({ ...input, policy: egressPolicy }),
    command,
    maxProbeAgeMs,
    timeoutMs,
  });
  const execution = executionResult(process);
  return recorder.finalize({
    execution,
    questionAnswer,
    artifact,
    grader,
    failure: {
      timeout: execution.status === "timed_out",
      infrastructure: execution.status === "process_error",
      detail: execution.status === "completed" ? null : `isolated agent ${execution.status}`,
    },
    finalResponse: null,
  });
}