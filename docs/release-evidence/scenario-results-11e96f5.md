# T21 scenario results for head 11e96f5

Head: `11e96f5` (`Merge pull request #6`, the head of the remote default branch as read by `git ls-remote`; it includes PRs #5 to #10). Run on a fresh detached worktree of that commit. This is the successor to [`scenario-results-56b9120.md`](scenario-results-56b9120.md), which stays as the record of the earlier candidate. Verdict vocabulary is unchanged: **PASS**, **PASS (part) / NOT VERIFIABLE HERE (rest)**, **NOT VERIFIABLE HERE**, **WAITING ON LOC-20**, **FAIL**. Where a CI job is cited, this runner did not read its result for `11e96f5` (GitHub access was unavailable and `gh` is not installed), so CI is named as the verifier and not claimed as passing.

C, A, E, S and O rows in `traceability.md` keep their `56b9120` verdicts and are not re-annotated for this head. Their API-level test names are covered by the 94-test run above (all cited names pass); their browser parts are CI job `web-and-browser`, whose result for this head was not read here.

## Runner and commands

Python 3.11.2, Linux 6.8 (PVE). No Docker, no sudo, no browser libraries. Waitress `3.0.2`, SHA-256 `c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e`, put on `PYTHONPATH` (the same wheel as before; no pip).

| Check | Command | Result on 11e96f5 |
| --- | --- | --- |
| Whole `tests/` directory | `PYTHONPATH=<waitress> python3 -m unittest discover -s tests -p 'test_*.py' -v` | **94 tests, OK**, exit 0. Includes the strict T17 test `test_T17_new_writes_during_shutdown_receive_503_not_connection_refused`, which passed in this run. |
| Cited test names | every `test_*` name cited in `traceability.md` and `release-evidence/` cross-checked against the run log | 47 of 47 present and `ok`. (The four module names cited, `test_api`, `test_task_acceptance`, `test_integration_client`, `test_fixture_guard`, are modules, not tests.) |
| Production path lifecycle | `PYTHONPATH=<waitress> bash tests/container/process_lifecycle.sh python3` | **17 of 17 checks passed**, exit 0 |
| Compile check | `python3 -m compileall -q api tests` (as in CI `api`) | exit 0 |
| Bind address | `python3 -m api serve --data <dir> --assets <dir> --port 18286` with no `--host`, then `ss -ltn` | `LISTEN 127.0.0.1:18286` only. Loopback answers. **D1 is closed on this head.** |
| Repository links | `python3 tests/docs/check_links.py` (CI `repository-checks`) | 599 relative links and anchors ok |
| Stack template contract | `python3 tests/deployment/check_stack.py` (CI `repository-checks`) | ok; the placeholder digest is still allowed by the check and still blocks release (D3) |
| Documented client example | `python3 examples/python_client/smoke.py http://127.0.0.1:18295/api/` against a running host process | exit 0, "smoke test passed", cleaned up its own notes and folder |
| 20 forced kills during writes (H04) | `g9b.py` harness (kept outside the repository, see `restart-and-kill-56b9120.md` for method), 20 SIGKILLs at random moments during a raw POST stream | **20 of 20 kills**; `integrity_check` ok after every kill; `problems_total` 0; `api_reads_bad_total` 0; 1,513 acknowledged creates all present; 10 writes were in flight and committed without an acknowledgement, and each was whole |
| Idle and partial connections at SIGTERM (LOC-57 risk 1, see below) | raw sockets: 4 idle connections and 1 partial request line open, then SIGTERM | server exited rc 0 in 0.57 s; every idle socket got EOF; no traceback in the log |

The 10-cycle stop/start run (`g9.py` phase A, which is the T17-dependent part of H02) was **not** repeated here. H02 is held on LOC-20 and stays as it is.

## LOC-57 shutdown risks (probe status)

1. **A connection accepted just before close, with no bytes yet.** Probed in its idle form: four connections accepted with no bytes, plus one with a partial request line, then SIGTERM. The server exited in 0.57 s with rc 0, closed every idle socket, and logged no traceback. This does not reproduce the exact race of a connection accepted in the last instant before the listener closes; that timing is not controllable from a shell. Not probed further.
2. **A parsed request waiting in the dispatcher.** Not probed. Waitress only hands a request to a worker after the full body has arrived, and no route in the app is slow enough to hold the eight worker threads. Filling them needs a test-only slow route or a change to the strict test, so this was not done here. The strict T17 test is unchanged and passed in the 94-test run.

## Rows not verifiable on this runner

Every T21 item that this runner cannot run, and the evidence that stands in for it:

| Item | Why not local | Stand-in evidence |
| --- | --- | --- |
| Browser rows C1–C6, E1–E7, S1–S7, S9, S10, O01–O14, A11, web part of A10 and H09; O3/O4 (`organization.spec.ts:427`, `:447`, added in PR #10) | No Chromium libraries, no sudo | CI job `web-and-browser` (`npx playwright test`). Result on 11e96f5 not read from this runner. |
| Preview ≤300 ms at 10 KiB | Needs the browser | Not measured. Owner: `web-and-browser`, or a browser run. |
| Container rows H01, H03, H07 (read-only), H08 (container), H11, container part of H09, H05 (real full disk), G10, G11 | No Docker, no sudo for a tmpfs | CI job `container` runs `tests/container/image_checks.sh paperclip:ci` on the built image: image metadata, uninitialized volume, forced start failure (three restarts), non-root and writable volume, routes, committed state, SIGTERM drain, three replacements, read-only volume, 1 MiB tmpfs full-volume 507 and recovery. CI job `compose` covers the Compose stack and its persistence. Result on 11e96f5 not read from this runner. |
| 10 KiB/1,000-note capacity baseline; five clients | Not measured on this runner | Not measured. Stays pending. |
| Screen-reader checks (T21 step 5) | Manual | Not performed. Stays pending. |
| Health-check 10 s / 2 s / 30 s / three failures budgets (Docker HEALTHCHECK) | Needs Docker | Not measured here. The template's `HEALTHCHECK` and its budgets are checked only by the `container` job's healthy-status step. |
| Lost success response in the UI (H09 browser part) | Needs the browser | `web-and-browser` cites `app.spec.ts` "lost create response replays one immutable operation", `save.spec.ts` "lost update response reconciles by GET without a second write", `organization.spec.ts` "a delete whose response is lost after commit is confirmed by reading". |

## Per-row verdicts for the H rows and the additional contract checks

The same verdicts are written into `docs/tasks/traceability.md` under "**T21 at 11e96f5:**", except H02 and H10, which are left as they were.

| Row | Verdict | Observed on 11e96f5 | Where verified |
| --- | --- | --- | --- |
| H01 First deployment | NOT VERIFIABLE HERE | Host-process readiness within 1 s (lifecycle). Template deployment not run. | CI `container`; `compose` |
| H02 Orderly restart | WAITING ON LOC-20 | Not changed by this pass (row left as it was). | — |
| H03 Container replacement | NOT VERIFIABLE HERE | Not run. | CI `container` (three replacements) |
| H04 Forced kill | **PASS (host process)** | 20 of 20 kills; integrity ok; 0 problems; 1,513 acknowledged creates intact. Container-level kill not run. | Local |
| H05 Full disk | PASS (API) / NOT VERIFIABLE HERE (real full disk and recovery timing) | `test_T04_full_disk_returns_507_within_deadline_and_recovers` and `test_T17_storage_fault_recovers_on_next_probe_after_restore` in the 94-test run. Real tmpfs 507 and recovery are in CI `container`. | Local (API); CI `container` (rest) |
| H06 Lock contention | PASS (API) | `test_T04_lock_beyond_5s_bounded_503_at_most_three_attempts_then_recovers` in the 94-test run. | Local |
| H07 Storage missing/read-only | PASS (missing store, host process) / NOT VERIFIABLE HERE (read-only volume, container) | Lifecycle: uninitialized store refuses to start; missing database fails without recreating it. Read-only volume in CI `container`. | Local (missing); CI `container` (read-only) |
| H08 Second instance | PASS (host process) / NOT VERIFIABLE HERE (container) | Lifecycle: second instance refused by the ownership lock; first remains usable after restart. | Local; CI `container` for the container part |
| H09 Lost success response | PASS (API) / NOT VERIFIABLE HERE (browser and container) | API: `test_T09_lost_success_reconciled_by_get_and_deleted_id_inert` and create replay tests in the 94-test run. Browser: CI `web-and-browser`. | Local (API); CI (browser) |
| H10 Shutdown during save | WAITING ON LOC-20 | Not changed by this pass (row left as it was). See the defects file, D2. | — |
| H11 Retry exhaustion | NOT VERIFIABLE HERE | Not run locally. `image_checks.sh` runs the forced start failure against `restart: on-failure:3`. | CI `container` |
| H12 Known limitations / no public default binding | **PASS** (doc text and default binding) | `docs/self-hosting.md:9–11` states no built-in authentication, no backup/restore, single-instance downtime, lost-disk limit. Default bind is `127.0.0.1` (`api/__main__.py:39`; live probe listens on loopback only). Portainer template and Compose publish `127.0.0.1:8080`. D1 closed. | Local |
| Additional: exact limits (200 code points, 1 MiB, 2 MiB, duplicate keys) | PASS (API) | `test_T05_content_exact_1MiB_accepted_and_one_byte_over_rejected_without_mutation`, `test_T05_multibyte_content_exact_and_one_over_1MiB_utf8`, `test_T05_transport_body_exactly_2MiB_accepted_and_one_over_413` in the 94-test run. | Local |
| Additional: folder replay and nonempty races | PASS (named tests) | The two named T10 tests pass; nonempty-race coverage is still sequential only (T10 item 2 open). | Local |
| Additional: replay after edit or deletion | PASS (API) | Two named T08 tests pass in the 94-test run. | Local |
| Additional: keyboard, labels, announcements | NOT VERIFIABLE HERE | Browser tests named in the row. Screen-reader review is manual. | CI `web-and-browser`; manual |
| Additional: migrations, ownership lock, WAL/FULL | PASS (API) | Three named T03 tests and `test_T03_effective_pragmas_are_verified_on_each_connection` pass in the 94-test run. No migration path exists in v1. | Local |
| Additional: health and mutation budgets (Docker HEALTHCHECK 10/2/30/3; mutation 5 s/3 attempts/2 s) | NOT VERIFIABLE HERE (HEALTHCHECK); PASS (API, mutation lock-budget test) | Mutation budget covered by `test_T04_lock_beyond_5s_bounded_503_at_most_three_attempts_then_recovers`. Docker HEALTHCHECK timings need Docker. | Local (mutation); CI `container` (HEALTHCHECK) |
| Additional: single root Dockerfile, non-root, tested digest | NOT VERIFIABLE HERE | Image build and checks are in CI `container` (`docker build --build-arg PAPERCLIP_REVISION=${{ github.sha }}`). Digest not promoted. | CI `container` |
| Additional: CE template, named volume, loopback default | NOT VERIFIABLE HERE (blocked by G10) | `check_stack.py` ok; loopback in `deploy/portainer/paperclip-stack.yml:25`; placeholder digest at line 19 still blocks release. | Local (template contract); blocked (G10) |
| Additional: decisions, licence, pins, capacity | PARTIAL | Decision docs exist (`docs/decisions/0001`, `0002`). Registry publish, licence decision and measured capacity remain pending. | Local (docs) |

## Release readiness

**Not ready to qualify.** The evidence that is still missing is: the CI result for `11e96f5` for jobs `web-and-browser`, `container` and `compose`; the qualified image digest (G10); the T17 and H10 rows (LOC-20); measured capacity; and the manual screen-reader review. Everything the local runner can execute passes on `11e96f5`.
