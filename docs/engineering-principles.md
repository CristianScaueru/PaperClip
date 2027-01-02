# Engineering principles

Status: extracted requirements and implementation guidance, not implemented features. The [product definition](README.md) and its four detailed documents are authoritative. [The ordered backlog](tasks/README.md) implements these principles. Stable EP identifiers are never renumbered.

Each principle below is an **established requirement** derived from its source. Proposed file layouts, decision-record format and test organization in the backlog are **recommendations**, not selected technology. API language/framework and other open choices remain gates in [T01](tasks/T01-decisions.md); this document does not resolve them.

<a id="ep-01"></a>

## EP-01 — Scope stays small

- **Source:** [Precise definition](README.md#scope-and-chosen-defaults).
- **Rationale:** A narrow product can be implemented and operated predictably.
- **Implementation consequences:** Enforce explicit saves, flat folders and one instance; exclude auth, backup/restore, history, offline queues and provider-specific connectors except MCP. Follow-on features are allowed by [decision 0003](decisions/0003-follow-on-features.md), which also allows more dependencies for observability and MCP; version 1 stays within the original limits.
- **Verify:** Review every route, dependency and feature against the nine flows and, for follow-on features, against decision 0003.

<a id="ep-02"></a>

## EP-02 — Separate API and web responsibilities

- **Source:** [Precise definition](integrations.md#scope-and-boundary).
- **Rationale:** Integrations must not depend on the browser or database internals.
- **Implementation consequences:** Keep API and web modules separate; both web and independent clients use the public HTTP contract; ship together in one image.
- **Verify:** Run independent link-following CRUD and inspect web requests.

<a id="ep-03"></a>

## EP-03 — One discoverable contract and validation authority

- **Source:** [Precise definition](integrations.md#entry-point-and-representations).
- **Rationale:** Client-specific rules produce incompatible saved data.
- **Implementation consequences:** API owns canonicalization, bounds and links; clients follow relations and surface the same validation.
- **Verify:** Run contract fixtures through API and web, including Unicode and byte boundaries.

<a id="ep-04"></a>

## EP-04 — Commit before acknowledging

- **Source:** [Precise definition](self-hosting.md#persistent-storage-contract).
- **Rationale:** Saved must mean durable complete data, not queued work.
- **Implementation consequences:** Use atomic SQLite transactions, WAL and synchronous=FULL on every writer; include all metadata and replay records.
- **Verify:** Fail commits and kill writes; assert whole-or-absent changes and no success after failure.

<a id="ep-05"></a>

## EP-05 — Reject stale mutations

- **Source:** [Precise definition](integrations.md#concurrency-and-retries).
- **Rationale:** Concurrent clients must not silently overwrite or delete newer work.
- **Implementation consequences:** Compare strong ETag/If-Match within the mutation transaction; preserve local and remote versions on conflict.
- **Verify:** Race two updates and stale deletes; require 412 and unchanged winning content.

<a id="ep-06"></a>

## EP-06 — Preserve operation identity and uncertainty

- **Source:** [Precise definition](writing-notes.md#save-and-retry-contract).
- **Rationale:** A missing response does not establish rollback.
- **Implementation consequences:** Durably replay identical keyed creates for at least 24 hours; GET-reconcile edits/deletes; preserve newer typing and never resurrect IDs.
- **Verify:** Drop responses before/after commit and restart; verify one create and truthful editor state.

<a id="ep-07"></a>

## EP-07 — Retained data is never silently replaced

- **Source:** [Precise definition](self-hosting.md#persistent-storage-contract).
- **Rationale:** An empty fresh database can disguise lost storage.
- **Implementation consequences:** Retain all of /data including sidecars, require marker and database after explicit initialization, enforce one owner and compatible schemas.
- **Verify:** Test wrong/missing volume, second instance, incompatible schema and intact-volume replacement.

<a id="ep-08"></a>

## EP-08 — Untrusted rendering and explicit access boundary

- **Source:** [Precise definition](writing-notes.md#safe-preview-contract).
- **Rationale:** Markdown from any client is untrusted; safe rendering is separate from network access.
- **Implementation consequences:** Disable raw HTML and sanitize output; images remain inert; explicit safe links only. Default loopback, no built-in auth, exact CORS origins.
- **Verify:** Assert no execution or automatic remote fetch; reject disallowed actual-origin writes; review deployment exposure.

<a id="ep-09"></a>

## EP-09 — Bound failure recovery

- **Source:** [Precise definition](self-hosting.md#health-shutdown-and-bounded-recovery).
- **Rationale:** Unbounded retries obscure faults and multiply writes.
- **Implementation consequences:** Use 5-second mutations, at most three transaction attempts, 2-second aggregate busy wait; no automatic browser writes; bounded restarts and shutdown.
- **Verify:** Measure lock/full-disk/shutdown deadlines and record retry counts.

<a id="ep-10"></a>

## EP-10 — Keep user state visible and accessible

- **Source:** [Precise definition](writing-notes.md#content-and-state-model).
- **Rationale:** Users need to know what is saved and retain control of destructive actions.
- **Implementation consequences:** Use text states, labeled controls, keyboard access, preserved focus/selection, explicit discard/delete and distinct empty/error views.
- **Verify:** Keyboard and screen-reader checks plus delayed-response/navigation tests.

<a id="ep-11"></a>

## EP-11 — Reproducible delivery needs explicit decisions

- **Source:** [Precise definition](README.md#remaining-decisions-and-implementation-gates).
- **Rationale:** Unselected technology and unmeasured capacity must not become promises.
- **Implementation consequences:** Record backend, dependencies, migrations, initialization, registry, versions, architectures, licensing and capacity decisions before their dependent work.
- **Verify:** Review decision records, clean builds and tested digest/version evidence.

<a id="ep-12"></a>

## EP-12 — Operation instructions are release artifacts

- **Source:** [Precise definition](self-hosting.md#flow-8--deploy-and-start).
- **Rationale:** A deployable image is insufficient without safe initialization and reuse instructions.
- **Implementation consequences:** Document Portainer CE prerequisites, retained external volume, startup/recovery errors and limitations; no pretend working commands.
- **Verify:** A fresh operator follows the guide on disposable storage and repeats intact-volume replacement.

<a id="ep-13"></a>

## EP-13 — Acceptance evidence gates release

- **Source:** [Precise definition](self-hosting.md#measurable-acceptance-scenarios).
- **Rationale:** A task list is not proof of a working application.
- **Implementation consequences:** Map every source scenario to an owner task and collect reproducible test evidence before releasing.
- **Verify:** Audit the traceability matrix and fail release for missing or failed mandatory scenarios.
