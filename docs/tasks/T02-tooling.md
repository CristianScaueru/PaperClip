# T02 — Establish module boundaries and reproducible tooling

- [~] Module split, separate web build and fixture guard verified at d3b8fa8 (LOC-44). Criterion 1 (fresh-checkout install) is not run on this runner; see below.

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

- [ ] A fresh checkout installs locked dependencies and runs documented checks without undocumented global packages. **Open (LOC-44, d3b8fa8):** not run. This runner has no pip, ensurepip or venv, so `python3 -m pip install -r requirements.txt` (pins `waitress==3.0.2`) cannot run here. Without waitress on the path the full suite shows 8 failures (`ModuleNotFoundError: No module named 'waitress'`: 4 in `test_api.ProcessLogTests`, 4 in `T17Shutdown`). With the pinned wheel supplied on PYTHONPATH, all 94 pass. The web install is locked and works: `npm ci` from `web/package-lock.json` exits 0. No document records a command for the full suite; `docs/api/README.md:188` documents only `python -m unittest tests.test_integration_client`. Owner: Backend & Technical Lead, to run the install on a host with pip, record the result here, and document the full-suite command.
- [x] API and web build separately; a web consumer can use only HTTP responses. Evidence: in a fresh checkout of d3b8fa8, `cd web && npm ci` exits 0 and `npm run build` exits 0 (`✓ built in 218ms`). `grep` of `web/src` for imports from the API package returns 0 matches. The API has no build step: its suite (94 tests, OK) ran before `web/dist` existed in the checkout, and `tests/` never reads `web/dist`. `web/dist` is only the optional `--assets` default (`api/__main__.py:24`).
- [x] Test cleanup refuses operator-volume paths and records reproducible fixtures. Evidence: `tests/fixture_guard.py` (refuses operator volume and source tree), `tests/test_fixture_guard.py` (7 tests), `tests/test_task_acceptance.py:828` (`remove_tree` via `addCleanup`), `tests/FIXTURES.md:15`.

QA (LOC-19, branch head 3a7eeb6): criterion 3 is ticked. The guard `tests/fixture_guard.py` refuses operator-volume and source-tree paths (`tests/test_fixture_guard.py`, 7 of 7 pass), `T17Shutdown` cleans up through `remove_tree` (`tests/test_task_acceptance.py:828`), and `tests/FIXTURES.md` is updated. Criteria 1 and 2 (fresh-checkout install, separate API and web builds) were not verified in this pass and stay open. The completion checklist stays open.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. **Open (LOC-44):** criterion 1 has no recorded run. Criteria 2 and 3 are recorded in their lines above. Revision d3b8fa8. Command for the suite: `PYTHONPATH=<pinned waitress 3.0.2> python3 -m unittest discover -s tests -v` in a fresh worktree of d3b8fa8. Observed: 94 tests, OK (test_api 19, test_fixture_guard 7, test_integration_client 14, test_task_acceptance 54). Owner for criterion 1: Backend & Technical Lead.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered: `tests/test_fixture_guard.py` (7 tests, OK at d3b8fa8) refuses operator-volume and source-tree paths, which is the failure path this tooling touches. The tooling has no concurrency path of its own.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. `grep -c '\[T02\]' docs/tasks/traceability.md` returns 0, so no row needs change. All Markdown links in the task files and traceability resolve at d3b8fa8.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Prerequisite T01 acceptance criteria are met. Gaps are recorded above.

[Back to roadmap](README.md)
