# T20 — Automate checks and candidate release evidence

- [ ] In progress. The CI workflows run on PR #6: run [53272233802](https://github.com/CristianScaueru/PaperClip/actions/runs/53272233802) on revision e1372a8 has four jobs, all green; run [53276481523](https://github.com/CristianScaueru/PaperClip/actions/runs/53276481523) on revision 3d00ab0f has six jobs, all green, including the strict T17 job. The release-candidate publish path is deliberately not exercised.

**Strict T17 job (pending LOC-20).** The strict `t17-strict-shutdown` job is on this branch (`.github/workflows/ci.yml:51`), with `continue-on-error: true` at line 56, so it is allowed to fail and does not gate. When the Lead's fix (`fix/t17-shutdown-drain`, LOC-20) lands, the strict test must return to a required job in the pull request that carries this T20 evidence, and this file must then name the gating job. Until then nothing in this branch is gated by it.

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

- [ ] A deliberately failing contract check blocks candidate qualification; documentation links and dependency cycles are checked. **Partly done.** Links are checked by `tests/docs/check_links.py` (CI job "Markdown links and deployment template contract"). The stack contract is checked by `tests/deployment/check_stack.py`. Not verified: dependency-cycle checks, because the docs have no dependency-graph checker. Not verified: that a failing contract check blocks qualification. Manual step: on a throwaway branch, break one line in `deploy/portainer/paperclip-stack.yml`, open a PR, and confirm the "repository-checks" job fails and `release-candidate` stops at `qualify`.
- [ ] Re-running on clean checkout produces an attributable candidate digest and reproducible check commands. **Done for reproducible commands:** the container job builds from a clean checkout with `--build-arg PAPERCLIP_REVISION=${{ github.sha }}` and runs the commands in `tests/container/`. The `docker build` step is named `paperclip:ci`. Attributable published digest: not verifiable here. It is produced only by a manual `release-candidate` run with `publish: true` (CI does not publish).
- [ ] Artifacts contain source/digest/versions/fixtures and outcomes; release promotion waits for full T21 evidence. **Not complete.** Job logs contain the outcomes and the source revision, but no artifact with digest and versions is uploaded yet. Release promotion is blocked by T21 by design. Manual step once T21 is done: a release run with `publish: true` writes the digest to the job summary, then record it in `docs/deployment.md`.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Revision 081e408; CI run [53203420726](https://github.com/CristianScaueru/PaperClip/actions/runs/53203420726) on revision 081e408 (PR #4). Revision e1372a8; CI run [53272233802](https://github.com/CristianScaueru/PaperClip/actions/runs/53272233802) (PR #6): API unit tests, Markdown links and deployment template contract, Container image checks (including the F3 checks), Web build and browser tests: all success. The run log is the artifact; no separate artifact is uploaded yet.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. **Open:** the new container checks cover failure paths; no check covers concurrency.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. The T18–T20 rows in `traceability.md` (H01, H03, H11, the health-check row, the Dockerfile row, the first-use row, and the license/decision row) now cite the evidence above. Other rows are untouched (QA's).
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. **Open:** T18 and T19 are still open, and the strict T17 job is pending LOC-20 (see the note above).

[Back to roadmap](README.md)
