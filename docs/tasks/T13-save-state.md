# T13 — Implement explicit save and uncertain-outcome state machine

- [ ] Planned; not started.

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

- [ ] Normal/blank/duplicate-title creates each save once; opening/discarding a draft creates zero rows.
- [ ] Submit A then type B: server A, browser B unsaved; later explicit Save persists B. Repeat-click tests observe one outstanding operation.
- [ ] Drop create/update responses and restart; one create, correct reconciliation and no false Saved; exact limits and full-disk failures preserve text.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
