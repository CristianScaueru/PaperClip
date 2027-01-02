# Defects found in candidate 56b9120

Numbered per the T21 task. Not fixed in this pass, by instruction. Each entry names the row, the command and the observed output, and the specialty that owns it.

## D1. Bare `serve` binds every interface by default (important)

- Row: H12 (and the "no public unprotected binding is the default" requirement).
- Specialty: API (CLI default) and packaging/docs.
- Command: `python3 -m api serve --data <dir> --assets web/dist --port 18280`, then `ss -ltn | grep :18280`.
- Observed: `LISTEN 0 1024 0.0.0.0:18280`. The server is reachable from the LAN with no authentication.
- Source: `api/__main__.py:46` passes `host='0.0.0.0'` to `create_server`.
- Expected: loopback by default (`127.0.0.1`), as `docs/self-hosting.md:41` and `docs/deployment.md:19` describe. The Portainer template is loopback-bound (`deploy/portainer/paperclip-stack.yml:25`), so D1 applies only to the bare command and any host-run path.
- Possible affected file in the T17 lane: `api/__main__.py` (the task owner decides whether it belongs there).

## D2. Traceability row H10 disagrees with the code on this candidate (reconcile after LOC-20)

- Row: H10 (owned by T17, so held; recorded as a discrepancy, not a failure).
- Specialty: API (T17) and QA (matrix text).
- Command: `python3 -m unittest tests.test_task_acceptance.T17Shutdown.test_T17_new_writes_during_shutdown_receive_503_not_connection_refused`, run 5 times.
- Observed: OK 5 of 5. The row text says `[~] FAILING: ... (post-SIGTERM writes refused, not 503)`.
- Expected: the row text and the run should agree. One of them is stale. This pass does not decide which; LOC-20 should reconcile the matrix text when it lands.

## D3. Portainer stack has no qualified image digest (release gate, G10)

- Row: H01 and the first-use/reuse template row; G10.
- Specialty: packaging.
- Command: `grep -n image deploy/portainer/paperclip-stack.yml`.
- Observed: `image: ghcr.io/cristianscaueru/paperclip@sha256:REPLACE_WITH_QUALIFIED_DIGEST`.
- Expected: the qualified digest from the release workflow. This is a deliberate fail-closed placeholder, so it blocks release rather than being a code bug. Listed so it is not missed.

## Not defects (environment, for the record)

Browser launch failures (E1), pip unavailable (E2) and the port 8080 conflict (E3) are described in `restart-and-kill-56b9120.md`. They are runner limits, not product behaviour.
