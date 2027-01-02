# Release evidence for candidate 56b9120

Prepared by QA for LOC-14 (T21) on the head of PR #4 (`feat/notes-app-complete`, `56b9120`, from LOC-19). This directory holds per-scenario results, restart and kill measurements, budgets and numbered defects. Verdict vocabulary and rules are defined in `scenario-results-56b9120.md`.

## Files

- `scenario-results-56b9120.md`: every row of [traceability](../tasks/traceability.md) and the additional contract checks, each with a verdict, observed result and command.
- `restart-and-kill-56b9120.md`: G9 counts, measured budgets, the G10/G11 manual steps and environment failures.
- `defects-56b9120.md`: numbered defects (D1-D3) with the row, command, observed output and owning specialty.

## Current head: 11e96f5

The successor records for `11e96f5` (the head of the merged work, PRs #5 to #10) are `scenario-results-11e96f5.md` and `defects-11e96f5.md`. The `56b9120` files above remain as the record of the earlier candidate. Both `traceability.md` and these files state where each verdict was run, locally or in a named CI job.

## Environment

- Source: fresh clone of `56b9120` (detached), then `npm ci` from `web/package-lock.json`.
- Runner: Linux 6.8 (PVE), Python 3.11.2, Node v24.24.0. No Docker, no sudo, no system Chromium libraries.
- Waitress: `waitress==3.0.2` fetched from PyPI (`waitress-3.0.2-py3-none-any.whl`), SHA-256 `c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e` (matches the PyPI-published digest; `requirements.txt` pins only the version), unpacked to a scratch directory and put on `PYTHONPATH`. No venv was possible (no `ensurepip`).

## Results

| Check | Command | Result |
| --- | --- | --- |
| Compile API and tests | `python3 -m compileall -q api tests` | exit 0 |
| CI `api` job: API unit tests | `python3 -m unittest tests.test_api -v` | 17 of 17 OK |
| CI `api` job: production path lifecycle | `bash tests/container/process_lifecycle.sh python3` | 17 of 17 checks passed |
| CI `repository-checks`: links | `python3 tests/docs/check_links.py` | 533 relative links and anchors ok |
| CI `repository-checks`: stack template | `python3 tests/deployment/check_stack.py` | ok (placeholder allowed) |
| All Python test modules | `python3 -m unittest tests.test_api tests.test_task_acceptance tests.test_integration_client tests.test_fixture_guard -v` | 92 of 92 OK |
| Cited test names in matrix | cross-check against the run log | 42 of 42 present and passing |
| Documented client example | `python3 examples/python_client/smoke.py http://127.0.0.1:8081/api/` | exit 0, cleaned up its own data |
| Web type-check and build | `npm ci` then `npm run build` (runs `tsc --noEmit && vite build`) | both exit 0 |
| Browser suite | `npx playwright test` | NOT RUN: 76 of 76 failed at browser launch (environment, see E1) |
| G9 restart and kill | `g9.py` (10 cycles, 100 notes), `g9b.py` (20 kills) | see `restart-and-kill-56b9120.md` |

## T02 acceptance criteria (left open; not ticked in this pass)

1. Fresh checkout installs locked dependencies and runs documented checks without undocumented global packages. **Partly proven.** `npm ci` from the lockfile succeeded on the fresh clone. The Python side could not run the documented `python -m pip install -r requirements.txt` on this runner; the same pinned version was installed by a hash-checked wheel instead. Not verified as written.
2. API and web build separately; a web consumer can use only HTTP responses. **Proven.** `npm run build` ran on the fresh clone with no API process running (exit 0). The API has no build step; `compileall` passed. The web build imports nothing from `api/`.

## Not verifiable here (manual steps)

- Browser rows C1-C6, E1-E7, S1-S7, S9, S10, O01-O14, A11 and the web halves of A10 and H09: `cd web && npx playwright install --with-deps chromium && npx playwright test` on a host with sudo or the Chromium libraries. CI job `web-and-browser` is the intended verifier. GitHub access was unavailable here, so I could not read the CI result for `56b9120` and did not cite it.
- Three container replacements (H03, G9), G10, G11, H01, H11 and the container parts of H07, H08, H09, S8, O15: need Docker and Portainer. Steps are in `restart-and-kill-56b9120.md`. CI job `container` covers one replacement with one note and the image checks.
- Preview at 10 KiB (≤300 ms): needs the browser.
- Screen-reader checks (T21 step 5): manual.
- Capacity baseline (1,000 notes, five clients): not measured.

## Open gates

- H10 and the T17 rows (including the shutdown part of H02): waiting on LOC-20/LOC-17. Matrix text and the test run disagree (D2).
- G10: blocked on the qualified digest (D3).
- D1: bare-serve loopback default, for the API owner.

Once LOC-17 lands: re-run the suite on the final head, fill in the T17 rows and confirm the evidence above still holds.
