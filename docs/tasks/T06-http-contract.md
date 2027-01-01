# T06 — Implement discovery, representations and HTTP errors

- [ ] Planned; not started.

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

- [ ] Discovery links resolve through the documented public origin; full representations and summaries contain only specified fields.
- [ ] Allowed browser preflight and writes succeed with required headers; disallowed/null origins return 403 and change nothing; no-Origin CRUD remains possible.
- [ ] All defined 400/403/404/405/406/409/412/413/415/422/428/500/503/507 paths use safe documented errors; API misses never return HTML.

QA (LOC-19, branch head 7d4d165): criterion 3 now passes on the branch. `test_T06_search_excerpt_present_only_when_body_matches` (D1) and `test_T06_missing_note_error_carries_collection_navigation_link` (D2) pass. The evidence supports ticking criteria 1 to 3. **Not ticked**, per the Lead's condition on D1, D2, D5 and D6: D5 and D6 are open as described in `T01-decisions.md` and `T02-tooling.md`.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
