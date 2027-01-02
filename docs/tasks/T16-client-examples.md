# T16 — Deliver independent API client and contract guide

- [x] Implemented and client-tested at d3b8fa8 (LOC-44). Container run of the documented examples proven in CI at e1ec5fb (LOC-98, run [53281627268](https://github.com/CristianScaueru/PaperClip/actions/runs/53281627268)). Re-cited at 0932e65 (LOC-113): CI run [53291588630](https://github.com/CristianScaueru/PaperClip/actions/runs/53291588630/job/165037031928), job "Documented client examples", success.

## Goal

Prove integration without loading web code or opening SQLite.

## Sources and principles

- [Source definition](../integrations.md#minimal-end-to-end-integration-flow-7)
- [Source definition](../integrations.md#acceptance-scenarios)

Principles: [EP-02](../engineering-principles.md#ep-02), [EP-03](../engineering-principles.md#ep-03), [EP-06](../engineering-principles.md#ep-06), [EP-12](../engineering-principles.md#ep-12). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T10](T10-folders-search.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

As implemented: `examples/python_client/` (stdlib-only client `paperclip_client.py` and `smoke.py`), `docs/api/README.md` (contract guide), `tests/test_integration_client.py`. The original proposal named `tests/integration-client/`; that path is not importable as a Python package, so it was replaced.

## Implementation steps

1. Turn the proposed Python example into a runnable disposable-data smoke client following discovery and returned relations.
2. Document all request/response schemas, headers, error meanings, relation names, pagination and folder/search extension.
3. Add resilient example behavior or separate recipes for at most three eligible automatic retries with roughly 1-second doubling backoff/jitter and Retry-After; keyed POST must keep payload/key and stop within retention.
4. Explain GET reconciliation for ambiguous PUT/DELETE, explicit conflict resolution, permanent deletion and replay followed by current GET.
5. Exercise configured public origin and CORS with a browser fixture; document external access controls without adding authentication to app.

## Data, API and UI contract

Independent client handles application/problem+json and non-JSON proxy errors. Unknown additive fields accepted; required fields missing fail clearly.

## Edge cases and failure handling

Examples operate on their own disposable notes, never enumerate-and-delete existing data. Listing is not backup or change feed.

## Acceptance criteria and tests

- [x] Client completes note CRUD and folder/search/move cycle solely from entry URL/returned links. Evidence: `test_entry_discovery_and_full_cycle_uses_only_returned_links`; live smoke run against a wsgiref server (`smoke test passed`, all created resources cleaned up).
- [x] Injected 502/503/504 and dropped POST show bounded eligible retry with one created resource; 412 never blindly overwrites. Evidence: `test_dropped_keyed_post_is_retried_with_same_key_and_creates_one_note`, `test_gateway_503_on_get_is_retried_with_doubling_backoff`, `test_retries_are_bounded_to_three_and_then_report_uncertainty`, `test_stale_if_match_is_raised_once_and_never_overwrites`.
- [x] Run documented examples verbatim against test image and retain output with no note-content leaks in service logs. **Checked (LOC-98):** CI run [53281627268](https://github.com/CristianScaueru/PaperClip/actions/runs/53281627268) at revision `e1ec5fb`, job `client-examples` ([job 165005476854](https://github.com/CristianScaueru/PaperClip/actions/runs/53281627268/job/165005476854)). The job builds the image from a clean checkout and starts it with `-p 127.0.0.1:8080:8080` on a fresh volume. `tests/container/client_examples.sh` takes the Python example and the smoke command from `docs/api/README.md` at run time and runs them verbatim: `PASS documented Python example ran verbatim`, `PASS documented smoke-test command ran verbatim and passed` (`smoke test passed`). It then requires the listener line in the service log and checks the log: `PASS service logs contain no example note text`. The leak check's own negative control also passed in CI (`PASS leak check fails on its negative control`). Artifact `client-examples` (artifact 18459805135, 7 files): example source and output, smoke command and output, init log, service log, and negative-control log. Leak-check trial at e1ec5fb, run locally: `tests/container/check_no_note_text.sh` on a log containing `first draft` and `Plan` exits 1 and prints `FAIL ... (list position 1 of 9)` and `(list position 4 of 9)`, without printing the note text; on a clean log it exits 0. The image is the CI build of the pull request head `e1ec5fb`, not a published release image. The output is a CI artifact (`client-examples`, artifact 18459805135) that expires under the repository's retention setting. The job gate `documented Python example ran verbatim and printed one note ID` passed. The note ID itself is in that artifact's `python-example.out`, which was not read in this pass. Not proven here: the browser check and the T21 container run on the release candidate; both stay in T21.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. **Checked (LOC-98):** criterion 3 is recorded in its line above. Revision `e1ec5fb`. Command (CI job `client-examples`): `docker build --build-arg PAPERCLIP_REVISION=<sha> -t paperclip:ci .`, then `bash tests/container/client_examples.sh paperclip:ci "$RUNNER_TEMP/client-examples"`. Observed: every PASS line in the job log (examples extracted, container ready, Python example, smoke command, leak check, leak-check negative control), no failures. Result artifact: run 53281627268 and artifact `client-examples`. Criteria 1 and 2 are recorded at d3b8fa8: `test_entry_discovery_and_full_cycle_uses_only_returned_links` OK; `tests/test_integration_client.py` 14 tests OK (`PYTHONPATH=<pinned waitress 3.0.2> python3 -m unittest discover -s tests -v` (full command and counts in T02 item 1)); retry tests `test_dropped_keyed_post_is_retried_with_same_key_and_creates_one_note`, `test_gateway_503_on_get_is_retried_with_doubling_backoff`, `test_retries_are_bounded_to_three_and_then_report_uncertainty`, `test_stale_if_match_is_raised_once_and_never_overwrites` OK. Owner for criterion 3: QA Engineer (T21).
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered: bounded retry of three attempts; a dropped keyed POST creates one note; a 412 never overwrites; gateway 503 on GET is retried with backoff.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows A01, A02, A08 and A11 cite the d3b8fa8 runs. Row A10 is left as is, since its web half belongs to T11 to T14.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Prerequisite T10 acceptance criteria are met.

[Back to roadmap](README.md)
