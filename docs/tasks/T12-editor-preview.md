# T12 — Build local editor and safe Markdown preview

- [x] Implemented and browser-verified (LOC-11). Evidence per line below; tests are in `web/tests/editor.spec.ts` (12 tests).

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

- [x] All E1–E7 scenarios pass, including source unchanged, read-only checkboxes, disconnected feedback and responsive selection preservation. Evidence: `editor.spec.ts` E1 (formatting, read-only checkboxes, source unchanged), E2 (offline typing updates preview; status is “Unsaved changes”, never “Saved”), E3, E4, E5 (unfinished fence; renderer failure), E6 (title independence), E7 (Edit→Preview→Edit keeps text and selection at 900 px). E7 on main: passed in CI run [53292510768](https://github.com/CristianScaueru/PaperClip/actions/runs/53292510768/job/165039933464) at `6863b9d`. LOC-84 checked 16 of 16 main CI runs since `d3b8fa8` (all passed) and 50 of 50 local repeats on clean `main` (`a476cc6`). At load average about 12, 3 of 50 local runs failed before any E7 step because the app had not finished booting; that is a load-sensitivity note, not an E7 failure.
- [x] Network interception records zero automatic remote requests for Markdown/HTML images and unsafe content; unsafe links cannot navigate. Evidence: `editor.spec.ts` E3 and E4 count requests to the remote test host (zero); the URL matrix test asserts that `javascript:`, `vbscript:`, `data:`, `file:`, protocol-relative, traversal and entity-encoded schemes render no anchor. Allowed http/https/mailto/fragment/stable-note links are tested too.
- [x] Measure 10 KiB typing-to-preview latency on a recorded browser/device fixture; simulated renderer failure never blocks Save. Evidence: `editor.spec.ts` “10 KiB typing-to-preview latency” measures in-page from the input event to the preview DOM (MutationObserver): 24.7, 26.5, 36.4 and 50.4 ms across runs on headless Chromium in this sandbox (target ≤300 ms). CI re-runs the same assertion. Renderer failure is covered by “simulated renderer failure…”, which keeps Save enabled and saves.

## Verification evidence and completion checklist

- [x] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Command: `cd web && npm run build && npx playwright test tests/editor.spec.ts` on a server started from `web/dist`. Observed on the LOC-11 revision: 12 passed. Re-measured on main at `6863b9d`: `editor.spec.ts` has 12 tests (`npx playwright test --list`). CI run [53292510768](https://github.com/CristianScaueru/PaperClip/actions/runs/53292510768/job/165039933464), job “Web build and browser tests”, passed all 79 tests in the suite, including these 12.
- [x] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path. Covered in `editor.spec.ts` (CI run 53292510768 at `6863b9d`, passed): E3 and E4 (unsafe scripts, event handlers and remote images make zero requests; unsafe links cannot navigate), the URL-scheme matrix, E5 (unfinished fence; simulated renderer failure keeps Save enabled and saves), and E2 (typing while disconnected never shows Saved).
- [x] Update relevant traceability rows with evidence; verify source links and scope remain consistent. Rows E1–E7 in `traceability.md` are owned by T12; the E7 row now cites the CI and LOC-84 evidence above.
- [x] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete. Reviewed at `6863b9d`: T12 changes no API contract, preview runs locally and makes no server call, and prerequisite T11 is ticked with the evidence above.

[Back to roadmap](README.md)
