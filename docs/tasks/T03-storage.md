# T03 — Implement schema, ownership and explicit initialization

- [ ] Planned; not started.

## Goal

Establish durable identity, schema compatibility and safe startup.

## Sources and principles

- [Source definition](../self-hosting.md#persistent-storage-contract)
- [Source definition](../self-hosting.md#flow-8--deploy-and-start)
- [Source definition](../integrations.md#resources-and-methods)

Principles: [EP-04](../engineering-principles.md#ep-04), [EP-07](../engineering-principles.md#ep-07). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T02](T02-tooling.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/storage/, api/migrations/, tests/storage/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Define notes, folders, monotonic revision values, server timestamps, nullable membership, scoped create replay records and internal health record. IDs are opaque, immutable and never reused.
2. Acquire exclusive application ownership in /data before serving; configure and verify WAL, synchronous=FULL and foreign-key enforcement on every relevant connection.
3. Implement the chosen explicit first-use interface with a persistent initialization marker. Ordinary startup requires marker and /data/paperclip.sqlite3; interrupted initialization fails clearly and needs documented explicit recovery.
4. Implement versioned transactional migrations; recognize newer/unsupported schemas and refuse rewriting or downgrading them.
5. Keep database and sidecars in the retained directory; close readers promptly and checkpoint without deleting active WAL files.

## Data, API and UI contract

One instance/host/database. Membership and all note metadata are transactional; names are labels, never filesystem paths.

## Edge cases and failure handling

Missing marker/database, read-only/wrong mount, failed migration and second owner must not yield an empty ready app. Initialization is not an always-on reset flag.

## Acceptance criteria and tests

- [ ] Fresh explicit initialization creates one usable store; subsequent ordinary boots preserve its identity.
- [ ] Missing either marker or database and incompatible schemas fail without creating replacement data.
- [ ] A second process fails ownership checks while the first remains usable; failed migration rolls back and effective pragmas are verified.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
