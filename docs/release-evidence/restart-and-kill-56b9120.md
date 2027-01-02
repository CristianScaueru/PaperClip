# G9 restart and kill results, and measured budgets (candidate 56b9120)

Host-process runs on this runner (Linux 6.8 PVE, Python 3.11.2, Waitress 3.0.2). No Docker here, so container-level counts are listed as not verifiable. Scratch data directories were created fresh per run; no operator data was touched.

## G9 counts (H02, H04, O15 and the restart part of A09)

| Requirement (stated count) | Achieved here | Verdict | Evidence |
| --- | --- | --- | --- |
| 100 uniquely identified notes saved | 100 created (one of them under a retained Idempotency-Key); 1 deleted, 99 live; 9 moved into a folder | PASS | G9 phase A, `g9-A-results.json` |
| Ten stop/start cycles on the same data directory | 10 of 10 (each SIGTERM: rc 0, shutdown 0.57 s; ready on restart ≤0.10 s) | PASS (host process) | G9 phase A |
| Every acknowledged title, body, identifier, folder membership survives each cycle | 99 of 99 live notes checked through `GET /api/v1/notes/{id}` every cycle; 0 mismatches, 0 missing; all present in the paged list | PASS (host process) | G9 phase A, cycles 1-10 |
| Deletion stays deleted | deleted note returned 404 on every cycle | PASS | G9 phase A |
| Retained create key returns the original note, no new row | 10 of 10 replays returned the original id; row count unchanged | PASS | G9 phase A |
| SQLite integrity_check after each cycle | `ok` 10 of 10 (read-only connection while the server is stopped) | PASS | G9 phase A |
| Twenty forced kills during a mutation | 20 of 20 SIGKILLs sent during an active write stream (sampled in-flight at each kill) | PASS (host process) | G9 phase B |
| Integrity and whole-or-absent after each kill | `integrity_check` ok 20 of 20; 0 problems; 3,444 acknowledged creates all present with exact content; 5 rows committed but unacknowledged (response lost) were all whole; API readback of every acknowledged note: 0 bad | PASS (host process) | G9 phase B |
| Three stopped-container replacements, same volume and digest | not run: no Docker. CI `container` job does one replacement with one note (`tests/container/image_checks.sh`) | NOT VERIFIABLE HERE | manual step below |
| Folder membership and deletions across a replacement (O15) | host-process restarts: PASS (above). Container replacement: not run | NOT VERIFIABLE HERE (container part) | manual step below |

Harness note: a first phase B run reported 16 "problems". They were a bug in the harness, which counted uncertain rows from earlier kills against each new kill's one-write allowance. The check was corrected to track uncertain rows across kills and the run was repeated from a fresh directory; the reported numbers come only from the corrected run. No product defect was involved.

Harness: `g9.py` (phase A) and `g9b.py` (phase B), kept outside the repository for this documentation-only commit. Commands: `python3 g9.py <checkout> <scratch> 18091 A` and `python3 g9b.py <checkout> <scratch> 18092 20`, with `PYTHONPATH` set to the Waitress wheel. They use the bundled `examples/python_client` for reads and raw HTTP for the kill-phase writer, so the client's own retries do not hide what was acknowledged.

## Budgets (T21 step 4)

| Budget | Measured | Verdict | Notes |
| --- | --- | --- | --- |
| Preview ≤300 ms at 10 KiB | not measured | NOT VERIFIABLE HERE | Preview is client-side and needs the browser suite, which cannot launch Chromium here. Manual: open a 10 KiB note in Chromium and time the preview update. |
| Readiness ≤30 s after process start | 0.05 s first start; ≤0.11 s on every restart (G9) | PASS (host process) | Container readiness is asserted in CI `container` job (`HTTP readiness after Ns (limit 30s)`) |
| Shutdown ≤20 s | 0.57 s max over 10 stops of a 99-note store; 1 s in `process_lifecycle.sh` | WAITING ON LOC-20 | Measured pre-decision; the final verdict depends on T17 |
| Mutation ≤5 s, at most three attempts, 2 s busy budget | create latency over 3,444 unloaded writes: p50 3.9 ms, p95 5.6 ms, max 10.2 ms. Contention: `test_T04_lock_beyond_5s_bounded_503_at_most_three_attempts_then_recovers` PASS | PASS (host process) | Loaded and five-client capacity not measured (T21 step 1) |
| Health recovery ≤10 s | `test_T17_storage_fault_recovers_on_next_probe_after_restore` and probe-expiry tests PASS | PASS (API); real-disk timing NOT VERIFIABLE HERE | Needs a real full volume |
| Failure restarts ≤3 | stack file sets `restart: on-failure:3` | NOT VERIFIABLE HERE | Needs Docker/Portainer |

Capacity baseline (2 CPU / 2 GiB / 1,000 notes ≤10 KiB / five clients) was not measured in this pass. No capacity claim is made.

## Not verifiable here: G10 and G11 (manual steps for the user)

**G10, one-action deployment.** Blocked on the qualified image digest. `deploy/portainer/paperclip-stack.yml` still pins `ghcr.io/cristianscaueru/paperclip@sha256:REPLACE_WITH_QUALIFIED_DIGEST`, so the stack fails closed by design.
1. Build and publish the image from the candidate (`docker build --build-arg PAPERCLIP_REVISION=<sha> -t paperclip:<tag> .`).
2. Run `bash tests/container/image_checks.sh paperclip:<tag>` on that image.
3. Record the pushed digest in the stack file in place of `REPLACE_WITH_QUALIFIED_DIGEST`.
4. In Portainer CE, import the stack, create `paperclip-data` as the first-use initialization (`docker run --rm -v paperclip-data:/data <image> python -m api init`), deploy, and confirm `http://127.0.0.1:8080` saves and reads back a note.

**G11, read-only volume, real full disk, three-restart limit.** Each once, on a disposable volume, never the operator's `paperclip-data`:
1. Read-only: create a volume, initialize it, then `chmod`/mount read-only; start the stack; expect readiness to fail and the log to name the storage problem; the database must not be recreated.
2. Full disk: use a small dedicated filesystem as the volume's host path; fill it during a save; expect `507` within 5 s, no false "Saved", and recovery within 10 s after space is freed.
3. Restart limit: make startup fail persistently (for example, remove the marker in the disposable volume); count restarts with `docker inspect` and confirm no more than three before the container stays down.

## Failures in this run (not product defects)

- E1. Browser suite: `npx playwright test` 76 of 76 failed at browser launch (`libglib-2.0.so.0` missing; `--with-deps` needs sudo). Environment only; the browser rows are listed as NOT VERIFIABLE HERE.
- E2. `python -m pip`/`venv` unavailable on the runner (no `ensurepip`). Waitress 3.0.2 was fetched from PyPI and its SHA-256 checked against the PyPI record before use. The documented command was not run as written.
- E3. Port 8080 on this host is held by another process (PID 37592, not QA's), so browser runs used port 8081 with a scratch copy of the config. That process was not touched.
