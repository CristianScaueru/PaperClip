# T10 — Implement folders, moves and literal global search

- [ ] Planned; not started.

## Goal

Complete shared organization resources without privileged web-only behavior.

## Sources and principles

- [Source definition](../integrations.md#folder-and-search-boundary)
- [Source definition](../organizing-notes.md#flow-4--organize-notes-in-flat-folders)
- [Source definition](../organizing-notes.md#flow-5--search-and-open-notes)

Principles: [EP-03](../engineering-principles.md#ep-03), [EP-04](../engineering-principles.md#ep-04), [EP-05](../engineering-principles.md#ep-05), [EP-06](../engineering-principles.md#ep-06). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T09](T09-conditional-writes.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/folders/, api/search/, tests/contracts/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Implement folder discovery and CRUD with exact name bodies, strong ETags and note-creation-equivalent keyed POST replay in a separate scope.
2. Enforce case-folded unique/reserved names and atomic empty-only deletion; nonempty or duplicate returns 409. Handle create/move racing folder deletion transactionally.
3. Implement note move relation with exact folderId body; require note tag, validate target, preserve title/content and advance note revision/updatedAt.
4. Implement member lists, Unfiled and global title/body literal search after trim and Unicode folding. Blank search yields All notes; normal UI scope always all.
5. Order folders by folded name/id and UI note/search by updatedAt DESC/id ASC. Include query/filter/order in cursors and reject mismatches.
6. Return each match once, plain-text body excerpt where available and self links. Define deduplication/refresh behavior for mutable non-snapshot lists.

## Data, API and UI contract

Missing folder/target is 404, never implicit creation. No nesting/tags/multiple memberships. Search only committed text and no regex/wildcard syntax.

## Edge cases and failure handling

Renames/moves can cause repeats/omissions across mutable pages; clients deduplicate and refresh. Folder labels never become filesystem paths.

## Acceptance criteria and tests

- [x] QA-verified: API side `test_T10_link_following_flow_create_find_move_remove`. Web side: CI browser test `folder creation, moving and literal Unicode search` (web/tests/app.spec.ts:110) passes in CI; local browser run not performed.
- [x] QA-verified: `test_T10_stale_moves_and_edits_rejected_and_missing_target_changes_nothing`; `test_T10_folder_key_replay_survives_restart_and_is_scoped_separately_from_notes`; existing nonempty-folder 409 test. Caveat: stale-tag rejection is sequential, not concurrent.
- [x] QA-verified: `test_T10_search_blank_duplicate_internal_spaces_and_cursor_context`; `test_T05_folder_name_casefold_conflict_and_literal_spaces_and_punctuation`; existing `test_folders_moves_search_and_membership_preservation`.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
