# T09 — Implement conditional note edits and deletion

- [ ] Planned; not started.

## Goal

Prevent stale writes and permanent deletion of newer revisions.

## Sources and principles

- [Source definition](../integrations.md#concurrency-and-retries)
- [Source definition](../organizing-notes.md#flow-6--delete-a-note-with-explicit-confirmation)

Principles: [EP-04](../engineering-principles.md#ep-04), [EP-05](../engineering-principles.md#ep-05), [EP-06](../engineering-principles.md#ep-06). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T08](T08-create-replay.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/notes/mutations/, tests/concurrency/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. PUT fully replaces title/content while preserving membership; DELETE removes only this note. Check current revision within the same write transaction.
2. Require exactly one strong If-Match: missing 428; wildcard/weak/multiple malformed tags 400; stale 412; missing resource 404.
3. Advance revision on every successful PUT even for equal text, with server updatedAt; return current representation/new ETag only after commit.
4. Return 204 empty body for successful DELETE; repeated deletion returns 404. Preserve folders and referencing note text.
5. Add GET-based reconciliation contract cases for response loss, subsequent competing writes and absent resources.

## Data, API and UI contract

No unconditional overwrite, implicit recreation, automatic merge or undo. IDs never reused. Text equality confirms desired current state, not writer identity.

## Edge cases and failure handling

Delete timeout is uncertain until GET; a present note requires explicit client resolution, not blind fresh-tag retry.

## Acceptance criteria and tests

- [ ] Two writers using one revision: one wins and the other gets 412 with no lost update; stale DELETE cannot remove winner.
- [ ] PUT changes neither folder nor stable URL; deleting last member preserves its folder and unrelated notes.
- [ ] Dropped success responses reconcile by GET; a deleted ID never accepts an update or leaks removed content.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
