FROM node:24-alpine@sha256:ebfe2f90462722a7a4de65e91990e97fe0d401c70e0e762c5b53302f905ec1c1
COPY --chown=65532:65532 server.mjs /app/server.mjs
USER 65532:65532
ENTRYPOINT ["node", "/app/server.mjs"]
