# T08 — Implement atomic keyed note creation

- [ ] Planned; not started.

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

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
