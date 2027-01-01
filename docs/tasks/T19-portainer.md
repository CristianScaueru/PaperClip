# T19 — Deliver Portainer CE first-use and reuse deployment

- [ ] Planned; not started.

## Goal

Make one deployment action work after explicit prerequisites.

## Sources and principles

- [Source definition](../self-hosting.md#flow-8--deploy-and-start)
- [Source definition](../self-hosting.md#scope-and-operating-boundary)

Principles: [EP-07](../engineering-principles.md#ep-07), [EP-09](../engineering-principles.md#ep-09), [EP-12](../engineering-principles.md#ep-12). See [scenario traceability](traceability.md) for exact acceptance ownership.

## Prerequisites

[T18](T18-docker.md). All listed dependencies must pass their exit criteria.

## Proposed affected paths

`deploy/portainer/, docs/deployment.md, tests/deployment/`. These are proposed implementation locations, not existing artifacts or technology selections.

## Implementation steps

1. Create project-maintained CE custom stack template with ordinary fixed defaults, tested digest and one app container; avoid Business Edition-only variable features.
2. Require external named local volume paperclip-data mounted at /data, default loopback port binding, explicit private-LAN choice and no overlapping replacement instances.
3. Document Docker/Portainer setup, permissions, image access, volume provisioning/ownership and explicit one-time initialization using T01/T03 interface.
4. Distinguish fresh first use from ordinary reuse; consume initialization intent once so a missing database later fails instead of being recreated.
5. Set on-failure restart maximum three and 30-second stop grace. Explain unhealthy alone need not restart Docker.
6. Validate one Deploy the stack action after prerequisites, then locate logs/version/volume/readiness and save/reload smoke note.

## Data, API and UI contract

Portainer login does not secure PaperClip. Retain external volume when stack/container removed; never include volume removal in routine replacement.

## Edge cases and failure handling

Wrong volume, inaccessible storage, unsupported schema or absent initialization must fail visibly; no automatic destructive repair. No subpath/HA promises.

## Acceptance criteria and tests

- [ ] On recorded CE version, prerequisite-complete deployment needs one Deploy action and normal readiness <=30 seconds excluding build/download.
- [ ] Reuse and stack replacement preserve exact volume; missing initialized store fails; default binding is loopback.
- [ ] Persistent process failure triggers at most three automatic restart attempts then requires diagnosis; guide exposes no-auth and no-backup limitations.

## Verification evidence and completion checklist

- [ ] Record exact revision, environment/fixture, command or manual procedure, expected and observed outcomes, and result artifact for each acceptance check above. Runtime tests are pending; this plan claims none have passed.
- [ ] Add meaningful regression coverage for failures and concurrency touched here, not just the happy path.
- [ ] Update relevant traceability rows with evidence; verify source links and scope remain consistent.
- [ ] Review changed contracts and documentation; dependencies are complete and unresolved gates are recorded before checking this task complete.

[Back to roadmap](README.md)
