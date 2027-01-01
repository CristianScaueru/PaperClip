# T11 — Build API adapter and accessible navigation shell

- [ ] Planned; not started.

## Goal

Load current resources with clear navigation and recoverable states.

## Sources and principles

- [Source definition](../integrations.md#reacttypescript-consumption)
- [Source definition](../organizing-notes.md#scope-and-shared-rules)
- [Source definition](../organizing-notes.md#flow-5--search-and-open-notes)

Principles: [EP-02](../engineering-principles.md#ep-02), [EP-03](../engineering-principles.md#ep-03), [EP-10](../engineering-principles.md#ep-10). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T10](T10-folders-search.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`web/api/, web/routes/, web/components/, tests/browser/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Implement typed JSON adapter starting from configured discovery (default /api/), following links/methods and resolving against response URL; reject untrusted cross-origin links.
2. Validate required response fields, ignore unknown additions, inspect status/content type before parsing; use credentials omit and retain ETag separately.
3. Build All notes, Unfiled, folders and stable note routes with visible collection alongside editor; preserve originating list/query/position and browser Back/Forward.
4. Distinguish loading, successful empty, error with Retry and missing note/folder navigation; never enable a blank replacement editor on failed load.
5. Cancel or ignore obsolete read responses so earlier requests cannot overwrite current navigation; load more via cursor links and deduplicate mutable results.

## Data, API and UI contract

Lists show title, location and modified time; note source loads fresh before editing. No direct SQLite access or hidden web-only API.

## Edge cases and failure handling

Non-JSON gateway errors stay useful and do not destroy editor state. Folder not found offers All notes; missing note offers return navigation.

## Acceptance criteria and tests

- [ ] Empty collection offers New note; failed collection offers Retry, never “No notes yet”.
- [ ] Direct stable URL works independently; Back/Forward preserve context; obsolete responses cannot replace current selection.
- [ ] Keyboard traversal, labeled controls, focus placement and status/error announcements work without color-only cues.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
