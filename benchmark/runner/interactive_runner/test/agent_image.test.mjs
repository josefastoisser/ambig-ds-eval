import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const dockerfile = new URL("../agent/Dockerfile", import.meta.url);

test("agent image pins the exact Runner runtime and package archives", async () => {
  const source = await readFile(dockerfile, "utf8");

  assert.match(source, /^FROM node:24\.14\.0-bookworm-slim@sha256:d8e448a56fc63242f70026718378bd4b00f8c82e78d20eefb199224a4d8e33d8$/m);
  assert.match(source, /opencode-ai-1\.14\.41\.tgz/);
  assert.match(source, /sdk-1\.14\.39\.tgz/);
  assert.match(source, /openai-compatible-1\.0\.22\.tgz/);
  assert.match(source, /provider-2\.0\.0\.tgz/);
  assert.match(source, /provider-utils-3\.0\.12\.tgz/);
  assert.match(source, /eventsource-parser-3\.0\.5\.tgz/);
  assert.match(source, /spec-1\.0\.0\.tgz/);
  assert.match(source, /json-schema-0\.4\.0\.tgz/);
  assert.match(source, /zod-4\.1\.8\.tgz/);
  assert.match(source, /opencode-linux-arm64-1\.14\.41\.tgz/);
  assert.match(source, /opencode-linux-x64-1\.14\.41\.tgz/);
  assert.match(source, /^ARG TARGETARCH$/m);
  assert.match(source, /^FROM platform-\$\{TARGETARCH\} AS platform$/m);
  assert.match(source, /ADD --checksum=sha512:[0-9a-f]{128} .*opencode-linux-x64-1\.14\.41\.tgz/);
  assert.match(source, /ADD --checksum=sha256:[0-9a-f]{64} .*opencode-linux-arm64-1\.14\.41\.tgz/);
  assert.doesNotMatch(source, /opencode-linux-arm64-musl/);
  assert.match(source, /^FROM python:3\.11\.16-slim-bookworm@sha256:a36c24f9cbdf4fd0f52d67f0823eeac19c2028c637cecc392d97f980d4fec56b AS python$/m);
});

test("agent image pins and verifies the declared scientific Python stack", async () => {
  const source = await readFile(dockerfile, "utf8");

  assert.match(source, /numpy==2\.4\.4/);
  assert.match(source, /pandas==3\.0\.2/);
  assert.match(source, /scipy==1\.17\.1/);
  assert.match(source, /scikit-learn==1\.8\.0/);
  assert.match(source, /import numpy, pandas, scipy, sklearn/);
});

test("agent image pins and verifies ripgrep for offline glob and grep tools", async () => {
  const source = await readFile(dockerfile, "utf8");

  assert.match(source, /ripgrep-15\.1\.0-aarch64-unknown-linux-gnu\.tar\.gz/);
  assert.match(source, /ADD --checksum=sha256:[0-9a-f]{64} .*ripgrep-15\.1\.0-aarch64-unknown-linux-gnu\.tar\.gz/);
  assert.match(source, /ripgrep-15\.1\.0-x86_64-unknown-linux-musl\.tar\.gz/);
  assert.match(source, /ADD --checksum=sha256:[0-9a-f]{64} .*ripgrep-15\.1\.0-x86_64-unknown-linux-musl\.tar\.gz/);
  assert.match(source, /unsupported architecture/);
  assert.match(source, /rg --version/);
});