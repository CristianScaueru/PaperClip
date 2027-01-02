# T14 — Implement conflict review and unsaved navigation

- [x] Implemented and browser-verified (LOC-11). Tests: `web/tests/conflicts.spec.ts` (10) and `web/tests/save.spec.ts`; existing two-tab and Stay/Discard cases in `app.spec.ts`.

## Goal

Let users resolve competing changes without losing either version.

## Sources and principles

- [Source definition](../writing-notes.md#unsaved-navigation)
- [Source definition](../writing-notes.md#conflicts-across-tabs-and-integration-clients)

Principles: [EP-05](../engineering-principles.md#ep-05), [EP-06](../engineering-principles.md#ep-06), [EP-10](../engineering-principles.md#ep-10). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T13](T13-save-state.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`web/editor/conflicts/, web/navigation/, tests/browser/conflicts/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. On 412 fetch current server representation and display saved title/body beside local text; preserve local edits throughout review.
2. Offer Keep editing, confirmed Use saved version, and Review and save my version against the reviewed tag; repeated conflicts restart review.
3. For missing/deleted notes preserve local text and offer only explicit creation with a new identity; failed loads never substitute blanks.
4. Guard app navigation with Stay, Save and leave, Discard and leave for dirty, failed, unknown or conflicted states; explain discard cannot undo already committed/in-flight work.
5. Save and leave waits for confirmed save of the latest buffer; if typing continues, require its explicit save before leaving. Failure/conflict stays in editor.
6. Use browser-standard unsaved warnings where supported; document tab-close/crash limitations and manual source copying without promising draft recovery.

## Data, API and UI contract

No automatic merge or force overwrite. An untouched blank draft may leave without warning; a changed draft requires a choice.

## Edge cases and failure handling

Baseline text equality must not mask unresolved operations. Browser warning support/wording is not guaranteed.

## Acceptance criteria and tests

- [x] Two-tab conflict preserves winner and local buffer; third-writer conflict during resolution is rejected again. Evidence: `conflicts.spec.ts` “two-tab conflict…” (saved winner shown in the conflict panel, local buffer kept, Save disabled); “a third writer during review is rejected again…” (PUT with the reviewed tag returns 412, server keeps the third writer's text, local buffer kept); “Use saved version…” (confirmation required); “Keep editing…” (no write).
- [x] Stay retains text; Discard leaves without extra write; Save and leave waits and never navigates on failure or newer unsaved typing. Evidence: `conflicts.spec.ts` “Stay keeps text; Discard leaves with no extra write…” (zero POST/PUT/DELETE on Discard; server keeps the last saved text); “Save and leave never navigates after a failed save…” (507 keeps the dialog and editor); “Save and leave waits for the latest text…” (typing during the save keeps the editor open, server keeps A); `app.spec.ts` “unsaved navigation supports Stay, Discard and Save and leave”.
- [x] Deleted-note save cannot resurrect old identity; explicit new creation receives a distinct ID. Evidence: `conflicts.spec.ts` “a note deleted elsewhere is never resurrected…” (save after external delete shows Note unavailable, text kept, Save disabled; explicit creation returns a different ID; the old ID stays 404). Unsaved-change warning: “closing or reloading with unsaved text…” checks the cancelled beforeunload event for dirty and clean states; the native prompt itself is not driven by Playwright. Tab-close and crash limits are stated in the in-app leave dialog: “Your edits are only in this tab…”.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Command: `cd web && npm run build && npx playwright test tests/conflicts.spec.ts` on a server started from `web/dist`. Observed on the LOC-11 revision: 10 passed. Re-measured on main at `6863b9d`: `conflicts.spec.ts` has 10 tests (`npx playwright test --list`). CI run [53292510768](https://github.com/CristianScaueru/PaperClip/actions/runs/53292510768/job/165039933464), job “Web build and browser tests”, passed all 79 tests in the suite, including these 10.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered in `conflicts.spec.ts` (CI run 53292510768 at `6863b9d`, passed): “a third writer during review is rejected again and the local buffer survives” (412), “Save and leave never navigates after a failed save” (507 keeps the editor), “Save and leave waits for the latest text” (typing during the save), and “a note deleted elsewhere is never resurrected”.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows S5, S6, S7 and O14 in `traceability.md` name T14 as an owner and cite these tests; the rows were checked, and only E7 was changed in this pull request.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Reviewed at `6863b9d`: T14 changes no API contract and uses the T09 conditional-write contract unchanged; prerequisite T13 is ticked with the evidence above.

[Back to roadmap](README.md)
