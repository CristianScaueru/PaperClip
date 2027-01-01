# T14 — Implement conflict review and unsaved navigation

- [ ] Planned; not started.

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

- [ ] Two-tab conflict preserves winner and local buffer; third-writer conflict during resolution is rejected again.
- [ ] Stay retains text; Discard leaves without extra write; Save and leave waits and never navigates on failure or newer unsaved typing.
- [ ] Deleted-note save cannot resurrect old identity; explicit new creation receives a distinct ID.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
