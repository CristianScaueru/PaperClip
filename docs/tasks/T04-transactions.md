# T04 — Implement durable mutation and bounded failure handling

- [x] Transactions and bounded failure handling verified at d3b8fa8 (LOC-44); regression checklist item closed at dd06a1f (LOC-97). Re-cited at 0932e65 (LOC-113): CI run [53291588630](https://github.com/CristianScaueru/PaperClip/actions/runs/53291588630/job/165037031808), job "API, acceptance and client tests", success.

## Goal

Make successful mutations atomic and storage failures bounded and recognizable.

## Sources and principles

- [Source definition](../self-hosting.md#health-shutdown-and-bounded-recovery)
- [Source definition](../self-hosting.md#flow-9--restart-or-recover-after-failure)

Principles: [EP-04](../engineering-principles.md#ep-04), [EP-09](../engineering-principles.md#ep-09). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T03](T03-storage.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/storage/transactions/, api/errors/, tests/storage/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Centralize transactions and commit acknowledgement; update title/body/revision/time/membership or index together as applicable.
2. Enforce a total 5-second mutation deadline, at most three attempts and 2 seconds aggregate busy wait, including backoff.
3. Retry only transient lock contention after confirmed rollback; never retry full disks, corruption, permission faults or ambiguous commits.
4. Map full disk to 507 storage_full, exhausted busy to 503 database_busy with Retry-After: 1, unavailable storage to 503 storage_unavailable.
5. Expose fault hooks in test builds for before/after commit, busy waits and process termination; ensure production logging excludes note content.

## Data, API and UI contract

No successful HTTP result can precede successful commit. A lost response after commit remains uncertain to the client.

## Edge cases and failure handling

Rollback failure and ambiguous commit are not evidence of absence. Preserve files and mark storage unhealthy; no destructive repair.

## Acceptance criteria and tests

- [x] QA-verified: `test_T04_injected_commit_failure_never_returns_success_and_keeps_previous_state`.
- [x] QA-verified: `test_T04_lock_beyond_5s_bounded_503_at_most_three_attempts_then_recovers` (<=3 connects, 503 + Retry-After, <5 s); `test_T04_full_disk_returns_507_within_deadline_and_recovers`.
- [x] QA-verified: `test_T04_forced_kill_mid_mutation_leaves_whole_records_and_intact_acknowledged_notes` (one SIGKILL after 40 acks); existing `test_concurrent_equal_creates_and_competing_updates`. The 20-kill run is T21 (H04).

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Revision d3b8fa8. Command: `PYTHONPATH=<pinned waitress 3.0.2> python3 -m unittest discover -s tests -v` (full command and counts in T02 item 1). Named tests, all OK: `test_T04_injected_commit_failure_never_returns_success_and_keeps_previous_state`; `test_T04_lock_beyond_5s_bounded_503_at_most_three_attempts_then_recovers` (a held `BEGIN IMMEDIATE`, then a POST create that returns a bounded 503 after at most three connects); `test_T04_full_disk_returns_507_within_deadline_and_recovers`; `test_T04_forced_kill_mid_mutation_leaves_whole_records_and_intact_acknowledged_notes` (one SIGKILL). Result: PASS. The 20-kill run is T21 (H04) and is not claimed here.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Closed (LOC-97). Code revision 3bd38a5 (on a476cc6; test commits 416a3d4 and dd06a1f). Command: `python3 tests/run_api_suite.py` with waitress 3.0.2 importable. Named tests: `test_T04_ambiguous_commit_reports_unknown_never_retries_and_marks_unhealthy` (the COMMIT lands then raises: one COMMIT attempt, 503 `storage_unavailable` with "outcome unknown", no `Retry-After`, readiness cleared, the row is present) and `test_T04_rollback_failure_marks_storage_unhealthy_and_leaves_no_partial_note` (ROLLBACK raises: 503 `storage_unavailable`, not 507, readiness cleared, no partial note, recovers on the next probe). The code did not match the task: a failed ROLLBACK was ignored and a failed COMMIT was reported as retryable busy. `write()` in `api/storage.py` is fixed (commit 416a3d4). A disk-full COMMIT is not an unknown outcome: it maps to 507 `storage_full` (commit 3bd38a5). The `container` job large-write check expects that 507; CI run 53285738089 got 503 before this fix. Pinned by `test_T04_disk_full_at_commit_returns_507_not_unknown_outcome`, which fails on the 416a3d4 storage code and passes on 3bd38a5. The `container` job needs Docker and was not run here. On `origin/main`, both tests fail against the previous storage code. Result: 99 tests OK; 10 of 10 full-suite repeats passed.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows A09, H04, H05 and H06 cite the d3b8fa8 runs.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Prerequisite T03 acceptance criteria are met (its three boxes are ticked). Unresolved items are recorded above.

[Back to roadmap](README.md)
