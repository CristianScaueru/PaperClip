# T07 — Implement note reads and stable keyset pagination

- [~] Reads and keyset pagination verified at d3b8fa8 (LOC-44). Checklist item 2 stays open.

## Goal

Provide current reads and traversable integration collections.

## Sources and principles

- [Source definition](../integrations.md#pagination)
- [Source definition](../integrations.md#resources-and-methods)

Principles: [EP-03](../engineering-principles.md#ep-03), [EP-05](../engineering-principles.md#ep-05). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T06](T06-http-contract.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/notes/reads/, api/pagination/, tests/contracts/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. GET notes by immutable identity, returning current source, membership, timestamps, ETag and resource relations; missing/deleted IDs return 404 with collection navigation but no deleted content.
2. List summaries ordered createdAt ASC then id ASC, omitting content; validate limit 1..100, default 50.
3. Encode cursor ordering key and page size independent of the boundary row; reject malformed cursors/conflicting limit and unsupported query parameters.
4. Generate self/first/next/item/create-note links; omit next at end and return items: [] for empty collections.
5. Document non-snapshot traversal: later creates may appear, deletions disappear and edits alter summaries without moving immutable order.

## Data, API and UI contract

ETag comes from individual GET/write, not timestamp precision or summary. Cursors survive restart and deletion of the boundary note; they are not credentials.

## Edge cases and failure handling

Never use offset pagination or promise a total count, backup, or lossless change feed.

## Acceptance criteria and tests

- [x] QA-verified: `test_T07_over_100_tied_timestamps_traversed_exactly_once` (130 notes, tied `createdAt`, 6 pages); `test_T07_empty_collection_has_no_next_and_empty_items`.
- [x] QA-verified: `test_T07_cursor_boundary_deleted_and_restart_between_pages_keeps_ordering`.
- [x] QA-verified: `test_T07_invalid_limits_cursors_and_query_params_return_400`; `test_T07_fresh_reads_never_return_deleted_content`.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Revision d3b8fa8. Command: `PYTHONPATH=<pinned waitress 3.0.2> python3 -m unittest discover -s tests -v` (full command and counts in T02 item 1). Named tests, all OK: `test_T07_over_100_tied_timestamps_traversed_exactly_once` (130 notes, 6 pages), `test_T07_empty_collection_has_no_next_and_empty_items`, `test_T07_cursor_boundary_deleted_and_restart_between_pages_keeps_ordering`, `test_T07_invalid_limits_cursors_and_query_params_return_400`, `test_T07_fresh_reads_never_return_deleted_content`. Result: PASS.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. **Open (LOC-44):** step 5 and acceptance A04 describe non-snapshot traversal under concurrent creates and edits, and A04 says this is 'not separately tested'. Only deletion of the cursor boundary is exercised. Owner: Backend & Technical Lead, to add a create/edit-during-traversal test.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Row A04 cites the d3b8fa8 runs and stays [~].
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Prerequisite T06 acceptance criteria are met.

[Back to roadmap](README.md)
