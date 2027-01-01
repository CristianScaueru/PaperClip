# T21 — Verify all scenarios and publish operator documentation

- [ ] Planned; not started.

## Goal

Qualify the first runnable release with complete evidence and usable instructions.

## Sources and principles

- [Source definition](../self-hosting.md#measurable-acceptance-scenarios)
- [Source definition](../writing-notes.md#definition-of-completion-for-implementation)
- [Source definition](../integrations.md#acceptance-scenarios)
- [Source definition](../organizing-notes.md#concrete-acceptance-scenarios)

Principles: [EP-07](../engineering-principles.md#ep-07), [EP-08](../engineering-principles.md#ep-08), [EP-09](../engineering-principles.md#ep-09), [EP-10](../engineering-principles.md#ep-10), [EP-12](../engineering-principles.md#ep-12), [EP-13](../engineering-principles.md#ep-13). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T19](T19-portainer.md), [T20](T20-ci.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`tests/acceptance/, docs/operations.md, docs/release-evidence/, README.md`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Run every row of traceability.md with recorded browser, runtime, Docker/Portainer, host/storage and candidate image digest. Use baseline 2 CPU/2 GiB/1 GiB-free local durable storage, 1,000 notes <=10 KiB and up to five clients; publish measured capacity separately.
2. Save 100 uniquely identified notes then perform ten stop/start cycles and three stopped-container replacements on same retained volume/digest; verify all acknowledged fields, memberships, deletions and retained create keys.
3. On disposable volumes kill during mutation at least 20 times and check SQLite integrity/whole-or-absent transactions; inject full disk, >5-second lock, missing/read-only storage, second instance, incompatible schema, lost responses and SIGTERM.
4. Measure preview <=300 ms at 10 KiB, normal readiness <=30 seconds excluding download/build, shutdown <=20 seconds, mutation <=5 seconds/three attempts/2-second busy budget, health recovery <=10 seconds and failure restarts <=three.
5. Run independent client examples verbatim and keyboard/screen-reader checks; verify no preview remote fetch and no stale write/false Saved under network/concurrency faults.
6. Write actual install/first-use/reuse, configuration, API, troubleshooting and upgrade compatibility instructions from verified artifacts. Explain intact-volume recovery, sidecar retention, single-instance downtime, no authentication/backup and lost-disk limits.
7. Review every decision gate, license and tested versions/architectures. Promote the tested digest only through the authorized release workflow; update README from definition-only only when evidence supports working commands.

## Data, API and UI contract

Completion requires per-scenario pass/fail evidence, reproduction command, expected/observed result and artifact link; failure means no qualified release.

## Edge cases and failure handling

Never inject faults into user data or delete active WAL to recover. Older-image downgrade is not assumed safe after migration. No claim that open browser drafts survive closure/crash.

## Acceptance criteria and tests

- [ ] Every mandatory source scenario has passing evidence against the same candidate, with all budgets and repetition counts reported.
- [ ] An operator follows documented first use/reuse and diagnosis without guessing commands; links work and remaining implementation gaps are explicit.
- [ ] Release digest matches tested image, support/license decisions are complete and no untested capability is advertised.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
