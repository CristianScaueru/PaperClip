# Defect status on head 11e96f5

Successor to [`defects-56b9120.md`](defects-56b9120.md). That file keeps the original description of each defect; this one records only the state on `11e96f5` and what was run to establish it. Head: `11e96f5`, as in [`scenario-results-11e96f5.md`](scenario-results-11e96f5.md).

| ID | Summary | State on 11e96f5 | Evidence | Owner to close or record |
| --- | --- | --- | --- | --- |
| D1 | Bare `serve` bound `0.0.0.0` by default (important) | **CLOSED** | `api/__main__.py:39` now defaults `--host` to `127.0.0.1` with a comment explaining the opt-in. Live run with no `--host`: `ss -ltn` shows `LISTEN 127.0.0.1:18286` only. Compose and Portainer publish `127.0.0.1:8080`. | Closed by LOC-38 (per the LOC-38 check). |
| D2 | H10 row text says the strict T17 test fails; the test does not fail in the runs on the candidate | **OPEN (reconcile after LOC-20)** | In the full `tests/` run on `11e96f5` (94 tests, OK) the strict test `test_T17_new_writes_during_shutdown_receive_503_not_connection_refused` passed. It passed 5 of 5 in the earlier run on `56b9120`. CI job `t17-strict-shutdown` is `continue-on-error` and is still allowed to fail. H10 row deliberately not edited by this pass. | LOC-20, which must reconcile the H10 matrix text with the test. |
| D3 | Portainer stack has the placeholder digest (release gate G10) | **OPEN (blocks release)** | `deploy/portainer/paperclip-stack.yml:19` still reads `@sha256:REPLACE_WITH_QUALIFIED_DIGEST`. `tests/deployment/check_stack.py` still accepts the placeholder and refuses a release build with it. | Release workflow (DevOps), per the release gate. |
| D4 | Shutdown could print a worker traceback | **NOT REPRODUCED on 11e96f5** | `test_T17_shutdown_is_clean_without_worker_tracebacks` passes in the 94-test run. `grep -c Traceback` on that run's full log: 0. The process lifecycle log: 0. Idle-connection SIGTERM probe: no traceback in the server log. The T17 row owns the decision to close it. | T17 (LOC-20). Not marked closed here. |
| D5 | Test fixture cleanup could delete outside its directory (LOC-13) | **PRESENT AND PASSING** | `tests/fixture_guard.py` is in the tree; `tests/test_fixture_guard.py` runs in the 94-test run and passes. Cleanup in `tests/test_task_acceptance.py` goes through the guard (`:828`). | Already recorded by LOC-13. No change here. |
| D6 | Scope review of implementation decisions against first-version exclusions (LOC-13) | **RECORDED** | `docs/decisions/0002-scope-review.md` exists, dated 2027-01-01, and states it closes D6. Its links are checked by `tests/docs/check_links.py` on `11e96f5` (599 links ok). | Already recorded. No change here. |

## Environment notes (not defects)

Browser launch failures, missing pip and the port 8080 conflict from the earlier candidate are runner limits and are not repeated here. On `11e96f5` the local port conflict was avoided by using ports 18280 to 18295 for every host-process run.
