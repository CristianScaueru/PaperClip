# T15 — Build folder, search and deletion interactions

- [x] Implemented and browser-verified (LOC-11). Tests: `web/tests/organization.spec.ts` (22), `web/tests/o5-failed-reload.spec.ts` (1, added by LOC-84), plus `shell.spec.ts` and `conflicts.spec.ts` for the shared list, search-error and delete-confirmation paths.

## Goal

Complete everyday organization through the same conditional API.

## Sources and principles

- [Source definition](../organizing-notes.md#flow-4--organize-notes-in-flat-folders)
- [Source definition](../organizing-notes.md#flow-5--search-and-open-notes)
- [Source definition](../organizing-notes.md#flow-6--delete-a-note-with-explicit-confirmation)

Principles: [EP-05](../engineering-principles.md#ep-05), [EP-06](../engineering-principles.md#ep-06), [EP-10](../engineering-principles.md#ep-10). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T14](T14-conflicts-navigation.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`web/folders/, web/search/, web/notes/delete/, tests/browser/organization/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Build folder create/rename/empty-remove forms with inline validation, explicit confirmations and retained keyed creation snapshots. Folder-created notes inherit its ID; All notes/Unfiled drafts have null membership.
2. Confirm moves, serialize with editor writes, use current note tag and preserve unsaved title/body. Keep note open, update location only on confirmed success and refresh affected collections.
3. Build global submit-on-Enter/Search, plain-text excerpts, literal query behavior and clear-search. Preserve query/position; ignore obsolete search responses and refresh after mutations.
4. Build accessible Delete dialog identifying title/folder/ID when needed; warn of permanence, broken links and unsaved loss; initial focus Cancel, Escape cancels.
5. Only Delete permanently submits conditional DELETE; suppress duplicate submission. On success invalidate lists and return to origin or All notes while keeping folder intact.
6. Reconcile uncertain folder/move/delete results by appropriate replay/read before another mutation. A still-present note after ambiguous delete requires renewed confirmation; never retry it automatically.

## Data, API and UI contract

No nested folders, bulk delete, trash or automatic broken-link repair. In-flight save must resolve before a deletion uses a current revision; stale mutations still fail.

## Edge cases and failure handling

Search errors retain query and offer Retry, not zero matches. Missing result shows missing-note navigation. Deleting target leaves referencing source unchanged.

## Acceptance criteria and tests

- [ ] Not all 15 organization scenarios are verified here: O01–O14 pass through the browser and the API, including preserved unsaved text during cancelled deletion; **O15 is NOT VERIFIABLE HERE**, so this box stays open. Evidence: O01–O14 pass through the browser and the API (`organization.spec.ts` O01–O13 and A11; `shell.spec.ts` empty and failed lists; `conflicts.spec.ts` O14 stale reader). Cancelled deletion keeps unsaved text (O10). **O15 is not verifiable here**: persistence across replacing the container on the same named volume needs Docker and the T18/T21 release run. Manual step: deploy the stack, create a folder, a note in it and a second note, move one, delete the other, replace the container on the same volume, then confirm the folder, membership and deletion in the browser.
- [x] Initial Enter/Escape never deletes; stale deletion cannot remove newer content; ambiguous deletion checks current state and reconfirms. Evidence: `organization.spec.ts` O10 (Escape and Enter on the initial Cancel focus leave the note and its text); O13 “a stale delete is refused with 412…” (newer content survives); O13 ambiguous delete tests (not-committed delete asks for reconfirmation with one attempt; committed-but-lost delete is confirmed by reading with no second DELETE).
- [x] Move preserves source/URL, increments revision and modification time; fresh lists reflect membership, search and deletion exactly. Evidence: `organization.spec.ts` O04 (URL unchanged; ETag and updatedAt change; id unchanged; list membership in Unfiled and All notes) and A11 (“web flow…”, membership after reload agrees with the API).

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Command: `cd web && npm run build && npx playwright test` on a server started from `web/dist` with a fresh `python -m api init` store. Observed on the LOC-11 revision: full suite 72 passed before the last three additions; the organization spec then 19 passed in isolation and repeated runs were stable. Re-measured on main at `6863b9d`: `organization.spec.ts` has 22 tests and the full suite has 79 tests in 7 files (`npx playwright test --list`). CI run [53292510768](https://github.com/CristianScaueru/PaperClip/actions/runs/53292510768/job/165039933464), job “Web build and browser tests”, ran `npx playwright test` and passed 79 of 79.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered (CI run 53292510768 at `6863b9d`, passed): O13 “a stale delete is refused with 412…” (newer content survives), the O13 ambiguous-delete tests (a lost committed delete is confirmed by reading, with no second DELETE), O10 (Cancel and Escape keep the note and its edits), and O5 in `o5-failed-reload.spec.ts` (a failed reload after a delete never lists the deleted note).
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows O01–O14 and A11 in `traceability.md` cite these tests; row O15 stays Pending, matching the unticked box above.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Reviewed at `6863b9d`: T15 changes no API contract; folder, move and delete use the conditional API from T09 unchanged; prerequisite T14 is ticked with the evidence above.

[Back to roadmap](README.md)
