# T09 — Implement conditional note edits and deletion

- [x] Implemented; conditional writes verified at d3b8fa8 (LOC-44). Re-cited at 0932e65 (LOC-113): CI run [53291588630](https://github.com/CristianScaueru/PaperClip/actions/runs/53291588630/job/165037031808), job "API, acceptance and client tests", success.

## Goal

Prevent stale writes and permanent deletion of newer revisions.

## Sources and principles

- [Source definition](../integrations.md#concurrency-and-retries)
- [Source definition](../organizing-notes.md#flow-6--delete-a-note-with-explicit-confirmation)

Principles: [EP-04](../engineering-principles.md#ep-04), [EP-05](../engineering-principles.md#ep-05), [EP-06](../engineering-principles.md#ep-06). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T08](T08-create-replay.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/notes/mutations/, tests/concurrency/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. PUT fully replaces title/content while preserving membership; DELETE removes only this note. Check current revision within the same write transaction.
2. Require exactly one strong If-Match: missing 428; wildcard/weak/multiple malformed tags 400; stale 412; missing resource 404.
3. Advance revision on every successful PUT even for equal text, with server updatedAt; return current representation/new ETag only after commit.
4. Return 204 empty body for successful DELETE; repeated deletion returns 404. Preserve folders and referencing note text.
5. Add GET-based reconciliation contract cases for response loss, subsequent competing writes and absent resources.

## Data, API and UI contract

No unconditional overwrite, implicit recreation, automatic merge or undo. IDs never reused. Text equality confirms desired current state, not writer identity.

## Edge cases and failure handling

Delete timeout is uncertain until GET; a present note requires explicit client resolution, not blind fresh-tag retry.

## Acceptance criteria and tests

- [x] QA-verified: `test_T09_second_writer_with_same_revision_gets_412_and_content_is_winner`; `test_T09_stale_delete_cannot_remove_winner`; existing concurrent-update test.
- [x] QA-verified: `test_T09_put_keeps_folder_and_url_and_rejects_membership_field`; `test_T09_deleting_last_member_keeps_folder_and_unrelated_notes`.
- [x] QA-verified: `test_T09_lost_success_reconciled_by_get_and_deleted_id_inert`.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Revision d3b8fa8. Command: `PYTHONPATH=<pinned waitress 3.0.2> python3 -m unittest discover -s tests -v` (full command and counts in T02 item 1). Named tests, all OK: `test_T09_second_writer_with_same_revision_gets_412_and_content_is_winner`, `test_T09_stale_delete_cannot_remove_winner` (412; note intact), `test_T09_put_keeps_folder_and_url_and_rejects_membership_field`, `test_T09_deleting_last_member_keeps_folder_and_unrelated_notes`, `test_T09_lost_success_reconciled_by_get_and_deleted_id_inert`. Result: PASS.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered: concurrent competing PUTs (`test_concurrent_equal_creates_and_competing_updates`: two threads, one 200 and one 412); stale-delete refusal; lost-success reconciliation by GET; deleted id stays inert.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows A05 and A07 cite the d3b8fa8 runs.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Prerequisite T08 acceptance criteria are met.

[Back to roadmap](README.md)
