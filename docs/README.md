# PaperClip v1 product definition

PaperClip is a small, self-hosted notes app for writing Markdown, organizing notes, finding saved information, and integrating with other tools. It is inspired by the simplicity of a personal notebook, not the full Notion feature set.

**Status: implemented, not yet released.** The repository contains the API, SQLite schema, web app, Dockerfile, Portainer template and automated tests described here. This document consolidates the four detailed definitions and replaces the original concept README's authentication, backup and deferred-integration assumptions.

## Scope and chosen defaults

| Area | First-version decision |
| --- | --- |
| Writing | Separate single-line title and Markdown body; explicit Save and Ctrl/Cmd+S; no autosave. Trim title edges; blank becomes `Untitled note`; duplicate titles and empty bodies are valid. |
| Limits | Canonical title and folder name: 200 Unicode code points; Markdown: 1,048,576 UTF-8 bytes; encoded JSON request: 2,097,152 bytes. Reject excess, never truncate. |
| Preview | Local live preview with raw HTML disabled and generated markup sanitized. Safe explicit links, inert images, no automatic external-resource fetching. Stable same-origin note links are allowed. |
| Organization | Flat folders, zero or one folder per note; All notes and Unfiled views; empty-folder removal only. Stable IDs/URLs survive renaming and moving. |
| Search | Global literal substring of saved title or Markdown, trimmed query and Unicode case folding; no regex, fuzzy search or indexing of unsaved text. |
| Saving | SQLite atomic transactions; acknowledge only committed content. ETag/If-Match prevents silent overwrites. Keyed creation deduplicates for at least 24 hours; uncertain edits reconcile through GET. |
| Architecture | Separate REST API with HATEOAS and web app, preferably React/TypeScript. One production API process serves built web assets at `/`, API at `/api/`, on port 8080. API language remains undecided. |
| Packaging | One root Dockerfile produces one runnable image. A project-maintained Portainer Community Edition stack template is the one-button target after documented prerequisites. These artifacts remain to be built. The local Docker Compose stack (`compose.yaml`) is for local use and testing only, not a production path. |
| Storage | `/data/paperclip.sqlite3`, with the entire `/data` directory on retained local named volume `paperclip-data`, including SQLite sidecars. One instance, one host, one database. |
| Access | No built-in authentication, accounts, API tokens or per-user permissions. Default loopback binding; private network exposure is explicit. Anyone who reaches the API can read/change all notes. CORS is not access control. |
| Reliability | Bounded contention/restarts, readiness based on database read/write health, orderly shutdown, explicit errors and recovery using intact retained storage. No high availability or protection against lost disks. |
| Follow-on features | Nine features accepted on 2027-01-02, not part of version 1. Each is limited by [decision 0003](decisions/0003-follow-on-features.md). Observability and MCP may add dependencies; MCP is the only provider-specific connector allowed. |

Out of scope: application backup/restore, trash, undo/history, nested folders, tags, attachments, advanced databases, real-time collaboration, offline write queues, browser draft recovery, provider-specific connectors except MCP (see [decision 0003](decisions/0003-follow-on-features.md)), webhooks and replication. An external access gateway may protect a deployment, but does not become a built-in app feature.

## Main flows

### 1. Create

- **Actor:** note author.
- **Trigger:** choose New note from All notes, Unfiled or a folder, including an empty collection.
- **Happy path:** open an unsaved local draft; enter title/body; Save one snapshot; receive committed note, stable URL and revision; show it in the originating collection. Inherit an open folder, otherwise start Unfiled.
- **Failure cases:** collection loading failure is not an empty store; validation/storage errors preserve the draft; repeated clicks submit once; lost creation response reuses the identical key and payload within retention. Do not blindly create again after the 24-hour retry window.
- **Acceptance criteria:** opening a draft creates no row; blank fields save as an empty `Untitled note`; duplicate titles get different IDs; a lost-response retry within retention creates exactly one note; edits typed during Save remain unsaved.
- **Detail:** [Writing: creation and C1–C6](writing-notes.md#flow-1--create-a-note), [creation retry contract](integrations.md#concurrency-and-retries).

### 2. Edit/preview

- **Actor:** note author.
- **Trigger:** open a note or continue a new draft and type Markdown.
- **Happy path:** load source/revision, edit locally, and see the current buffer in live preview; use side-by-side views or switch labeled views on narrow screens. Support basic CommonMark formatting plus tables, strikethrough and read-only task lists.
- **Failure cases:** unsafe markup cannot execute; remote images remain inert; malformed Markdown stays editable; rendering failure displays an error without replacing source or preventing saving. Load failure never opens a blank replacement.
- **Acceptance criteria:** a 10 KiB body previews within 300 ms after ordinary typing pauses; disconnected editing still previews without claiming persistence; safe rendering performs no automatic remote fetch; changing views preserves text/selection and changing a heading does not rename the note.
- **Detail:** [Writing: preview and E1–E7](writing-notes.md#flow-2--edit-markdown-with-live-preview).

### 3. Save/reopen

- **Actor:** note author.
- **Trigger:** select Save/Ctrl/Cmd+S or reopen a stable note URL.
- **Happy path:** submit an immutable snapshot conditionally against its revision; atomically commit; show Saved only for the acknowledged buffer; reopen by fetching current saved source. For unsaved navigation, offer Stay, Save and leave, or Discard and leave.
- **Failure cases:** errors retain buffer/baseline; uncertain writes require reconciliation; competing writers cause a comparison and explicit resolution, never force overwrite; deletion elsewhere does not resurrect an ID. Browser closure can lose unsaved edits despite warnings.
- **Acceptance criteria:** Unicode and Markdown round-trip with only documented LF normalization; newer typing survives an older save response; two tabs cannot silently overwrite; failed Save and leave stays in the editor; saved notes survive restart and container replacement with the same volume.
- **Detail:** [Writing: saving and S1–S10](writing-notes.md#flow-3--save-and-reopen-a-note), [API concurrency](integrations.md#concurrency-and-retries).

### 4. Organize

- **Actor:** note author.
- **Trigger:** create/rename a folder, choose a note's folder, or remove an empty folder.
- **Happy path:** use flat folders alongside All notes/Unfiled; confirm a move; persist membership and update location while keeping the note open; rename without changing identities; confirm removal of an empty folder.
- **Failure cases:** reject blank, reserved, oversized or case-folded duplicate folder names; refuse nonempty removal; retain confirmed state on failed writes; reconcile uncertain results; stale moves fail revision checks.
- **Acceptance criteria:** a folder-created note belongs there once; moving preserves body and URL; moves count as modifications; empty removal deletes no notes; saved memberships survive container replacement.
- **Detail:** [Organization rules](organizing-notes.md#flow-4--organize-notes-in-flat-folders), [shared API resources](integrations.md#folder-and-search-boundary).

### 5. Search/open

- **Actor:** note author.
- **Trigger:** submit a query with Enter or Search, or follow a stable note URL.
- **Happy path:** search all saved titles/bodies across folders; show matching notes once, newest-modified first with stable ID tie-breakers; open in the editor; retain query and list position for return. Blank search returns All notes.
- **Failure cases:** preserve query on failed search and offer Retry; distinguish no results from errors/loading; a deleted result opens a missing-note page with navigation, never a replacement note.
- **Acceptance criteria:** title/body matches both work, `Straße` matches `STRASSE`, punctuation is literal, unsaved text is absent, clear search restores All notes, and direct URLs work without prior search.
- **Detail:** [Search behavior and acceptance scenarios](organizing-notes.md#flow-5--search-and-open-notes), [API search boundary](integrations.md#folder-and-search-boundary).

### 6. Delete

- **Actor:** note author; an integration performs the equivalent explicit API operation.
- **Trigger:** choose Delete note and confirm Delete permanently.
- **Happy path:** identify the note, warn of permanent deletion and unsaved-edit loss, default focus to Cancel, then conditionally delete only after confirmation. Remove it from lists/search and return to the originating context; preserve its folder and other notes.
- **Failure cases:** cancellation changes nothing; stale revisions cannot delete newer content; timeout requires a fresh read and reconfirmation if still present; missing notes are not recreated. Existing links become missing-note pages without rewriting source notes.
- **Acceptance criteria:** Cancel/Escape preserves edits; successful deletion removes fresh retrieval/search results; deleting a last note leaves its folder; old identities are never reused. No trash, restore or forensic-erasure guarantee exists.
- **Detail:** [Deletion, references and scenarios](organizing-notes.md#flow-6--delete-a-note-with-explicit-confirmation), [API preconditions](integrations.md#concurrency-and-retries).

### 7. Integrate via API

- **Actor:** external integration developer/client.
- **Trigger:** configure the discovery entry URL to read or mutate notes without the web app.
- **Happy path:** GET discovery; follow named HATEOAS relations to list/read/create/edit/delete; send documented JSON, Idempotency-Key for creation and If-Match for mutations; follow cursor links; use the same resources as the web app, including folders/search.
- **Failure cases:** structured validation/errors distinguish invalid input, stale revisions, missing resources and storage failure; non-JSON proxy failures are handled; bounded retry/reconciliation prevents duplicate creates and stale overwrites. Default CORS allows no extra origins.
- **Acceptance criteria:** the documented client completes CRUD using returned links; retained create keys survive restart; competing updates get `412`; missing preconditions get `428`; pagination respects its documented non-snapshot behavior; permitted browser origins work and disallowed origins cannot mutate.
- **Detail:** [Full API contract and example](integrations.md), [API acceptance scenarios](integrations.md#acceptance-scenarios).

### 8. Deploy/start

- **Actor:** self-hosting operator.
- **Trigger:** first deployment on a prepared Docker host with Portainer and writable local storage.
- **Happy path:** install/select the project template, choose a tested image digest, private binding, retained volume and explicit first-use initialization; one Deploy the stack action starts the single image. Validate storage/schema/assets; become ready after committed database read/write checks; create and reopen a smoke-test note.
- **Failure cases:** fail clearly on invalid configuration, wrong/missing initialized volume, permissions, incompatible schema or second instance. Never silently initialize replacement storage. Portainer's login does not protect the notes app.
- **Acceptance criteria:** one Dockerfile builds API and web assets into one runnable image; one deployment action works after prerequisites; normal startup becomes ready within 30 seconds on the stated test fixture, excluding download/build; the guide identifies volume, logs, version and access boundary.
- **Detail:** [Packaging, deployment and prerequisites](self-hosting.md#flow-8--deploy-and-start), [hosting acceptance fixture](self-hosting.md#measurable-acceptance-scenarios).

### 9. Restart/recover

- **Actor:** operator, with note authors observing save/connectivity state.
- **Trigger:** planned restart/container replacement, process crash, storage fault or lost connection.
- **Happy path:** stop/drain the old instance, retain the complete volume, restart the same or schema-compatible image, allow SQLite transaction recovery, verify readiness and prior saved notes, then resume editing. Reconcile uncertain client writes before another mutation.
- **Failure cases:** disk full returns `507`; bounded contention returns `503`; inaccessible/corrupt storage remains unready without destructive repair. Do not remove sidecars, run parallel instances or imply unsaved browser drafts survive crashes. Lost/corrupt disks may be unrecoverable without backups.
- **Acceptance criteria:** acknowledged notes survive ten stop/start cycles and three replacements on intact storage; forced-kill mutations are whole or absent; shutdown exits within 20 seconds; mutations have a 5-second deadline and at most three transaction attempts; deployment allows at most three automatic failure restarts before diagnosis. Fault scenarios must be tested on disposable volumes.
- **Detail:** [Recovery and failure matrix](self-hosting.md#flow-9--restart-or-recover-after-failure), [health and bounded recovery](self-hosting.md#health-shutdown-and-bounded-recovery).

## Cross-document resolutions

These decisions apply to every client; the detailed documents have been aligned with them.

- The server canonicalizes blank/trimmed titles, so the UI and integrations share one rule. Limits are API-defined and surfaced in the editor.
- Saving is explicit. Only creates have durable replay keys; updates/deletes use conditional revisions plus a current read. Content equality proves current desired state, not the identity of the writer. The UI never retries writes automatically; integrations have bounded eligible retries.
- Raw HTML is disabled **and** generated preview markup is sanitized. Same-origin stable note links remain usable; images do not fetch automatically.
- Folder/search resources are part of the public API boundary. The immutable creation-order integration listing differs intentionally from newest-modified UI/search views; mutable views require deduplication/refresh during concurrent changes.
- Hosting and API use the same `storage_full`, `database_busy`, and `storage_unavailable` error meanings and bounded transaction policy. A response lost after commit is uncertain, not proof of failure.
- Separate API/web modules ship together in one image at the origin root. Subpath hosting is not promised. One-button means deployment after prerequisites, not automatic host provisioning.

## Requirements traceability

| User requirement | Covered flows | Detailed definition |
| --- | --- | --- |
| Simple self-hosted notes app; create/edit/save | 1, 2, 3 | [Writing](writing-notes.md) |
| Markdown editing and live preview | 2, 3 | [Writing](writing-notes.md) |
| Organize, find/open and delete | 4, 5, 6 | [Organization](organizing-notes.md) |
| Easy integrations; separate REST API with HATEOAS | 1, 3–7 | [API](integrations.md) |
| Preferred React/TypeScript frontend; API language undecided | 2, 7, 8 | [API boundary](integrations.md#scope-and-boundary) |
| SQLite persistence across restart/container replacement | 3, 4, 6, 8, 9 | [Storage contract](self-hosting.md#persistent-storage-contract) |
| One-button deployment; single Dockerfile/runnable image | 8 | [Deploy/start](self-hosting.md#flow-8--deploy-and-start) |
| Highly documented, resilient operation | 3, 7, 8, 9 | [API errors](integrations.md#errors), [hosting](self-hosting.md) |
| No built-in auth; external access boundary | 6, 7, 8 | [Operating boundary](self-hosting.md#scope-and-operating-boundary) |
| No backup/restore; no lost-disk or HA promises | 6, 8, 9 | [Recovery](self-hosting.md#flow-9--restart-or-recover-after-failure) |
| Define product only; distinguish requirements from implementation | All nine | This status notice and every detailed document's acceptance notice |

## Remaining decisions and implementation gates

The API language/framework, exact frontend dependencies, SQLite driver/schema/migration tooling, initialization command/interface, image registry/release automation, supported runtime versions/architectures, and measured capacity remain undecided. The licence is selected: MIT, in the repository `LICENSE`. React/TypeScript is a preference, not a selected dependency set. These decisions do not change the nine user flows or authorize implementation in this task.

Before a runnable release, implement and test all four documents' acceptance scenarios; validate Markdown renderer behavior, Unicode folding, keyboard access and status announcements, integration examples, concurrency, retained-volume replacement and injected failures. Publish the actual Dockerfile, pinned image, deployment template, first-use/reuse instructions, configuration reference, API examples and troubleshooting guide. The existing illustrative commands must not be advertised as working setup instructions until that validation passes.

## Operator deployment

The packaging (Dockerfile, Portainer CE stack file) is in the repository, but the image is not yet qualified. See the [operator deployment guide](deployment.md) for the procedure and its open gates.

## Engineering and implementation backlog

Read the [engineering principles](engineering-principles.md), [ordered implementation tasks](tasks/README.md) and [acceptance traceability](tasks/traceability.md). The traceability rows say which checks are verified; rows still marked pending have no passing run recorded.
