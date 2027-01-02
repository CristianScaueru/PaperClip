# 0003 Follow-on features: scope change and accepted decisions

Status: accepted by the product owner on 2027-01-02 (09:04 UTC, "go with the recommendations"
on the analysis in LOC-55). Recorded by Backend & Technical Lead under LOC-62, slice X1 of
LOC-61. This record changes the product scope for nine follow-on features. It does not change
version 1, its acceptance criteria, or any behaviour in the product definitions.

## Scope change

The nine features are **not part of version 1**. The accepted plan has them start after version 1
release verification (T21) is finished. Version 1 remains the scope in [README](../README.md#scope-and-chosen-defaults).

**Sequencing update:** on 2027-01-02 at 12:17 UTC the product owner directed, in the CEO chat, that
feature work start now rather than wait for the version 1 paperwork. This record follows that later
direction for when the work starts. It does not change the version 1 scope, and it does not change
the release-evidence requirement in the last section.

Two exclusions in the earlier scope records are amended:

| Exclusion | Before | Now |
| --- | --- | --- |
| Provider-specific connectors | Out of scope ([README](../README.md), [0002](0002-scope-review.md), [EP-01](../engineering-principles.md#ep-01)) | **Out of scope, except the Model Context Protocol (MCP).** MCP is allowed for feature 9. Other provider-specific connectors stay out. |
| Dependencies | Exactly one API dependency, `waitress` ([0001](0001-implementation.md)) | **More dependencies are allowed for observability and MCP.** Other dependencies still need a decision record. |

"Scope stays small" (EP-01) still applies to version 1. For the follow-on features, the rule is that
each feature is accepted by name, with its limits, and each slice stays inside its own limits.

## The thirteen accepted decisions

1. These features start after version 1 release verification is finished; they do not join version 1.
2. Scope change accepted: more dependencies are allowed for observability and MCP, and the "no
   connectors" exclusion is lifted for MCP only.
3. **Feature 1:** web interface only, plus a small API route table. No wider API restructure.
4. **Feature 2:** "Cookbook" is a Storybook-style component catalogue. It is a developer tool only
   (local and CI artifact), never in the production image. Ladle is the fallback if Storybook does
   not fit the machine limits.
5. **Feature 3:** requests are written in VS Code REST Client format, so that a command-line runner
   can also run the files in CI.
6. **Feature 4:** Grafana, using the all-in-one `grafana/otel-lgtm` image, not OpenSearch Dashboards.
7. **Feature 4:** the observability stack lives in the local Compose file only, as a profile. The
   Portainer stack stays a single container.
8. **Feature 4:** no browser telemetry now. Slice 4D is not built.
9. **Feature 5:** a written guideline of our own for the current look (design tokens and WCAG 2.2 AA).
   Atomic Design for shared components, with feature folders above them. No visual redesign.
10. **Feature 6:** Swagger UI is served inside the app at `/api/docs`, with a relaxed security header on
    that page only. "Try it out" is off. *Amended 2027-01-02 (LOC-144, the user's choice):* "Try it
    out" is on, and the OpenAPI description is generated from the API code rather than written by
    hand. The API stays on its own WSGI code (no framework migration). See docs/api/README.md.
11. **Feature 7:** the GitHub-style shortcut set from the analysis. Headings are buttons only. No
    Ctrl+Alt shortcuts.
12. **Feature 8:** the addresses are `/notes/{id}/view` and `/notes/{id}/view/plain`. The plain
    address returns the saved Markdown exactly as stored. The view shows the body only, with the note
    title as the tab title.
13. **Feature 9:** a local assistant over stdio. It may read and write. Delete tools exist only when
    explicitly switched on. A read-only mode exists.

## The nine features and their slices

| Feature | Summary | Slices |
| --- | --- | --- |
| 1 | Web interface plus small API route table (decision 3) | 1A–1D |
| 2 | Cookbook component catalogue, developer tool only (decision 4) | 2A–2C |
| 3 | Request files in VS Code REST Client format, CI-runnable (decision 5) | 3A, 3B |
| 4 | Grafana observability profile in local Compose; no browser telemetry (decisions 6–8) | 4A, 4B, 4C, 4E, 4F; **4D not built** |
| 5 | Written UI guideline, tokens and WCAG 2.2 AA, Atomic Design (decision 9) | 5A–5D |
| 6 | Swagger UI at `/api/docs` (decision 10) | 6A–6C |
| 7 | Keyboard shortcuts, GitHub-style set (decision 11) | 7A–7C |
| 8 | Note view and plain Markdown routes (decision 12) | 8A–8C |
| 9 | Local MCP assistant over stdio (decision 13) | 9A–9C |

Feature 1's title and full wording are in the analysis, not repeated here.

## Dependencies and tooling now allowed

- **Observability (feature 4):** observability client libraries (named in slice 4A) and the
  `grafana/otel-lgtm` image. The image and its Compose profile are for local and CI use only. The
  production image and the Portainer stack gain no observability container.
- **MCP (feature 9):** an MCP server library for the stdio assistant.
- **Swagger UI (feature 6)** and **Storybook or Ladle (feature 2):** accepted by decisions 4 and 10.
  These are documentation and developer tools. Each slice that adds one records the package and
  whether it ships in the production image. If it ships there, the dependency list in
  [0001](0001-implementation.md) must be updated in the same pull request.

Each slice records its exact package versions in its pull request. No slice adds a dependency
that this section does not name.

## Conflicts this record names

These are accepted costs, not reasons to change the plan silently. Each slice must handle them
and say how in its pull request.

1. **Observability and MCP add dependencies** to an API that has one (decision 2, [0001](0001-implementation.md)).
2. **Swagger UI needs a relaxed security header on its own page.** The strict header in
   `api/app.py` stays on every other web response (decision 10).
3. **MCP gives an assistant read, write and, when enabled, permanent-delete access with no login.**
   Deletion is permanent (see [README](../README.md#scope-and-chosen-defaults), flow 6). Decision 13
   requires delete tools to be off by default and read-only mode to exist. The access boundary in
   [self-hosting](../self-hosting.md) still applies: anyone who can run the assistant can change all notes.
4. **OpenAPI and `.http` files show fixed paths, while clients are told to follow links.** Generated
   documentation and request files must say that links from the discovery entry are authoritative.
   The fixed paths are examples only.
5. **Swagger UI and Storybook use inline styles or scripts** that the strict content security header
   does not allow. Only the pages listed in decisions 4 and 10 may be relaxed.
6. **No browser telemetry** (decision 8). The `default-src 'self'` restriction in the content
   security header stays in force for the application.

## Unchanged constraints

- Explicit Save, with no autosave (flow 3 in the [README](../README.md#main-flows)).
- Logs stay content-free: no note bodies, query strings, or filesystem paths
  (see [self-hosting](../self-hosting.md)). Search text travels in the query string, so it is note content.
- Everything under `/api` stays JSON (`api/app.py`).
- Link-following for API clients ([integrations](../integrations.md)).
- Version 1 release evidence is for candidate `56b9120`. Every feature changes the image, so that evidence
  does not cover a release that includes these features.

## Acceptance criteria and traceability

The numbered acceptance criteria for features 1 to 9 are copied verbatim from the analysis (LOC-55) into
[follow-on feature traceability](../tasks/follow-on-traceability.md): 77 criteria, with IDs `F1-AC1` to
`F9-AC11`, one row each. Every row is **Pending**. No feature criterion is marked verified, because no
feature is implemented by this record. The version 1 matrix ([traceability](../tasks/traceability.md))
is unchanged. Each feature slice records its own verdicts in the follow-on matrix when it ships.

## Result

This record adds no application code. It changes the scope records in `docs/README.md` and
`docs/engineering-principles.md` to match, and adds the follow-on traceability matrix in
`docs/tasks/follow-on-traceability.md`. Nothing else changes. Release evidence for version 1 (candidate
`56b9120`) does not cover any release that includes these features; each feature needs its own
verification on the image it ships in.
