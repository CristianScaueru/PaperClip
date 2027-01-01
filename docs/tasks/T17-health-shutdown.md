# T17 — Implement readiness, orderly shutdown and diagnostics

- [ ] Planned; not started.

## Goal

Expose trustworthy health and stop without partial writes.

## Sources and principles

- [Source definition](../self-hosting.md#health-shutdown-and-bounded-recovery)
- [Source definition](../self-hosting.md#packaging-contract)

Principles: [EP-07](../engineering-principles.md#ep-07), [EP-09](../engineering-principles.md#ep-09), [EP-12](../engineering-principles.md#ep-12). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T10](T10-folders-search.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/lifecycle/, api/health/, api/logging/, tests/lifecycle/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Validate configuration, ownership, initialized store/schema and built assets before ready; startup contention waits at most 30 seconds then exits nonzero.
2. Implement /health/live 200 without DB dependency within 1 second; readiness requires startup complete and recent committed internal read/write probe.
3. Probe every 5 seconds with 1-second deadline, no overlap, success expires after 10 seconds; failures yield 503 safe stable reason and refuse new writes until recovery.
4. On SIGTERM immediately become unready and reject new writes with 503; drain/rollback active transactions within 10 seconds, close connections and exit within 20 seconds.
5. Log timestamp, severity, request correlation and actionable codes to stdout/stderr; omit note bodies, sensitive payloads and storage paths in HTTP errors.

## Data, API and UI contract

Health probes never replay user writes. Listening socket alone is not readiness. Running faults preserve original store; no reset/rewrite.

## Edge cases and failure handling

Failed probe, missing assets, corruption and incompatible schema remain unready. Checkpoint problems cannot trigger sidecar deletion.

## Acceptance criteria and tests

- [ ] Probe cadence/deadline/expiry are measured; readiness fails with storage fault and recovers within 10 seconds after restored usable storage.
- [ ] SIGTERM during save yields whole commit or rollback, new writes 503 and exit <=20 seconds; no false Saved.
- [ ] Logs identify failure/request without recording note source; startup cannot hang indefinitely on contention.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
