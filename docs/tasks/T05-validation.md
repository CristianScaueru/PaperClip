# T05 — Implement canonical validation and Unicode rules

- [x] Validation and Unicode rules verified at d3b8fa8 (LOC-44). Checklist item 4 was open only because prerequisite T02 criterion 1 was open; that criterion is now proven in CI (LOC-98, run [53281627268](https://github.com/CristianScaueru/PaperClip/actions/runs/53281627268) at `e1ec5fb`). Re-cited at 0932e65 (LOC-113): CI run [53291588630](https://github.com/CristianScaueru/PaperClip/actions/runs/53291588630/job/165037031808), job "API, acceptance and client tests", success.

## Goal

Make limits and canonical values consistent across clients.

## Sources and principles

- [Source definition](../integrations.md#resources-and-methods)
- [Source definition](../integrations.md#folder-and-search-boundary)
- [Source definition](../writing-notes.md#save-and-retry-contract)

Principles: [EP-03](../engineering-principles.md#ep-03). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T02](T02-tooling.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`api/validation/, web/validation/, tests/fixtures/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Define schemas for note POST/PUT, folder names and moves; reject unknown, read-only, missing, null and wrong-type fields.
2. Trim title edges, substitute Untitled note for blank, require single line, count at most 200 Unicode code points; preserve body source with only documented LF normalization.
3. Enforce content <=1,048,576 UTF-8 bytes and encoded JSON <=2,097,152 bytes before unbounded parsing; reject duplicate object keys and malformed JSON.
4. Validate folder trim/nonempty/reserved names and 200-code-point bound; implement Unicode case folding for uniqueness and literal substring search, not ASCII lowercasing.
5. Publish shared fixture vectors and field-error paths; UI may preflight but API always enforces.

## Data, API and UI contract

413 is transport size; 422 is field validation; 400 is malformed/duplicate-key JSON; 415 is media type. Duplicate titles and empty bodies are valid.

## Edge cases and failure handling

Combining characters and astral characters count as code points, not bytes or UTF-16 units. JSON escape expansion can exceed transport bounds while content remains valid.

## Acceptance criteria and tests

- [x] QA-verified: `test_T05_content_exact_1MiB_accepted_and_one_byte_over_rejected_without_mutation`; `test_T05_multibyte_content_exact_and_one_over_1MiB_utf8`; `test_T05_transport_body_exactly_2MiB_accepted_and_one_over_413`; existing `test_validation_atomicity_and_transport` (200/201 astral titles).
- [x] QA-verified: `test_T05_blank_and_whitespace_titles_canonicalize_and_source_round_trips`; `test_T05_invalid_title_line_separators_rejected`.
- [x] QA-verified: `test_T05_folder_name_casefold_conflict_and_literal_spaces_and_punctuation`; existing `test_folders_moves_search_and_membership_preservation` (Straße/STRASSE, `a*b`).

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Revision d3b8fa8. Command: `PYTHONPATH=<pinned waitress 3.0.2> python3 -m unittest discover -s tests -v` (full command and counts in T02 item 1). Named tests, all OK: `test_T05_content_exact_1MiB_accepted_and_one_byte_over_rejected_without_mutation`, `test_T05_multibyte_content_exact_and_one_over_1MiB_utf8`, `test_T05_transport_body_exactly_2MiB_accepted_and_one_over_413`, `test_validation_atomicity_and_transport`, `test_T05_blank_and_whitespace_titles_canonicalize_and_source_round_trips`, `test_T05_invalid_title_line_separators_rejected`, `test_T05_folder_name_casefold_conflict_and_literal_spaces_and_punctuation`. Result: PASS.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered: exact and one-over boundaries for 1 MiB content (ASCII and multibyte) and 2 MiB transport; no mutation on rejection; casefold conflicts; invalid line separators. Validation has no concurrency path of its own.
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows A03, O02, O06 and the 200-code-point/1 MiB row cite the d3b8fa8 runs.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. **Checked (LOC-98):** the contract review was done under LOC-44. Prerequisite T02 is complete: its criterion 1 (fresh-checkout install) is checked with CI run [53281627268](https://github.com/CristianScaueru/PaperClip/actions/runs/53281627268) at `e1ec5fb`, job `API, acceptance and client tests`.

[Back to roadmap](README.md)
