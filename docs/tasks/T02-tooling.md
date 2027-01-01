# T02 — Establish module boundaries and reproducible tooling

- [ ] Planned; not started.

## Goal

Provide a clean development foundation with repeatable checks.

## Sources and principles

- [Source definition](../integrations.md#scope-and-boundary)
- [Source definition](../self-hosting.md#packaging-contract)

Principles: [EP-02](../engineering-principles.md#ep-02), [EP-11](../engineering-principles.md#ep-11), [EP-13](../engineering-principles.md#ep-13). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T01](T01-decisions.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/, web/, tests/, dependency lockfiles, contributor guide`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Create separate API and web modules using recorded choices; keep database access exclusively in API code.
2. Pin runtime/package versions and commit lockfiles; document install, format, type-check where supported, build and test commands.
3. Create test layers for pure validation, real disposable SQLite, HTTP contracts and browser flows with controllable clocks and delayed/dropped responses.
4. Prepare deterministic test data builders, unique temporary data directories and cleanup that cannot target retained operator data.
5. Add minimal build and test smoke checks; reject coupling web imports to API implementation types when that bypasses the JSON contract.

## Data, API and UI contract

Proposed directories are organizational recommendations. Tests must exercise real storage transactions for durability and concurrency claims.

## Edge cases and failure handling

Missing tools fail with clear instructions. Parallel tests own isolated databases; no accidental shared production /data.

## Acceptance criteria and tests

- [ ] A fresh checkout installs locked dependencies and runs documented checks without undocumented global packages.
- [ ] API and web build separately; a web consumer can use only HTTP responses.
- [ ] Test cleanup refuses operator-volume paths and records reproducible fixtures.

QA (LOC-19, branch head 7d4d165): the guard `tests/fixture_guard.py` refuses operator-volume paths (5 unit tests pass in `tests/test_fixture_guard.py`) and the manifest is `tests/FIXTURES.md`. **Not ticked**: no suite teardown calls `remove_tree`, and the manifest records the `T17Shutdown` fixture as an open item (D5 open on test cleanup). Ticks held per the Lead's condition on D1, D2, D5 and D6.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
