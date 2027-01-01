# T12 — Build local editor and safe Markdown preview

- [ ] Planned; not started.

## Goal

Edit authoritative source with responsive, inert-by-default preview.

## Sources and principles

- [Source definition](../writing-notes.md#flow-2--edit-markdown-with-live-preview)
- [Source definition](../writing-notes.md#safe-preview-contract)

Principles: [EP-08](../engineering-principles.md#ep-08), [EP-10](../engineering-principles.md#ep-10). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T11](T11-web-shell.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`web/editor/, web/preview/, tests/browser/preview/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Keep separate single-line title/body and current in-memory buffer; new draft is local only with title focus and empty preview placeholder.
2. Implement CommonMark formatting plus tables, strikethrough and read-only task lists using chosen dependencies; preserve malformed/unsupported source.
3. Disable raw HTML and allowlist sanitize generated markup; disallow event handlers/styles/forms/frames/objects and executable content.
4. Allow explicit http/https/mailto, same-document fragments and validated same-origin stable note links only; isolate new-tab opener and suppress referrer.
5. Replace images with inert alt-text placeholders with no resource request; no server fetch or automatic navigation.
6. Preserve buffer/selection while switching responsive Edit/Preview views; rendering failure shows Preview unavailable and retry while editing/saving remain enabled.

## Data, API and UI contract

Title never derives from headings. Preview operates locally while disconnected and does not imply persistence. Target 10 KiB rendered within 300 ms after typing pauses.

## Edge cases and failure handling

Test case/encoding/whitespace URL schemes and renderer exceptions; unsupported math/diagrams/wiki links stay ordinary source, not newly interpreted features.

## Acceptance criteria and tests

- [ ] All E1–E7 scenarios pass, including source unchanged, read-only checkboxes, disconnected feedback and responsive selection preservation.
- [ ] Network interception records zero automatic remote requests for Markdown/HTML images and unsafe content; unsafe links cannot navigate.
- [ ] Measure 10 KiB typing-to-preview latency on a recorded browser/device fixture; simulated renderer failure never blocks Save.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
