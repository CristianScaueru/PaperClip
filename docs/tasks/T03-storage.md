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

- [x] QA-verified: `test_T03_fresh_init_creates_usable_store_and_restart_preserves_identity`; `test_T03_initialization_refuses_nonempty_directory_and_preserves_files`.
- [x] QA-verified: `test_T03_missing_marker_or_database_fails_without_creating_replacement`; existing `test_startup_safety_and_schema` (incompatible schema).
- [x] QA-verified: `test_T03_second_owner_refused_and_first_remains_usable`; `test_T03_effective_pragmas_are_verified_on_each_connection`; `test_T03_failed_initialization_rolls_back_and_writes_no_marker`. Caveat: schema v1 has no migration path yet, so only the initialization transaction rollback is exercised.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
