# T03 — Implement schema, ownership and explicit initialization

- [x] Schema, ownership and initialization verified at d3b8fa8 (LOC-44). Checklist item 4 was open only because prerequisite T02 criterion 1 was open; that criterion is now proven in CI (LOC-98, run [53281627268](https://github.com/CristianScaueru/PaperClip/actions/runs/53281627268) at `e1ec5fb`). Re-cited at 0932e65 (LOC-113): CI run [53291588630](https://github.com/CristianScaueru/PaperClip/actions/runs/53291588630/job/165037031808), job "API, acceptance and client tests", success.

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

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Revision d3b8fa8. Command: `PYTHONPATH=<pinned waitress 3.0.2> python3 -m unittest discover -s tests -v` (full command and counts in T02 item 1). Named tests, all OK: `test_T03_fresh_init_creates_usable_store_and_restart_preserves_identity`, `test_T03_initialization_refuses_nonempty_directory_and_preserves_files`, `test_T03_missing_marker_or_database_fails_without_creating_replacement`, `test_startup_safety_and_schema`, `test_T03_second_owner_refused_and_first_remains_usable`, `test_T03_effective_pragmas_are_verified_on_each_connection`, `test_T03_failed_initialization_rolls_back_and_writes_no_marker`. Fixtures are disposable temp directories via the fixture guard. Result: PASS.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered: second-owner refusal while the first owner stays usable; failed initialization rolls back with no marker; missing marker or database creates no replacement; incompatible schema is refused; effective pragmas checked on each connection. Caveat kept from the acceptance note: schema v1 has no migration path, so migration-failure coverage does not exist yet.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows H07, H08 and A09, and the ownership/migrations contract row, cite the d3b8fa8 runs.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. **Checked (LOC-98):** the contract review was done under LOC-44. Prerequisite T02 is complete: its criterion 1 (fresh-checkout install) is checked with CI run [53281627268](https://github.com/CristianScaueru/PaperClip/actions/runs/53281627268) at `e1ec5fb`, job `API, acceptance and client tests`.

[Back to roadmap](README.md)
