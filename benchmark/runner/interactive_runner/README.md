# Runner modules

Read `../README.md` for setup, entry points, recording, and limitations. This is
a maintained local copy of the tested execution core; `../UPSTREAM.json` records
its provenance and `../LICENSE` preserves its license.

- `runner.mjs`: native question lifecycle and ordinary/generic/explicit wrappers.
- `package.mjs`: unique attempt allocation, public staging, audits and fingerprints.
- `recording.mjs`: role-aware observable evidence, outcomes and artifact snapshots.
- `execution.mjs`: orchestration and `createTaskOperations` injection hooks.
- `cli.mjs`: `executeCLI`, selection and dry-run/live execution gates.
- `isolation.mjs`, `egress_proxy.mjs`, `answerer_sidecar.mjs`: Docker boundaries.
- `opencode_controller.mjs`: container-only controller (SDK installed in agent image).

New tasks inject their catalog and package/staging/grading operations through a
small adapter. See `../TASK_PACKAGE_CONTRACT.md` and the existing V3 adapters in
`../../scripts/run_*.mjs`. The raw CLI retains legacy Target/Metric discovery and explicit Custom adapter hooks
for compatibility, but does not discover new RQ1 decision pairs automatically.
Its optional legacy catalog defaults are local `RQ2/legacy_catalogs/` paths;
these catalogs are not shipped. Use the task adapter or `../run.mjs`.

Do not bypass pinned-image checks, model preflight, proxy/isolation probes,
workspace audits, native question recording, or immutable attempt allocation
when adding a task adapter. Task-specific graders execute on the private host.

`execution.mjs` is a library and does not launch an experiment when executed.
`DEFAULT_RUNTIME_CONFIG` holds only model, versions and budgets; the explicitly
named `LEGACY_SMOKE_PLAN` is a compatibility example used by regression tests.
Custom packages require an injected catalog, preparation, evaluator preflight and
grading hooks. Shared CSV checks live in `tabular_validation.mjs`; there is no
hard-coded pilot catalog or pilot grader dispatch.
