# T15 — Build folder, search and deletion interactions

- [ ] Planned; not started.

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

- [ ] All 15 organization scenarios in traceability pass through browser and API, including preserved unsaved text during cancelled deletion.
- [ ] Initial Enter/Escape never deletes; stale deletion cannot remove newer content; ambiguous deletion checks current state and reconfirms.
- [ ] Move preserves source/URL, increments revision and modification time; fresh lists reflect membership, search and deletion exactly.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
