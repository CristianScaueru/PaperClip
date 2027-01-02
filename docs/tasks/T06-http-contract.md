# T06 — Implement discovery, representations and HTTP errors

- [x] Discovery, representations and HTTP errors verified at d3b8fa8 (LOC-44). Re-cited at 0932e65 (LOC-113): CI run [53291588630](https://github.com/CristianScaueru/PaperClip/actions/runs/53291588630/job/165037031808), job "API, acceptance and client tests", success.

## Goal

Expose the public resource boundary used by all clients.

## Sources and principles

- [Source definition](../integrations.md#entry-point-and-representations)
- [Source definition](../integrations.md#errors)
- [Source definition](../integrations.md#cors-configuration)

Principles: [EP-02](../engineering-principles.md#ep-02), [EP-03](../engineering-principles.md#ep-03), [EP-08](../engineering-principles.md#ep-08). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T04](T04-transactions.md), [T05](T05-validation.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/http/, api/representations/, tests/contracts/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Implement /api/ discovery and named relation objects with rel/href/method, resolving against configured public origin; add notes, create-note, folders, create-folder, search and unfiled relations.
2. Implement response serializers for full notes, summaries, folders and problem errors; no-store on API responses and current ETag on individual reads.
3. Implement strict method, Accept, media-type and query validation including 405 Allow and 406; never route unknown API/health paths to HTML.
4. Implement documented problem fields, JSON Pointer field errors, request correlation and safe detail text; omit stack traces, data paths and note bodies.
5. Validate exact CORS origin configuration at startup; enforce rejection on actual requests before mutation as well as preflight; add required headers on successes and errors.

## Data, API and UI contract

Allow public origin plus configured exact origins; no wildcard, path or null origin, no credentials. Expose ETag, Location, Retry-After; Vary: Origin. No-Origin clients work.

## Edge cases and failure handling

Forwarding headers alone cannot establish trusted origin. Unknown response fields/relations are additive; missing required fields are protocol errors for clients.

## Acceptance criteria and tests

- [x] Discovery links resolve through the documented public origin; full representations and summaries contain only specified fields. Evidence: `test_T06_discovery_links_all_resolve_under_public_origin`, `test_T06_full_and_summary_representations_contain_only_specified_fields` (`tests/test_task_acceptance.py`).
- [x] Allowed browser preflight and writes succeed with required headers; disallowed/null origins return 403 and change nothing; no-Origin CRUD remains possible. Evidence: `test_T06_allowed_origin_write_exposes_etag_and_location`, `test_T06_null_and_disallowed_origins_refused_for_every_mutation_and_change_nothing`, `test_cors_denies_actual_mutation` (`tests/test_api.py`).
- [x] All defined 400/403/404/405/406/409/412/413/415/422/428/500/503/507 paths use safe documented errors; API misses never return HTML. Evidence: `test_T06_every_error_path_uses_problem_json_not_html` (400, 404, 405, 406, 412, 415, 422, 428), `test_T06_unhandled_failure_is_safe_500_problem_without_exception_text` (500), `test_T06_null_and_disallowed_origins_refused_for_every_mutation_and_change_nothing` (403), `test_T08_changing_any_decoded_field_under_key_is_409_and_mutates_nothing` (409), `test_T05_transport_body_exactly_2MiB_accepted_and_one_over_413` (413), `test_T04_lock_beyond_5s_bounded_503_at_most_three_attempts_then_recovers` (503), `test_T04_full_disk_returns_507_within_deadline_and_recovers` (507).

QA (LOC-19, branch head 3a7eeb6): criteria 1 to 3 are ticked on named tests that pass in the 54-test acceptance suite at this head (`tests/test_task_acceptance.py`; `tests/test_api.py` for CORS). Criterion 3's 14 codes are each asserted by a named test (see the tick). Browser and container checks stay pending in T21. The completion checklist stays open.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Revision d3b8fa8. Command: `PYTHONPATH=<pinned waitress 3.0.2> python3 -m unittest discover -s tests -v` (full command and counts in T02 item 1). Named tests, all OK: discovery `test_T06_discovery_links_all_resolve_under_public_origin`, `test_T06_full_and_summary_representations_contain_only_specified_fields`; CORS `test_T06_allowed_origin_write_exposes_etag_and_location`, `test_T06_null_and_disallowed_origins_refused_for_every_mutation_and_change_nothing`, `test_cors_denies_actual_mutation`; errors `test_T06_every_error_path_uses_problem_json_not_html`, `test_T06_unhandled_failure_is_safe_500_problem_without_exception_text` (also run alone: OK). Result: PASS for all 14 listed codes, each with a named test in the acceptance note.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered: every listed error path; disallowed and null origin refusal before mutation; unhandled failure returns a safe body; 413 at the 2 MiB boundary; 503 and 507 through the T04 tests.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows A01, A03 and A08, and the 200-code-point/1 MiB row, cite the d3b8fa8 runs.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Prerequisites T04 and T05 acceptance criteria are met. Error codes and CORS headers were checked against the cited tests at d3b8fa8.

[Back to roadmap](README.md)
