# T11 — Build API adapter and accessible navigation shell

- [x] Implemented and browser-verified (LOC-11). Evidence below; every acceptance line is checked against a named test in `web/tests/shell.spec.ts` or a source line.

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

- [x] Empty collection offers New note; failed collection offers Retry, never “No notes yet”. Evidence: `shell.spec.ts` “empty collection offers New note…” (Create note control, focus moves to Title) and “failed collection shows a recoverable error…” (502 HTML → “Notes unavailable”, Retry reloads).
- [x] Direct stable URL works independently; Back/Forward preserve context; obsolete responses cannot replace current selection. Evidence: `shell.spec.ts` “direct stable note URL…”, “Back and Forward restore the search context…” (includes a second Back), “an obsolete note response…” (delayed first response). Folder and unfiled list URLs are query-parameter routes on `/` (`/?folder=<id>`, `/?list=unfiled`, `/?q=<text>`) because the API serves the SPA only at `/` and `/notes/<id>`; stable-URL tests cover the note route and “unknown folder URL offers All notes”. The list is reloaded on Back; scroll offset is not restored.
- [x] Keyboard traversal, labeled controls, focus placement and status/error announcements work without color-only cues. Evidence: `shell.spec.ts` “keyboard activation opens a note card…” (Enter on a card focuses Title), “missing note shows a return path…” (error alert receives focus), role=status on the list count and note loading, role=alert on errors, `aria-current` on the selected card (text/attribute, not colour only).

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Command: `cd web && npm run build && npx playwright test tests/shell.spec.ts` against `python -m api serve --assets web/dist` on a fresh `python -m api init` store. Observed on the LOC-11 revision: 11 passed. Re-measured on main at `6863b9d`: `shell.spec.ts` has 11 tests (`npx playwright test --list`). CI run [53292510768](https://github.com/CristianScaueru/PaperClip/actions/runs/53292510768/job/165039933464), job “Web build and browser tests”, ran `npx playwright test` at `6863b9d` and passed all 79 tests in the suite, including these 11.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered: 502/503 non-JSON responses, cross-origin API link refusal (no external request is made), obsolete response races, missing and unknown-folder routes, failed refresh that must keep the open editor.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows C1, C6, O01, O08, O09 and the keyboard/labels contract row cite the tests above.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. No API contract changed. The query-parameter list URLs are recorded above as a deliberate choice; path routes for those views would need an API server change (owner: Backend).

[Back to roadmap](README.md)
