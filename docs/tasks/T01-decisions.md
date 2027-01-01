# T01 — Resolve architecture and release decision gates

- [ ] Planned; not started.

## Goal

Record enough explicit choices to unblock implementation without changing v1 scope.

## Sources and principles

- [Source definition](../README.md#remaining-decisions-and-implementation-gates)
- [Source definition](../self-hosting.md#flow-8--deploy-and-start)

Principles: [EP-01](../engineering-principles.md#ep-01), [EP-02](../engineering-principles.md#ep-02), [EP-11](../engineering-principles.md#ep-11). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

None. All listed dependencies must pass their exit criteria.

## Proposed affected paths

`docs/decisions/, docs/support-matrix.md`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Inventory the nine flows, limits and operational budgets; record exclusions as constraints on candidate technologies.
2. Compare API language/framework options for maintainability, HTTP conditional requests, graceful shutdown and SQLite behavior. Record the selected option and reasons; do not infer a language from user identity.
3. Record the frontend choice (React/TypeScript preferred), exact runtime/dependency versions, package locking, Markdown parser/sanitizer and Unicode case-folding approach. Verify chosen libraries against the contracts before adoption.
4. Select SQLite driver, schema versioning/migration tooling and explicit initialization interface; define how first-use intent is consumed once and ordinary boots refuse missing stores.
5. Record registry, image naming, release automation, supported Docker/Portainer/runtime versions and architectures. Obtain the maintainer license decision before release; an undecided license is not permission to invent one.
6. Define capacity measurement and support policy using the proposed 2 CPU/2 GiB/1 GiB-free Linux x86-64 fixture, 1,000 notes up to 10 KiB and five clients. Treat that as a test target until measured.

## Data, API and UI contract

Decision records include status, alternatives, consequences, owner and affected tasks. Technology choices may refine proposed paths but cannot alter public behavior.

## Edge cases and failure handling

Unresolved choices block only dependent implementation/release work. Record evidence needed for decisions; do not silently select versions or capacity claims.

## Acceptance criteria and tests

- [ ] Every listed gate has a recorded selection or explicit owner/blocker; dependent work starts only after its prerequisite is resolved.
- [ ] Architecture sketch shows separate web/API, one production process serving / and /api/ on 8080, one SQLite owner and retained /data.
- [ ] Review decisions against every scope exclusion; record evaluation results without claiming production benchmarks.

QA (LOC-19, branch head 7d4d165): criteria 1 and 2 have file evidence in `docs/decisions/0001-implementation.md`. Criterion 3 has `docs/decisions/0002-scope-review.md` and `docs/support-matrix.md`, but the review table in 0002 has no row for the real-time collaboration exclusion, which its own exclusions list names. **Not ticked** until that row is added (defect D6 open on this point). Ticks held per the Lead's condition on D1, D2, D5 and D6.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
