# T21 closing step: candidate `main` at 92802fe

Prepared by QA for LOC-14 (T21) after LOC-132 (PR #36, strict T17 job made blocking) and LOC-133 (PR #37, traceability and README refresh) were merged. Source revision: `origin/main` = `92802fe` (Merge pull request #41, LOC-77). Tests were run on a detached, fresh worktree of that commit. Nothing was pushed from the runner.

## Boxes on docs/tasks/T21-release-verification.md

| Box | Ticked? | Reason |
| --- | --- | --- |
| 1. Every mandatory source scenario has passing evidence against the same candidate, with budgets and repetition counts | No | G4 budgets (preview at 10 KiB, 2 CPU/2 GiB baseline with 1,000 notes and five clients) are not measured. G5 screen-reader pass is manual. Browser rows are not run on this runner. G10, G11 and the three container replacements need Docker or Portainer. See the not-verifiable list. |
| 2. Operator follows documented first use, reuse and diagnosis without guessing | No | Needs a person following the operator docs on a real host. Links are checked (`tests/docs/check_links.py` in the repository-checks job), but that does not test the steps. |
| 3. Release digest matches the tested image | No | `deploy/portainer/paperclip-stack.yml:19` still pins `ghcr.io/cristianscaueru/paperclip@sha256:REPLACE_WITH_QUALIFIED_DIGEST` on `92802fe`. This is release gate D3. |

## Commands run (fresh worktree of `92802fe`)

Waitress 3.0.2 and the OpenAPI test packages were not installed on this runner (no pip). They were fetched from PyPI as wheels, and each wheel's SHA-256 was checked against the PyPI JSON. `PAPERCLIP_REQUIRE_OPENAPI_TOOLS=1` was set, as in CI.

| Check | Command | Result |
| --- | --- | --- |
| Compile | `python3 -m compileall -q api tests` | exit 0 |
| OpenAPI (CI `api` job step) | `python3 -m unittest -v tests.test_openapi` | 23 of 23 OK |
| CI API job | `python3 tests/run_api_suite.py` | 142 tests OK, rc 0 (strict T17 test excluded by design) |
| Full discovery, zero skips | `python3 -m unittest discover -s tests -p 'test_*.py'` | 143 tests OK |
| Strict T17 (CI job `t17-strict-shutdown`) | `python3 -m unittest tests.test_task_acceptance.T17Shutdown.test_T17_new_writes_during_shutdown_receive_503_not_connection_refused` | OK, 5 of 5 runs |
| Lifecycle | `bash tests/container/process_lifecycle.sh python3` | 17 checks passed |

Earlier runs on `5802538` (strict test 10 of 10, 107-test suite) are superseded by this record.

**Dependency caveat.** Some OpenAPI dependencies were pinned by hand on this runner, because `openapi-spec-validator` 0.7.1 needs `jsonschema-path<0.4`, and the newest `referencing` (0.37.0) fails to import on Python 3.11:
- `jsonschema-path` 0.3.4, `openapi-schema-validator` 0.6.3, `pathable` 0.4.4, `referencing` 0.36.2, `jsonschema` 4.26.0 (pinned in `requirements-test.txt`), `typing_extensions` 4.16.0.

The unpinned transitive dependencies (`referencing` and `jsonschema-path`) are not pinned by `requirements-test.txt`. A fresh CI install may therefore resolve differently from this record. DevOps should pin them, or confirm that the `api` job on `92802fe` passes. Both failure modes are real: `referencing` 0.37.0 is labelled `>=3.10` on PyPI but fails at import on 3.11, and `jsonschema-path` 0.5.0 breaks the OpenAPI validator.

## CI on `92802fe`

- `ci` run 53311418985 (push to `main`): conclusion success. This is the CI workflow that includes the blocking strict T17 job and the OpenAPI, API and repository-checks jobs. The job-level results were not read individually in this record.
- `release-candidate` run 53311679624 (manual dispatch, `.github/workflows/release.yml`): conclusion success. Its outputs were not inspected. It did not change the stack file, which still carries the placeholder digest.

## Defects (state on `92802fe`)

- **D1** (bare `serve` bound `0.0.0.0`): closed. `api/__main__.py:28` defaults `--host` to `127.0.0.1`. Verified in the LOC-38 and LOC-14 runs on `8648c09` and `ebfe8ba`.
- **D2** (H10 row said FAILING while the strict test passed): resolved in favour of the code. H10 and the T17 rows are now PASS for the API part (see `traceability.md`).
- **D3** (release gate, open): placeholder digest still pinned in `deploy/portainer/paperclip-stack.yml:19`. Owner: DevOps/Backend. Box 3 stays unticked until this is fixed.

## Not verifiable here (manual steps)

- **G4 budgets:** measure start-up (<= 30 s), preview (<= 300 ms at 10 KiB), and the capacity baseline (2 CPU / 2 GiB / 1 GiB free, 1,000 notes <= 10 KiB, five clients). Preview needs a browser on the target host.
- **G5 screen-reader pass:** a person runs NVDA or VoiceOver over flows 1 to 6 on the release build.
- **G10 one-action deployment:** import the stack in Portainer CE using the published digest (after D3 is fixed). Confirm one action starts one container and both web and API are ready within 30 s.
- **G11 (each once, on a disposable volume):** read-only volume start; real full disk (507 within 5 s, readiness recovers within 10 s); three-restart limit.
- **Container replacements (three, same retained volume):** stop and replace the container three times with the 100-note fixture, then verify acknowledged fields, folder memberships and retained create keys. CI job `container` runs one replacement with one note; its result was not read here.
- **Browser rows** (CI job `web-and-browser`, and the `H09`/`H11` UI parts): the browser suite cannot launch Chromium on this runner. Results were not read from CI for `92802fe`.

## Why the ticket stays open

Boxes 1 to 3 remain unticked as above. LOC-14 is not marked done. The next action is DevOps clearing D3 and the CI dependency pinning. Then the manual steps above (G4, G5, G10, G11, container replacements) are either run by a person or recorded as not verifiable for the release.
