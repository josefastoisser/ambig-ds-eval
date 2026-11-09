import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtemp, mkdir, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import {
  buildPinnedProxyImage,
  createEgressPolicy,
  deployEgressProxy,
  removeEgressResources,
  runEgressProbe,
} from "../egress_proxy.mjs";
import {
  createIsolationPolicy,
  prepareIsolationVolumes,
  runIsolationProbe,
} from "../isolation.mjs";

const AGENT_IMAGE = "node:24-alpine@sha256:ebfe2f90462722a7a4de65e91990e97fe0d401c70e0e762c5b53302f905ec1c1";

function dockerUnavailableReason() {
  if (process.env.AMBIG_DS_RUN_DOCKER_TESTS !== "1") return "Set AMBIG_DS_RUN_DOCKER_TESTS=1 to run Docker integration tests";
  const result = spawnSync("docker", ["info", "--format", "{{.ServerVersion}}"], { encoding: "utf8" });
  return result.status === 0 ? null : (result.stderr || result.error?.message || "docker unavailable").trim();
}

test("actual internal-network process reaches only the approved proxy route and cannot reach public IP, forbidden host, or host gateway", async (t) => {
  const unavailable = dockerUnavailableReason();
  if (unavailable) return t.skip(unavailable);
  const root = await mkdtemp(path.join(tmpdir(), "ambig-egress-integration-"));
  const privateDirectory = path.join(root, "private");
  const workspace = path.join(root, "workspace");
  const runtimeDirectory = path.join(root, "runtime");
  await Promise.all([mkdir(privateDirectory), mkdir(workspace), mkdir(runtimeDirectory)]);
  await writeFile(path.join(workspace, "task.md"), "integration task\n");
  await writeFile(path.join(runtimeDirectory, "model.txt"), "runtime asset\n");
  const suffix = path.basename(root).toLowerCase();
  const proxyImage = await buildPinnedProxyImage({
    contextDirectory: path.resolve(import.meta.dirname, "../proxy"),
    tag: `ambig-egress-proxy-${suffix}`,
  });
  const policy = createEgressPolicy({
    proxyImage,
    agentImage: AGENT_IMAGE,
    upstreamHost: "api.marketplace.novo-genai.com",
    upstreamPort: 443,
    internalNetwork: `ambig-internal-${suffix}`,
    externalNetwork: `ambig-external-${suffix}`,
    proxyContainer: `ambig-proxy-${suffix}`,
    credentialEnvironmentKey: "OPENAI_API_KEY",
    allowedRoutes: [{ method: "POST", path: "/v1/chat/completions" }],
  });
  const credentialFile = path.join(privateDirectory, "proxy-secret");
  await writeFile(credentialFile, "integration-placeholder", { mode: 0o600 });
  t.after(async () => {
    await removeEgressResources({
      policy,
      workspaceVolume: `ambig-ws-${suffix}`,
      runtimeVolume: `ambig-runtime-${suffix}`,
      credentialFile,
    }).catch(() => {});
    spawnSync("docker", ["image", "rm", "-f", proxyImage]);
    await rm(root, { recursive: true, force: true });
  });

  await deployEgressProxy({ policy, credentialFile });
  const fingerprint = { sha256: "integration-fingerprint" };
  const report = await runEgressProbe({ policy, fingerprint, privateDirectory });

  assert.equal(report.ok, true, JSON.stringify(report, null, 2));
  for (const name of ["approved API route available", "direct public IP blocked", "forbidden hostname blocked", "host gateway blocked", "method misuse blocked"]) {
    assert.equal(report.checks.find((check) => check.name === name)?.ok, true, name);
  }

  const isolation = createIsolationPolicy({
    image: AGENT_IMAGE,
    workspace,
    runtimeDirectory,
    privateDirectory,
    workspaceVolume: `ambig-ws-${suffix}`,
    runtimeVolume: `ambig-runtime-${suffix}`,
    requiredReads: ["/workspace/task.md", "/runtime/model.txt"],
    forbiddenPaths: ["/Users", "/host_mnt", "/run/host"],
    network: {
      mode: "restricted-proxy",
      internalNetwork: policy.internalNetwork,
      proxyContainer: policy.proxyContainer,
      policySha256: report.binding.policySha256,
    },
  });
  await prepareIsolationVolumes({ policy: isolation });
  const isolationReport = await runIsolationProbe({ policy: isolation, fingerprint });

  assert.equal(isolationReport.ok, true, JSON.stringify(isolationReport, null, 2));
  for (const name of ["approved API route available", "direct public IP blocked", "forbidden hostname blocked", "host gateway blocked", "method misuse blocked"]) {
    assert.equal(isolationReport.checks.find((check) => check.name === name)?.ok, true, `isolation: ${name}`);
  }
});
