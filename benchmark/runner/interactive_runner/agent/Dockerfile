# Platform-specific binaries are fetched by one stage per CPU architecture (BuildKit sets TARGETARCH,
# so `docker build` on x86_64 or arm64 hosts picks the matching stage and pinned checksum).
ARG TARGETARCH

FROM python:3.11.16-slim-bookworm@sha256:a36c24f9cbdf4fd0f52d67f0823eeac19c2028c637cecc392d97f980d4fec56b AS python

RUN python -m pip install --no-cache-dir --only-binary=:all: \
	numpy==2.4.4 \
	pandas==3.0.2 \
	scipy==1.17.1 \
	scikit-learn==1.8.0 \
 && python -c "import numpy, pandas, scipy, sklearn; assert numpy.__version__ == '2.4.4'; assert pandas.__version__ == '3.0.2'; assert scipy.__version__ == '1.17.1'; assert sklearn.__version__ == '1.8.0'"

FROM scratch AS platform-arm64
ADD --checksum=sha256:c842ae8596e4e11ac313abae752a397d822a29441e873b297e024fb46a92e8aa https://registry.npmjs.org/opencode-linux-arm64/-/opencode-linux-arm64-1.14.41.tgz /opencode-linux.tgz
ADD --checksum=sha256:2b661c6ef508e902f388e9098d9c4c5aca72c87b55922d94abdba830b4dc885e https://github.com/BurntSushi/ripgrep/releases/download/15.1.0/ripgrep-15.1.0-aarch64-unknown-linux-gnu.tar.gz /ripgrep.tgz

# opencode-linux-x64: checksum is the registry's published sha512 (dist.integrity); ripgrep: the release's published .sha256
FROM scratch AS platform-amd64
ADD --checksum=sha512:3e96863f3e4c5bc85de89d5d5499d4af99e818e5003edbc46aa3bc6cf9678749f24c023f7178f2dcdcc54fee5f0f743623288e6e70161048167adcc617a84c18 https://registry.npmjs.org/opencode-linux-x64/-/opencode-linux-x64-1.14.41.tgz /opencode-linux.tgz
ADD --checksum=sha256:1c9297be4a084eea7ecaedf93eb03d058d6faae29bbc57ecdaf5063921491599 https://github.com/BurntSushi/ripgrep/releases/download/15.1.0/ripgrep-15.1.0-x86_64-unknown-linux-musl.tar.gz /ripgrep.tgz

FROM platform-${TARGETARCH} AS platform

FROM node:24.14.0-bookworm-slim@sha256:d8e448a56fc63242f70026718378bd4b00f8c82e78d20eefb199224a4d8e33d8

ARG TARGETARCH

COPY --from=python /usr/local /usr/local
ADD --checksum=sha256:49aff5e03739055f79969a27ad243c228d3a74f14c8b4550e3aac5b3a33dcabe https://registry.npmjs.org/opencode-ai/-/opencode-ai-1.14.41.tgz /build/opencode-ai.tgz
ADD --checksum=sha256:7a4603923741d5adbb459b5a778dd400b3a3899e2ef91477b4d9e5dfbb345d2a https://registry.npmjs.org/@opencode-ai/sdk/-/sdk-1.14.39.tgz /build/opencode-ai-sdk.tgz
ADD --checksum=sha256:7473f3e0be100a668fb1f03ea72820192e48f5e3f3ce8ed4597984a91a23aa82 https://registry.npmjs.org/@ai-sdk/openai-compatible/-/openai-compatible-1.0.22.tgz /build/openai-compatible.tgz
ADD --checksum=sha256:fa7c09996572ec485d68efcf63da5833aff72517e9b0f728d72203fde849628e https://registry.npmjs.org/@ai-sdk/provider/-/provider-2.0.0.tgz /build/provider.tgz
ADD --checksum=sha256:3096674980eb2a2daa9888f68d8926704a929122cf74b10e29667ce5851f049f https://registry.npmjs.org/@ai-sdk/provider-utils/-/provider-utils-3.0.12.tgz /build/provider-utils.tgz
ADD --checksum=sha256:9f3a904d9fc8589fea44af5bb9a41e8dd7a74c3b37a3e01cd072e49f66d4c167 https://registry.npmjs.org/eventsource-parser/-/eventsource-parser-3.0.5.tgz /build/eventsource-parser.tgz
ADD --checksum=sha256:cee8a097e432a6d91226fa49726a830d97c32e8b0bc3c7c0d7766eb2550e7c44 https://registry.npmjs.org/@standard-schema/spec/-/spec-1.0.0.tgz /build/standard-schema-spec.tgz
ADD --checksum=sha256:2b28fff2ff3ac4907c78c0012b43a93dd46395b43f3a55084c119f62e375b349 https://registry.npmjs.org/json-schema/-/json-schema-0.4.0.tgz /build/json-schema.tgz
ADD --checksum=sha256:193e3a33dc66d679d522c40e6a5138788646d3c6a5039d0c5c2b3bede83b6635 https://registry.npmjs.org/zod/-/zod-4.1.8.tgz /build/zod.tgz
COPY --from=platform /opencode-linux.tgz /build/opencode-linux.tgz
COPY --from=platform /ripgrep.tgz /build/ripgrep.tgz

RUN case "$TARGETARCH" in \
      arm64) OPENCODE_PLATFORM=arm64; RIPGREP_DIR=ripgrep-15.1.0-aarch64-unknown-linux-gnu ;; \
      amd64) OPENCODE_PLATFORM=x64; RIPGREP_DIR=ripgrep-15.1.0-x86_64-unknown-linux-musl ;; \
      *) echo "unsupported architecture: $TARGETARCH (use linux/amd64 or linux/arm64)" >&2; exit 1 ;; \
    esac \
 && test "$(sha256sum /build/opencode-ai.tgz | cut -d' ' -f1)" = "49aff5e03739055f79969a27ad243c228d3a74f14c8b4550e3aac5b3a33dcabe" \
 && test "$(sha256sum /build/opencode-ai-sdk.tgz | cut -d' ' -f1)" = "7a4603923741d5adbb459b5a778dd400b3a3899e2ef91477b4d9e5dfbb345d2a" \
 && test "$(sha256sum /build/openai-compatible.tgz | cut -d' ' -f1)" = "7473f3e0be100a668fb1f03ea72820192e48f5e3f3ce8ed4597984a91a23aa82" \
 && test "$(sha256sum /build/provider.tgz | cut -d' ' -f1)" = "fa7c09996572ec485d68efcf63da5833aff72517e9b0f728d72203fde849628e" \
 && test "$(sha256sum /build/provider-utils.tgz | cut -d' ' -f1)" = "3096674980eb2a2daa9888f68d8926704a929122cf74b10e29667ce5851f049f" \
 && test "$(sha256sum /build/eventsource-parser.tgz | cut -d' ' -f1)" = "9f3a904d9fc8589fea44af5bb9a41e8dd7a74c3b37a3e01cd072e49f66d4c167" \
 && test "$(sha256sum /build/standard-schema-spec.tgz | cut -d' ' -f1)" = "cee8a097e432a6d91226fa49726a830d97c32e8b0bc3c7c0d7766eb2550e7c44" \
 && test "$(sha256sum /build/json-schema.tgz | cut -d' ' -f1)" = "2b28fff2ff3ac4907c78c0012b43a93dd46395b43f3a55084c119f62e375b349" \
 && test "$(sha256sum /build/zod.tgz | cut -d' ' -f1)" = "193e3a33dc66d679d522c40e6a5138788646d3c6a5039d0c5c2b3bede83b6635" \
 && mkdir -p /opt/opencode/node_modules/opencode-ai /opt/opencode/node_modules/@opencode-ai/sdk /opt/opencode/node_modules/@ai-sdk/openai-compatible /opt/opencode/node_modules/@ai-sdk/provider /opt/opencode/node_modules/@ai-sdk/provider-utils /opt/opencode/node_modules/eventsource-parser /opt/opencode/node_modules/@standard-schema/spec /opt/opencode/node_modules/json-schema /opt/opencode/node_modules/zod /opt/opencode/node_modules/opencode-linux-${OPENCODE_PLATFORM} /opt/opencode/bin \
 && tar -xzf /build/opencode-ai.tgz --strip-components=1 -C /opt/opencode/node_modules/opencode-ai \
 && tar -xzf /build/opencode-ai-sdk.tgz --strip-components=1 -C /opt/opencode/node_modules/@opencode-ai/sdk \
 && tar -xzf /build/openai-compatible.tgz --strip-components=1 -C /opt/opencode/node_modules/@ai-sdk/openai-compatible \
 && tar -xzf /build/provider.tgz --strip-components=1 -C /opt/opencode/node_modules/@ai-sdk/provider \
 && tar -xzf /build/provider-utils.tgz --strip-components=1 -C /opt/opencode/node_modules/@ai-sdk/provider-utils \
 && tar -xzf /build/eventsource-parser.tgz --strip-components=1 -C /opt/opencode/node_modules/eventsource-parser \
 && tar -xzf /build/standard-schema-spec.tgz --strip-components=1 -C /opt/opencode/node_modules/@standard-schema/spec \
 && tar -xzf /build/json-schema.tgz --strip-components=1 -C /opt/opencode/node_modules/json-schema \
 && tar -xzf /build/zod.tgz --strip-components=1 -C /opt/opencode/node_modules/zod \
 && tar -xzf /build/opencode-linux.tgz --strip-components=1 -C /opt/opencode/node_modules/opencode-linux-${OPENCODE_PLATFORM} \
 && tar -xzf /build/ripgrep.tgz --strip-components=1 -C /opt/opencode/bin ${RIPGREP_DIR}/rg \
 && ln -s /opt/opencode/node_modules/opencode-ai/bin/opencode /opt/opencode/bin/opencode \
 && chmod 0755 /opt/opencode/node_modules/opencode-ai/bin/opencode /opt/opencode/node_modules/opencode-linux-${OPENCODE_PLATFORM}/bin/opencode /opt/opencode/bin/rg \
 && /opt/opencode/bin/rg --version | grep -F "ripgrep 15.1.0" \
 && rm -rf /build

ENV PATH="/opt/opencode/bin:/usr/local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ENV NODE_PATH="/opt/opencode/node_modules"

USER 65532:65532
WORKDIR /workspace
