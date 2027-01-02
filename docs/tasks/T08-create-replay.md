# T08 — Implement atomic keyed note creation

- [x] Implemented; keyed note creation verified at d3b8fa8 (LOC-44). Re-cited at 0932e65 (LOC-113): CI run [53291588630](https://github.com/CristianScaueru/PaperClip/actions/runs/53291588630/job/165037031808), job "API, acceptance and client tests", success.

## Goal

Create exactly one note for repeated submissions of one retained operation.

## Sources and principles

- [Source definition](../integrations.md#concurrency-and-retries)
- [Source definition](../writing-notes.md#flow-1--create-a-note)

Principles: [EP-04](../engineering-principles.md#ep-04), [EP-06](../engineering-principles.md#ep-06). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T07](T07-reads-pagination.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/notes/create/, api/storage/replay/, tests/contracts/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Require a 16–128 character ASCII letter/digit/hyphen/underscore Idempotency-Key; scope key storage to note creation on this instance.
2. Persist exact decoded submitted title/content and effective folderId (omitted equals null), created identity and original 201 body/Location/ETag atomically with the note.
3. Canonicalize saved fields through validation while comparing replay equality using submitted decoded values; JSON spacing/key order are irrelevant.
4. Serialize concurrent same-key creation; replay equal payloads, return 409 for different values and bounded 503 on contention without duplication.
5. Retain records for at least 24 hours across restart; define cleanup boundaries and preserve replay response even if resource is later edited/deleted.

## Data, API and UI contract

201 represents committed creation. Replay returns the original response; clients must GET Location for current state. No operation-history endpoint.

## Edge cases and failure handling

Do not recreate deleted notes from replay or use a fresh key after a timeout. Deduplication after retention is not promised.

## Acceptance criteria and tests

- [x] QA-verified: `test_T08_dropped_201_restart_replay_returns_original_location_etag_and_one_row`; existing `test_concurrent_equal_creates_and_competing_updates`.
- [x] QA-verified: `test_T08_changing_any_decoded_field_under_key_is_409_and_mutates_nothing`; `test_T08_omitted_and_null_folder_are_equal_for_replay`.
- [x] QA-verified: `test_T08_retention_survives_controlled_clock_beyond_24_hours`; `test_T08_replay_after_edit_returns_original_response_not_current_state`; `test_T08_expired_or_deleted_resource_replay_is_original_then_get_404`. Caveat: retention is indefinite by design (code comment), so there is no expiry boundary to test; only the +25 h point is checked.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Revision d3b8fa8. Command: `PYTHONPATH=<pinned waitress 3.0.2> python3 -m unittest discover -s tests -v` (full command and counts in T02 item 1). Named tests, all OK: `test_T08_dropped_201_restart_replay_returns_original_location_etag_and_one_row`, `test_T08_changing_any_decoded_field_under_key_is_409_and_mutates_nothing`, `test_T08_omitted_and_null_folder_are_equal_for_replay`, `test_T08_retention_survives_controlled_clock_beyond_24_hours`, `test_T08_replay_after_edit_returns_original_response_not_current_state`, `test_T08_expired_or_deleted_resource_replay_is_original_then_get_404`. Result: PASS. Retention is indefinite by design, so only the +25 h point is checked.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered: `test_concurrent_equal_creates_and_competing_updates` (five threads, one key, one note, all 201); 409 for different values; a bounded 503 on a keyed create under lock is covered by `test_T04_lock_beyond_5s_bounded_503_at_most_three_attempts_then_recovers`, which POSTs to `/api/v1/notes`; dropped-201 replay across restart.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows A02, A06 and the replay-after-edit row cite the d3b8fa8 runs.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Prerequisite T07 acceptance criteria are met.

[Back to roadmap](README.md)
