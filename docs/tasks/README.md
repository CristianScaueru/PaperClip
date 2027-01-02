# Implementation roadmap

Status: **21 planned repository tasks; 15 ticked (T01–T14 and T16), 6 open (T15, T17–T21)**. Open tasks: T15 keeps its O15 box open (not verifiable on this runner); T17 and T18–T21 have open gates (see the task files and [traceability](traceability.md)). This backlog does not implement features, create execution tickets or launch work. Read the [engineering principles](../engineering-principles.md), [product definition](../README.md) and [scenario traceability](traceability.md) first. Source requirements take precedence over proposed layouts; API language and unresolved technologies are not selected here.

## How to execute

Complete the decision gates in T01, then follow the dependency table. Each task specifies source links, concrete steps, contracts, failures, acceptance checks and required evidence. Check a task only after its implementation and checks pass. Paths in tasks are proposals and may be adapted to the selected stack without changing contracts. A tick follows the task file's own status line and open checklist items; the evidence for each tick is cited in that file.

## Ordered tasks and dependencies

Dependencies mean finish-to-start. The table is a topological order; all prerequisite IDs must be complete, not merely any one of them.

| Status | Task | Prerequisites |
| --- | --- | --- |
| [x] | [T01 — Resolve architecture and release decision gates](T01-decisions.md) | None |
| [x] | [T02 — Establish module boundaries and reproducible tooling](T02-tooling.md) | [T01](T01-decisions.md) |
| [x] | [T03 — Implement schema, ownership and explicit initialization](T03-storage.md) | [T02](T02-tooling.md) |
| [x] | [T04 — Implement durable mutation and bounded failure handling](T04-transactions.md) | [T03](T03-storage.md) |
| [x] | [T05 — Implement canonical validation and Unicode rules](T05-validation.md) | [T02](T02-tooling.md) |
| [x] | [T06 — Implement discovery, representations and HTTP errors](T06-http-contract.md) | [T04](T04-transactions.md), [T05](T05-validation.md) |
| [x] | [T07 — Implement note reads and stable keyset pagination](T07-reads-pagination.md) | [T06](T06-http-contract.md) |
| [x] | [T08 — Implement atomic keyed note creation](T08-create-replay.md) | [T07](T07-reads-pagination.md) |
| [x] | [T09 — Implement conditional note edits and deletion](T09-conditional-writes.md) | [T08](T08-create-replay.md) |
| [x] | [T10 — Implement folders, moves and literal global search](T10-folders-search.md) | [T09](T09-conditional-writes.md) |
| [x] | [T11 — Build API adapter and accessible navigation shell](T11-web-shell.md) | [T10](T10-folders-search.md) |
| [x] | [T12 — Build local editor and safe Markdown preview](T12-editor-preview.md) | [T11](T11-web-shell.md) |
| [x] | [T13 — Implement explicit save and uncertain-outcome state machine](T13-save-state.md) | [T12](T12-editor-preview.md) |
| [x] | [T14 — Implement conflict review and unsaved navigation](T14-conflicts-navigation.md) | [T13](T13-save-state.md) |
| [ ] | [T15 — Build folder, search and deletion interactions](T15-organization-ui.md) | [T14](T14-conflicts-navigation.md) |
| [x] | [T16 — Deliver independent API client and contract guide](T16-client-examples.md) | [T10](T10-folders-search.md) |
| [ ] | [T17 — Implement readiness, orderly shutdown and diagnostics](T17-health-shutdown.md) | [T10](T10-folders-search.md) |
| [ ] | [T18 — Package API and web in one reproducible image](T18-docker.md) | [T15](T15-organization-ui.md), [T16](T16-client-examples.md), [T17](T17-health-shutdown.md) |
| [ ] | [T19 — Deliver Portainer CE first-use and reuse deployment](T19-portainer.md) | [T18](T18-docker.md) |
| [ ] | [T20 — Automate checks and candidate release evidence](T20-ci.md) | [T18](T18-docker.md) |
| [ ] | [T21 — Verify all scenarios and publish operator documentation](T21-release-verification.md) | [T19](T19-portainer.md), [T20](T20-ci.md) |

## Critical path and permitted parallel work

The required implementation spine is **T01 → T02 → T03 → T04 → T06 → T07 → T08 → T09 → T10 → T11 → T12 → T13 → T14 → T15 → T18 → T19 → T21**. T05 must join at T06; T16 and T17 must join at T18; T20 must join at T21. This is the designated dependency-critical spine, not a duration estimate: actual calendar criticality requires measured task estimates. No task may skip its side prerequisites.

After T02, validation (T05) can run alongside storage/transactions (T03–T04). After T10, client examples (T16) and lifecycle (T17) can run alongside the web sequence (T11–T15). After T18, deployment (T19) and CI/candidate evidence (T20) can proceed independently and join for release verification (T21). Early test scaffolding belongs to T02; T20 connects completed suites to release automation. These lanes describe available ordering, not automatic agent delegation.

## Phase exit criteria

| Phase | Tasks | Exit gate |
| --- | --- | --- |
| Foundation | T01–T05 | Decisions recorded; reproducible tooling; safe initialization/migrations, atomic bounded transactions and Unicode validation verified. |
| Public API | T06–T10 | Discovery, error/CORS contract, stable pagination, durable replay, conditional mutations, folders/search verified with real SQLite. |
| Complete experience | T11–T17 | Web state/preview/navigation/organization and independent client/lifecycle checks pass; no falsely acknowledged saves or unsafe preview. |
| Delivery | T18–T20 | Single candidate image, tested CE template, explicit initialization/reuse and automated checks available with digest attribution. |
| Release qualification | T21 | All scenario evidence, measured budgets, retained-volume cycles, documentation, license and support decisions pass for the tested image. |

## Decision gates still open

T01 records API language/framework; frontend dependencies and runtime versions; SQLite driver/migrations; initialization interface; registry/release automation; supported versions/architectures; license; capacity measurement. React/TypeScript remains preferred. Existing SQLite, API/web separation, explicit Save, exact content limits, single-image topology and Portainer CE target are established requirements, not open choices. No deadline, staffing level or performance above the documented fixtures is promised.

## Release evidence

Use [the scenario matrix](traceability.md) as the completeness checklist. T21 integrates all rows; primary tasks own regression checks. Record source revision, candidate digest, environment, commands, expected/observed outcomes and artifacts. Do not replace a failed check with a checked task box, or treat documentation checks as runtime acceptance.
