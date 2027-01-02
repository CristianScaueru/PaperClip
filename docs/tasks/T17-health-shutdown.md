# T17 — Implement readiness, orderly shutdown and diagnostics

- [ ] Partly implemented at 0932e65 (LOC-113): readiness, probe cadence and startup bounds are verified by CI, and the SIGTERM write-refusal defect (line 43, LOC-19/LOC-20) is still open, so this task stays unticked.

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

- [x] QA-verified: `test_T17_probe_cadence_is_5_seconds`; `test_T17_probe_deadline_is_bounded_under_lock_and_fails_readiness`; `test_T17_storage_fault_recovers_on_next_probe_after_restore`; `test_T17_success_expires_after_10_seconds_without_probe`. Caveat: cadence and expiry use a fake event and patched clock, not wall time. Re-cited at 0932e65 (LOC-113): CI run [53291588630](https://github.com/CristianScaueru/PaperClip/actions/runs/53291588630/job/165037031808) job "API, acceptance and client tests", success (strict T17 test excluded by design).
- [ ] **PARTIAL, defect D3 reopened (LOC-19):** exit within 20 s (`test_T17_sigterm_exit_within_20s_and_no_new_success_after_term`) and whole commit or rollback (`test_T17_acknowledged_notes_survive_sigterm_with_intact_storage`) PASS. New writes during shutdown still fail: `test_T17_new_writes_during_shutdown_receive_503_not_connection_refused` FAILS with `['503', 'refused']`. Four writes per shutdown are reset on keep-alive connections while the process is still alive. "No false Saved" is a UI check: **not verifiable here**; manual step: run the web app, start a save, send SIGTERM to the container, and confirm no Saved indicator appears. LOC-20 residual (measured, test unchanged, box stays open): the remaining resets are all on connections the kernel completed but the server never accepted, reset when the listener closed. Rates: 3 in 277, 3 in 166, 2 in 1,205 and 1 in 1,000 (before) / 3 in 1,000 (narrowed). No application fix found; decision pending with the user. Not automated in the Compose browser job (CI run 53292510768, `6863b9d`, job “Local Docker Compose stack”, passed): that job has no way to hold a save in flight, because a save completes in milliseconds and the server has no write-delay hook. A SIGTERM sent during a save would race the write and could pass or fail for the wrong reason, so this check stays not verifiable here and in CI.
- [x] QA-verified: `test_T17_logs_identify_failed_request_and_omit_note_content`; `test_T17_startup_under_contention_is_bounded`; `test_T17_shutdown_is_clean_without_worker_tracebacks` (D4) passes, and no traceback appeared in 8 probe runs. Re-cited at 0932e65 (LOC-113): CI run [53291588630](https://github.com/CristianScaueru/PaperClip/actions/runs/53291588630/job/165037031808), success.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Partly recorded at 0932e65 (LOC-113): for the lines 42 and 44 checks, CI run 53291588630 (API job, success). For line 43, the strict test `test_T17_new_writes_during_shutdown_receive_503_not_connection_refused` fails in the allowed-to-fail job, and the manual SIGTERM UI check is not done. Both stay open.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
