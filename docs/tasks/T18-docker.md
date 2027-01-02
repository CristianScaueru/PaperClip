# T18 — Package API and web in one reproducible image

- [ ] In progress. Image and container checks are in CI; see evidence below. The digest and candidate-image steps are pending (see the last acceptance row).

## Goal

Produce a single runnable image with a safe retained-data contract.

## Sources and principles

- [Source definition](../self-hosting.md#packaging-contract)
- [Source definition](../self-hosting.md#persistent-storage-contract)

Principles: [EP-02](../engineering-principles.md#ep-02), [EP-07](../engineering-principles.md#ep-07), [EP-11](../engineering-principles.md#ep-11), [EP-12](../engineering-principles.md#ep-12). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T15](T15-organization-ui.md), [T16](T16-client-examples.md), [T17](T17-health-shutdown.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`Dockerfile, .dockerignore, deployment image metadata, tests/container/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Use one root multi-stage Dockerfile for separate API/web builds and final runtime with pinned chosen dependencies; include built assets and health probe.
2. Run documented non-root user, expose 8080, use production API process to serve / and /api/ plus health; require no runtime downloads or frontend dev server.
3. Configure health check: readiness every 10 seconds, timeout 2 seconds, start period 30 seconds, unhealthy after three failures.
4. Document mounted entire /data and runtime ownership; verify initialized-store reuse, process signal delivery and 30-second Docker stop grace.
5. Build chosen supported architectures, record image provenance/version/digest and ensure documentation names only actually tested variants.

## Data, API and UI contract

One instance/container, no external database container. Unknown API/health routes never fall back to SPA HTML; origin-root hosting only.

## Edge cases and failure handling

Image build does not initialize operator storage. Missing data/sidecars and permissions surface errors; image-layer data cannot count as persistence.

## Acceptance criteria and tests

- [x] Clean root Docker build yields one runnable image serving web/API correctly with no startup package download. **Done:** `container` job in `.github/workflows/ci.yml` builds from a clean checkout and runs `tests/container/image_checks.sh` (routes, health, API write). Startup downloads nothing: `pip install` and `npm ci` run only in the build stages. Evidence: CI run [53203420726](https://github.com/CristianScaueru/PaperClip/actions/runs/53203420726) on revision 081e408 (PR #4), job "Container image checks", steps "Build image from a clean checkout" and "Run container acceptance checks", all PASS.
- [x] Non-root mounted-volume read/write, health check timings, signal drain and direct note route fallback all pass. **Done:** `image_checks.sh` checks uid 10001, a write probe in `/data`, the image healthcheck (10s/2s/30s/3), `docker stop` exit 0 in under 20s, and `/notes/abc123` returning HTML. Host-process equivalent: `tests/container/process_lifecycle.sh` (CI job "API unit tests", step "Production path (Waitress) lifecycle"). Evidence: same run, PASS lines "runs as uid 10001", "healthcheck", "docker stop exits 0 in 1s", "direct note route falls back".
- [ ] Container replacement retains same volume/identity and recorded image digest; no anonymous-volume substitution. **Partly checked in CI, digest part not verifiable here.** CI proves: replacement container on the same named volume keeps the note, and `/data` is the named volume (PASS "acknowledged note survives container replacement", "replacement uses the same named volume"). Not verifiable here: a recorded *published* digest. That exists only after a manual release run with `publish: true`. Manual step: run the release-candidate workflow with `version` set and `publish` true, then copy the `ghcr.io/cristianscaueru/paperclip@sha256:...` digest from the job summary.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Revision 081e408; environment: GitHub-hosted ubuntu-24.04 with Docker; commands are in `tests/container/`; logs are in the run above. Checks not yet run in CI: the publish-time digest step.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
