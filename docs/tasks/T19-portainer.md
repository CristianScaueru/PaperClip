# T19 — Deliver Portainer CE first-use and reuse deployment

- [ ] In progress. Template contract is checked in CI, and the container-level reuse, missing-store, restart-limit and read-only checks pass in CI run [53272233802](https://github.com/CristianScaueru/PaperClip/actions/runs/53272233802) on revision e1372a8 (PR #6). The Portainer import itself is not verifiable here; the manual steps are listed below.

## Goal

Make one deployment action work after explicit prerequisites.

## Sources and principles

- [Source definition](../self-hosting.md#flow-8--deploy-and-start)
- [Source definition](../self-hosting.md#scope-and-operating-boundary)

Principles: [EP-07](../engineering-principles.md#ep-07), [EP-09](../engineering-principles.md#ep-09), [EP-12](../engineering-principles.md#ep-12). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T18](T18-docker.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`deploy/portainer/, docs/deployment.md, tests/deployment/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Create project-maintained CE custom stack template with ordinary fixed defaults, tested digest and one app container; avoid Business Edition-only variable features.
2. Require external named local volume paperclip-data mounted at /data, default loopback port binding, explicit private-LAN choice and no overlapping replacement instances.
3. Document Docker/Portainer setup, permissions, image access, volume provisioning/ownership and explicit one-time initialization using T01/T03 interface.
4. Distinguish fresh first use from ordinary reuse; consume initialization intent once so a missing database later fails instead of being recreated.
5. Set on-failure restart maximum three and 30-second stop grace. Explain unhealthy alone need not restart Docker.
6. Validate one Deploy the stack action after prerequisites, then locate logs/version/volume/readiness and save/reload smoke note.

## Data, API and UI contract

Portainer login does not secure PaperClip. Retain external volume when stack/container removed; never include volume removal in routine replacement.

## Edge cases and failure handling

Wrong volume, inaccessible storage, unsupported schema or absent initialization must fail visibly; no automatic destructive repair. No subpath/HA promises.

## Acceptance criteria and tests

- [ ] On recorded CE version, prerequisite-complete deployment needs one Deploy action and normal readiness <=30 seconds excluding build/download. **Not verifiable here.** Portainer is not available in CI. Readiness within 30 seconds was checked for the same image (PASS "HTTP readiness after 1s", "replacement 1 ready after 1s" in run 53272233802). Manual step: in Portainer CE, follow section 3 of `docs/deployment.md` (Stacks, Add stack, paste `deploy/portainer/paperclip-stack.yml` with the qualified digest, Deploy the stack). Record the Portainer CE version and the time to `/health/ready` returning 200.
- [x] Reuse and stack replacement preserve exact volume; missing initialized store fails; default binding is loopback. **Done, with a caveat:** volume reuse and the missing-store failure are checked at container level (`image_checks.sh`: uninitialized volume fails with rc=1; three replacements keep the note, folder move and deletion on the same named volume, run 53272233802, PASS "uninitialized volume fails visibly (rc=1)" and the three "replacement N ready" lines). The loopback default is checked by `tests/deployment/check_stack.py` (CI job "Markdown links and deployment template contract"). The stack-level replacement inside Portainer is covered only by the manual step above.
- [x] Persistent process failure triggers at most three automatic restart attempts then requires diagnosis; guide exposes no-auth and no-backup limitations. **Done, as a contract check:** `check_stack.py` requires `restart: on-failure:3` and `stop_grace_period: 30s`. The guide states the no-auth and no-backup limits (`docs/deployment.md`, intro and section 5). Runtime restart counting is now exercised in CI: `image_checks.sh` forces a start failure with `--restart on-failure:3` and records PASS "forced start failure: exactly 3 automatic restarts, then stopped (on-failure:3)" in run 53272233802. The read-only volume also fails visibly at startup (PASS "read-only volume fails visibly at startup (rc=1)"). Caveat: these checks use `docker run` with the same restart policy, not a Portainer-created container, so the Portainer path is still the manual step above.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Revision 081e408 (static checks, run [53203420726](https://github.com/CristianScaueru/PaperClip/actions/runs/53203420726), PR #4). Revision e1372a8 (container checks for reuse, restart limit and read-only start, run [53272233802](https://github.com/CristianScaueru/PaperClip/actions/runs/53272233802), PR #6). The Portainer import row above is the only item not verifiable here.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. **Done:** failure paths are covered by `image_checks.sh`. Concurrency is covered by `tests/container/concurrency_checks.py`, run in the container job: 24 concurrent creates all acknowledged (status 201), stale-ETag edits with one 200 and the rest 412, folder move racing folder delete (each outcome 200/409 or 404/204), and storage verified after restart. Evidence: CI run [53287415190](https://github.com/CristianScaueru/PaperClip/actions/runs/53287415190) (PR #18, head c964d08), job "Container image checks"; the same job is green in push run [53287380692](https://github.com/CristianScaueru/PaperClip/actions/runs/53287380692). The Portainer-created container is not in CI; it remains the manual step in the first box of this task.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows H01, H11 and the first-use/reuse row in `traceability.md` now cite run 53272233802. H12 is QA's and is untouched.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. **Open:** prerequisite T18 is still open (digest and T17 gate), and the Portainer import is a manual step.

[Back to roadmap](README.md)
