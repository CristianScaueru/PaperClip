# T20 — Automate checks and candidate release evidence

- [ ] Planned; not started.

## Goal

Make regression checks and reproducible candidate images a release prerequisite.

## Sources and principles

- [Source definition](../README.md#remaining-decisions-and-implementation-gates)
- [Source definition](../self-hosting.md#measurable-acceptance-scenarios)

Principles: [EP-11](../engineering-principles.md#ep-11), [EP-13](../engineering-principles.md#ep-13). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T18](T18-docker.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`.github/workflows/ (proposed), tests/acceptance/, docs/release-checklist.md`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Use the T01-selected CI/release platform and registry; do not assume release credentials or public publishing authorization.
2. Run locked install, format/type/build checks, validation/storage/API/browser suites and Markdown links/traceability/dependency checks on changes.
3. Build candidate image and run container checks against its immutable digest. Record runtimes, architecture, source revision and test fixtures.
4. Separate fast checks from destructive disposable-volume fault suites; make all required outcomes visible and block release on missing/failed results.
5. Archive timing/concurrency outputs and sanitized logs; prepare promotion only after T21 evidence and license/support decisions are complete.

## Data, API and UI contract

CI may prepare candidate artifacts but a green subset is not release approval. No real operator data for tests; secret values never appear in logs.

## Edge cases and failure handling

Unavailable platform or unsupported architecture is an explicit failed/missing gate, not a silently skipped pass. Flaky mandatory tests require diagnosis.

## Acceptance criteria and tests

- [ ] A deliberately failing contract check blocks candidate qualification; documentation links and dependency cycles are checked.
- [ ] Re-running on clean checkout produces an attributable candidate digest and reproducible check commands.
- [ ] Artifacts contain source/digest/versions/fixtures and outcomes; release promotion waits for full T21 evidence.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
