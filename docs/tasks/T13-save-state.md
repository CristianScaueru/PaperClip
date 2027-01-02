# T13 — Implement explicit save and uncertain-outcome state machine

- [x] Implemented and browser-verified (LOC-11). Tests: `web/tests/save.spec.ts` (17) plus the existing `app.spec.ts` lost-create and delayed-save cases (`app.spec.ts` has 6 tests). API-side create/replay behaviour is T08's evidence.

## Goal

Make saved feedback truthful while preserving edits during requests.

## Sources and principles

- [Source definition](../writing-notes.md#content-and-state-model)
- [Source definition](../writing-notes.md#save-and-retry-contract)
- [Source definition](../integrations.md#concurrency-and-retries)

Principles: [EP-04](../engineering-principles.md#ep-04), [EP-06](../engineering-principles.md#ep-06), [EP-10](../engineering-principles.md#ep-10). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T12](T12-editor-preview.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`web/editor/save-state/, web/api/mutations/, tests/browser/save/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Model buffer, acknowledged baseline/tag, immutable in-flight snapshot/key and independent unknown/conflict state; expose every defined textual save state.
2. Wire visible Save and Ctrl/Cmd+S (prevent browser save); unchanged saved note needs no write; no timer, blur, preview or navigation autosave.
3. Serialize writes per editor and suppress repeated clicks/shortcuts while pending. First successful create replaces draft route and updates collection.
4. Apply canonical server values only if no newer edit exists; otherwise advance baseline while retaining all newer title/body edits as unsaved.
5. On definite validation/storage failure keep buffer/baseline and show field errors/explicit Retry. On uncertain create retain original key/payload; replay within 24 hours then GET Location.
6. On uncertain edit GET current state and compare to submitted snapshot; equality confirms desired state only. Preserve newer typing; unresolved differences hand off to comparison. After 24 hours do not replay unknown creation: inspect collection and require explicit resolution.

## Data, API and UI contract

No automatic browser write retries or offline queue. Reverting ordinary edits to baseline clears dirty state but cannot clear unknown/conflict state.

## Edge cases and failure handling

Replayed create may now be edited/deleted; fresh GET controls current baseline. Never bind newer content to an old create key or resurrect an ID.

## Acceptance criteria and tests

- [x] Normal/blank/duplicate-title creates each save once; opening/discarding a draft creates zero rows. Evidence: `save.spec.ts` “normal, blank and duplicate-title creates each save exactly once” (POST count 1/2/3/4 and distinct URLs); “opening and discarding a draft creates zero rows and no write request” (zero POSTs; search for the draft title returns nothing).
- [x] Submit A then type B: server A, browser B unsaved; later explicit Save persists B. Repeat-click tests observe one outstanding operation. Evidence: `app.spec.ts` “typing during a delayed save preserves newer draft” (server A, browser B, later Save persists B); `save.spec.ts` “repeated clicks and Ctrl+S while a save is pending” (one POST, Save disabled while pending).
- [x] Drop create/update responses and restart; one create, correct reconciliation and no false Saved; exact limits and full-disk failures preserve text. Evidence: `app.spec.ts` “lost create response replays one immutable operation” (one create, no false Saved); `save.spec.ts` “lost update response reconciles by GET without a second write” (one PUT, GET compare, newer typing kept); “restarting the browser after a lost update…” (reload shows committed server text, no stale Saved); exact limits (“title limit is 200 code points…”, “content limit is 1 MiB…”); full disk (“a full-disk refusal is a definite failure…”, 507 → Save failed, text kept, Retry saves). Server process restart during a write is covered by T17/T21 and is not verifiable in this browser run.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Command: `cd web && npm run build && npx playwright test tests/save.spec.ts tests/app.spec.ts` on a server started from `web/dist`. Observed on the LOC-11 revision: save.spec 23 passed, app.spec 6 passed. Re-measured on main at `6863b9d`: `save.spec.ts` has 17 tests and `app.spec.ts` has 6 (`npx playwright test --list`). CI run [53292510768](https://github.com/CristianScaueru/PaperClip/actions/runs/53292510768/job/165039933464), job “Web build and browser tests”, passed all 79 tests in the suite, including these 17 and 6.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered (CI run 53292510768 at `6863b9d`, passed): `app.spec.ts` “lost create response replays one immutable operation” and “typing during a delayed save preserves newer draft”; `save.spec.ts` “lost update response reconciles by GET without a second write and keeps newer typing”, “a full-disk refusal is a definite failure…” (507), and “repeated clicks and Ctrl+S while a save is pending produce one outstanding operation”.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows S2, S3, S4 and S10 in `traceability.md` name T13 as an owner and cite the tests above; the rows were checked, and only E7 was changed in this pull request.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Reviewed at `6863b9d`: T13 changes no API contract, and prerequisite T12 is ticked with the evidence above.

[Back to roadmap](README.md)
