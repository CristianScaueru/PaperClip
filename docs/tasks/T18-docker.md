# T18 — Package API and web in one reproducible image

- [ ] Planned; not started.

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

- [ ] Clean root Docker build yields one runnable image serving web/API correctly with no startup package download.
- [ ] Non-root mounted-volume read/write, health check timings, signal drain and direct note route fallback all pass.
- [ ] Container replacement retains same volume/identity and recorded image digest; no anonymous-volume substitution.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
