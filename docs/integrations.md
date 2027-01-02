# Integrations through the notes API

Status: proposed v1 product contract for flow 7. All paths, payloads, settings and examples below describe the intended implementation, not live endpoints. API implementation language remains undecided.

## Scope and boundary

An external client can discover, list, read, create, edit and permanently delete notes without using the web app. The web app, preferably React/TypeScript, consumes exactly the same HTTP contract. It owns editing, sanitized Markdown live preview and interaction state; the separate API owns validation, concurrency, persistence and resource links. Clients never open SQLite directly or depend on server source code, HTML pages or UI routes. The only exception is the `view` and `view-plain` relations below: they point at UI routes for people opening a note in a browser. They are not integration contracts, and integration logic must not follow them.

A single Dockerfile must produce a runnable image containing the API and built web app. Separate API and web-app boundaries do not require separate containers: the default deployment can serve the app at `/` and route `/api/` to the API on the same origin. A separately hosted frontend uses a configured API entry URL and the CORS policy below. One-button deployment must provision and mount a persistent directory for SQLite, including its journal/WAL files, outside the replaceable container layer. Success is acknowledged only after the database transaction commits. Container replacement with the same volume preserves notes; a single instance does not provide high availability or protection against lost disks. There is no backup/restore feature.

There is no built-in authentication, user account, API token, tenant or permission model. Anyone who can reach the API can read and change all notes. Operators must restrict network reachability or supply an external access gateway when required. CORS is a browser policy, not authentication. This contract does not add attachments, provider-specific connectors, webhooks, batch mutations or real-time synchronization.

## Entry point and representations

The only configured starting URL is `https://notes.example.test/api/`. The hostname is illustrative. Discovery returns `200`, `Content-Type: application/json`:

```json
{
  "apiVersion": "1",
  "links": [
    {"rel": "self", "href": "/api/", "method": "GET"},
    {"rel": "notes", "href": "/api/v1/notes", "method": "GET"},
    {"rel": "create-note", "href": "/api/v1/notes", "method": "POST"}
  ]
}
```

`links` is the v1 HATEOAS format. Each link has a relation name, URI reference and HTTP method. Clients resolve `href` against the URL of the response, using the configured public origin; v1 supports origin-root deployment only. Clients follow links instead of constructing resource paths. They still implement the documented request schemas and relation semantics: this is not an arbitrary form-description protocol. Unknown response fields and unknown relations are ignored. Known required fields missing from a response are a protocol error. Clients should refuse unexpected cross-origin links unless that destination is explicitly trusted.

| Relation | Appears on | Meaning |
| --- | --- | --- |
| `self` | Entry, collection, note | Retrieve this representation |
| `notes` | Entry | Browse first page |
| `create-note` | Entry, collection | Create one note using POST |
| `item` | Collection | Retrieve one listed note |
| `collection` | Note | Return to the first page |
| `edit` | Note | Replace editable fields using PUT |
| `delete` | Note | Permanently delete using DELETE |
| `first` | Collection | Restart traversal |
| `next` | Collection, when more items exist | Retrieve the next page unchanged |
| `view` | Note | For people: open the note's rendered Markdown in a browser (`GET /notes/{id}/view`, HTML). Not for integrations. |
| `view-plain` | Note | For people: open the saved Markdown source as plain text (`GET /notes/{id}/view/plain`). Not for integrations. |

The `view` and `view-plain` relations are not a sharing feature. They create no link secret, expiry or access control: anyone who can reach the instance can already read every note through the API. Do not publish these addresses as if they were restricted. Their exact behaviour is in [the API reference](api/README.md#note-views).

These are contract-defined relation names. Links describe available operations, not an authorization decision. JSON bodies use UTF-8. Requests with bodies require `Content-Type: application/json`; clients request `Accept: application/json` and also handle `application/problem+json` errors. API responses use `Cache-Control: no-store`; conditional reads and `304` are outside v1. Breaking changes require a new major API path; compatible additional response fields do not.

## Resources and methods

| Resource | Method | Successful response |
| --- | --- | --- |
| `/api/` | GET | `200`, discovery |
| `/api/openapi.json` | GET | `200`, OpenAPI 3.1 description (`service-desc` link) |
| `/api/docs` | GET | `200`, HTML page linking to the description (`service-doc` link) |
| `/api/v1/notes?limit=50` | GET | `200`, paginated summaries |
| `/api/v1/notes` | POST | `201`, full note, `Location` and `ETag` |
| `/api/v1/notes/{id}` | GET | `200`, full note and `ETag` |
| `/api/v1/notes/{id}` | PUT | `200`, full updated note and new `ETag` |
| `/api/v1/notes/{id}` | DELETE | `204`, empty body |
| API resources | OPTIONS | `204`, supported methods and applicable CORS headers |

Unsupported methods, including PATCH, return `405` with `Allow`. Collection GET accepts only `limit` and `cursor`; unsupported query parameters return `400`. Search and folder navigation use the additional resources below; the unfiltered integration listing keeps its immutable creation order.

Full note example, with HTTP header `ETag: "n_01-r1"`:

```json
{
  "id": "n_01",
  "folderId": null,
  "title": "Shopping",
  "content": "# Shopping\n\n- Tea\n",
  "createdAt": "2027-01-01T12:00:00Z",
  "updatedAt": "2027-01-01T12:00:00Z",
  "links": [
    {"rel": "self", "href": "/api/v1/notes/n_01", "method": "GET"},
    {"rel": "collection", "href": "/api/v1/notes", "method": "GET"},
    {"rel": "edit", "href": "/api/v1/notes/n_01", "method": "PUT"},
    {"rel": "delete", "href": "/api/v1/notes/n_01", "method": "DELETE"}
  ]
}
```

IDs are opaque, server-generated, immutable and never reused. Timestamps are server-generated UTC RFC 3339 values; clients must not use their precision as revision checks. Title is plain text, content is Markdown source (not rendered HTML). The server trims title edges and substitutes `Untitled note` for a blank title. It preserves Markdown source, allowing LF line-ending normalization. Clients disable raw HTML and sanitize generated markup, using the [writing definition](writing-notes.md) for links and inert images. Duplicate titles are allowed.

POST and PUT require these text fields (POST also permits folderId as defined below):

```json
{"title": "Shopping", "content": "# Shopping\n\n- Tea\n"}
```

PUT is full replacement of editable fields, never a partial update. Missing, null, non-string, read-only or unknown fields are rejected. `title` must be single-line and, after trimming and blank-title substitution, at most 200 Unicode code points. `content` may be empty and is limited to 1,048,576 UTF-8 bytes. The entire encoded request body is limited to 2,097,152 bytes (including JSON escaping). Exceeding the transport body limit returns `413`; field violations return `422`. No silent truncation occurs; the response returns the canonical title. Malformed JSON or duplicate object keys return `400`. Validation and mutation are atomic: an invalid request changes nothing.

Deletion is permanent, with no trash, undo or restore endpoint. Subsequent reads return `404`; deleting an already absent note also returns `404`.

## Folder and search boundary

The web app must implement flows 4–6 through this same public API. Their behavioral rules are in [organizing notes](organizing-notes.md). The following extends the core CRUD contract; these are requirements, not implemented endpoints.

- Discovery also includes `folders` (GET `/api/v1/folders`), `create-folder` (POST that collection), and `search` (GET `/api/v1/search`). Folder representations expose `self`, `edit`, `delete`, and `notes`; collection navigation exposes `first`, `next`, and `item` as applicable. Search accepts a URL-encoded `q` parameter on the discovered URL; its self/next links retain the query.
- Folder POST/PUT bodies are exactly `{ "name": "Work" }`. Names trim edges, use Unicode case folding for uniqueness, and reject blank/reserved names. Set a 200-code-point name limit. Folders have immutable IDs and strong ETags; PUT/DELETE require If-Match. Duplicate names or deleting a nonempty folder return `409`. Missing resources return `404`. Keyed folder creation follows the same 24-hour create rules, scoped separately from notes.
- GET `/api/v1/folders/{id}/notes` lists members. GET `/api/v1/search?q=...` searches saved titles and Markdown using the literal Unicode case-folded substring rules. An empty query returns All notes. GET `/api/v1/search?scope=unfiled` returns Unfiled. `scope` is optional and only accepts `all` (default) or `unfiled`; normal UI search always uses `all`. Discovery exposes an `unfiled` link to this view.
- Full notes and summaries include `folderId` (null for Unfiled). POST accepts optional `folderId`, default null. PUT replaces title/content and preserves membership; a separate `move` link (PUT `/api/v1/notes/{id}/folder`, body exactly `{ "folderId": null }` or a folder ID) changes only membership, requires the note ETag, and advances its revision and updatedAt. All changes validate membership atomically; a missing target returns `404`, not implicit folder creation. Key equality on note creation includes the supplied folderId, with omission equivalent to null.
- Folder/search lists support limit/cursor with the same bounds as notes. Folder lists use case-folded name then ID; UI note/search lists use updatedAt descending then ID ascending. Cursors include their query/filter/order values; reject mismatched context with `400`. These mutable lists are not snapshots: concurrent moves, edits, or renames may cause repeats or omissions; deduplicate IDs and refresh after mutations. The core notes listing retains createdAt ascending ordering for integration traversal.
- All note results carry a self link; search results also include a plain-text excerpt when a body match exists. Missing-note errors include a `collection` navigation link without deleted content. Mutation responses and errors use the same commit, concurrency, retry and storage guarantees as core CRUD.
- Acceptance: a client using only discovery and returned links can create a folder, create a note in it, find the note by body text, move it to Unfiled, and remove the now-empty folder. Competing moves/edits reject stale revisions; nonempty removal changes nothing. Web and API clients observe identical membership and search results after reload.

## Pagination

`limit` is an integer from 1 to 100, default 50; invalid values return `400`. Collection summaries contain `id`, `title`, `createdAt`, `updatedAt` and a `self` link, but omit Markdown content. Read the individual note before editing to obtain its current ETag.

```json
{
  "items": [
    {
      "id": "n_01",
      "folderId": null,
      "title": "Shopping",
      "createdAt": "2027-01-01T12:00:00Z",
      "updatedAt": "2027-01-01T12:00:00Z",
      "links": [{"rel": "self", "href": "/api/v1/notes/n_01", "method": "GET"}]
    }
  ],
  "links": [
    {"rel": "self", "href": "/api/v1/notes?limit=1", "method": "GET"},
    {"rel": "first", "href": "/api/v1/notes?limit=1", "method": "GET"},
    {"rel": "next", "href": "/api/v1/notes?limit=1&cursor=opaque-example", "method": "GET"},
    {"rel": "item", "href": "/api/v1/notes/n_01", "method": "GET"},
    {"rel": "create-note", "href": "/api/v1/notes", "method": "POST"}
  ]
}
```

Order is immutable `(createdAt ASC, id ASC)`, with ID as the tie-breaker. Use keyset pagination, not offsets. A cursor records the last returned ordering key and page size; follow `next` as supplied. Invalid cursors or a conflicting explicit limit return `400`. Cursors survive restarts and deletion of the boundary note; they are opaque and are not credentials. Omit `next` on the last page. An empty collection has `items: []` and no `next`; no total count is promised.

Traversal is not a snapshot: later creates may appear, deleted notes disappear, and edits may change summaries between requests. Immutable ordering prevents edits from moving an existing note across pages. Clients needing a refreshed view restart at `first` and deduplicate by ID; this listing is not a backup or lossless change feed.

## Concurrency and retries

Each note representation has a strong, opaque ETag identifying its current revision. Every successful PUT advances the revision, even when the text is unchanged. PUT and DELETE require `If-Match` with exactly the strong ETag returned by the most recent individual GET or successful write. Missing preconditions return `428`; wildcard, weak or multiple tags are rejected with `400`. A valid but stale tag returns `412`; a missing note returns `404`. Revision comparison and write happen in the same transaction, preventing two clients from silently overwriting each other.

On `412`, retrieve the note again, preserve the local draft, and ask the user to reconcile or have the external integration explicitly resolve the conflict. Do not silently fetch a new tag and replay a stale overwrite. A missing note must not be recreated implicitly.

POST requires `Idempotency-Key`, an opaque client-generated unique value of 16–128 ASCII letters, digits, hyphens or underscores. Missing/invalid keys return `400`. Persist the key, exact decoded title/content values and effective folderId, created resource reference and original `201` response (body, Location and ETag) atomically with the note. Keys are scoped to POST notes on this instance and retained for at least 24 hours, surviving restart. During retention, a repeated key with the same field values (including effective folderId) replays the original response without a second insert; different values return `409`. JSON whitespace and object-key order do not change equality. Concurrent equal requests serialize into one creation; a busy database may instead return `503` without a second creation. Replayed responses can describe an older revision or a since-deleted note: GET the Location for current state; never recreate it from a replay. After retention expires, deduplication is not guaranteed, so clients must stop automatic POST retries after 24 hours from their first attempt.

| Situation | Client action |
| --- | --- |
| GET transport failure, `502`, `503`, `504` | Retry with bounded exponential backoff and jitter |
| POST timeout or retryable failure | Retry the identical payload with the same key, within retention |
| PUT timeout after possible commit | GET current note; compare desired content and revision, reconcile rather than blindly overwrite |
| DELETE timeout after possible commit | GET; `404` means desired absence, otherwise reconcile before retrying with the original tag |
| `400`, `413`, `415`, `422`, `428` | Correct request; do not retry unchanged |
| `409`, `412` | Resolve key misuse or revision conflict; do not automatically overwrite |
| `500` | Surface failure; reconcile ambiguous writes before any retry |

External clients may use at most three automatic retries for eligible GETs and identical keyed creates within retention, starting at roughly one second and doubling, with jitter. The web editor uses explicit user-triggered write retries only. Updates and deletes always reconcile first. Honor `Retry-After` when present. A failed network response does not prove the mutation failed. SQLite contention returns `503 database_busy` with `Retry-After: 1`; unavailable storage returns `503 storage_unavailable`; full disks return `507 storage_full`. Follow the [hosting budgets](self-hosting.md): 5-second mutation deadline, at most three transaction attempts, and 2 seconds aggregate busy wait. Only confirmed rollback after transient contention permits a transaction retry. Never acknowledge success on a failed commit. A restart may interrupt requests; client reconciliation handles uncertain outcomes. Logs identify requests without recording note contents or exposing storage paths in responses.

## Errors

Errors use `Content-Type: application/problem+json` and the actual HTTP status. `type` is `about:blank` in v1; `code` is the stable machine-readable discriminator. `detail` is a safe human explanation, not a stack trace. `requestId` is an opaque diagnostic reference. `retryable` is a required boolean indicating whether later retry after recovery may help; it never authorizes blind write replay. `errors` is present only for field validation, with JSON Pointer field paths.

```json
{
  "type": "about:blank",
  "title": "Validation failed",
  "status": 422,
  "code": "validation_failed",
  "detail": "Correct the listed fields.",
  "requestId": "req-example",
  "retryable": false,
  "errors": [{"pointer": "/title", "code": "too_long", "message": "Use at most 200 title code points."}]
}
```

| Status | Example code | Meaning |
| --- | --- | --- |
| 400 | `invalid_request` | Malformed JSON, query, cursor or required key/tag format |
| 403 | `origin_not_allowed` | Supplied browser Origin is not allowed |
| 404 | `not_found` | Unknown route or missing/deleted note |
| 405 | `method_not_allowed` | Unsupported HTTP method; include Allow |
| 406 | `not_acceptable` | Requested success representation is unsupported |
| 409 | `idempotency_conflict` | Retained key reused for different values |
| 412 | `revision_conflict` | If-Match does not match current revision |
| 413 | `body_too_large` | Encoded request exceeds size limit |
| 415 | `unsupported_media_type` | Body is not application/json |
| 422 | `validation_failed` | Well-formed JSON violates note schema |
| 428 | `precondition_required` | Missing If-Match on edit/delete |
| 500 | `internal_error` | Unexpected or non-recoverable failure |
| 503 | `database_busy`, `storage_unavailable`, `temporarily_unavailable` | Bounded contention, unavailable storage, or shutdown; retry after recovery |
| 507 | `storage_full` | Disk full; free space before retrying |

Proxies may return non-JSON errors or `502`/`504`. Clients must check status and content type before parsing and show a useful connection error rather than crashing. No built-in login redirect or `401` flow is defined; an operator's external gateway may add its own requirements.

## CORS configuration

Default deployment uses one origin and enables no additional cross-origin access. Proposed setting `PAPERCLIP_CORS_ALLOWED_ORIGINS` is a comma-separated list of exact origins including scheme and non-default port, for example `https://notes-ui.example.test,http://localhost:5173`. Empty means no extra origins. Validate configuration at startup; reject wildcards, paths and `null`. The public API origin is also allowed; never infer the trusted origin solely from arbitrary incoming forwarding headers.

For an allowed Origin, return that exact value as `Access-Control-Allow-Origin`, `Vary: Origin`, and expose `ETag, Location, Retry-After`. Valid preflight responses use `204`, allow `GET, POST, PUT, DELETE, OPTIONS`, and allow `Content-Type, If-Match, Idempotency-Key, Accept`. Do not enable `Access-Control-Allow-Credentials`; browser clients use `credentials: "omit"`. Apply CORS headers to errors as well as success. For disallowed Origin (including literal `null`), reject preflight and actual API requests with `403`, omit allow-origin, and make no mutation. Requests with no Origin, such as command-line clients, remain supported. This does not restrict non-browser access; network access controls remain essential for an unauthenticated app.

## Minimal end-to-end integration: flow 7

This Python standard-library example is a proposed client, not API implementation or a live test. Once an implementation exists, configure `PAPERCLIP_API_ENTRY` to its discovery URL. Run only against disposable notes: the example creates, edits and deletes its own note. It follows relation links, captures ETags and supplies a create retry key. For clarity it stops on errors; production clients implement the retry and conflict handling above.

```python
import json
import os
import urllib.request
import uuid
from urllib.parse import urljoin

entry = os.environ["PAPERCLIP_API_ENTRY"]

def request(url, method="GET", body=None, headers=None):
    h = {"Accept": "application/json"}
    h.update(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=10) as response:
        raw = response.read()
        return (json.loads(raw) if raw else None), response.headers

def follow(document, rel, base):
    link = next(link for link in document["links"] if link["rel"] == rel)
    return urljoin(base, link["href"]), link["method"]

root, _ = request(entry)
listing_url, method = follow(root, "notes", entry)
page, _ = request(listing_url, method)
print("First page:", [note["title"] for note in page["items"]])
create_url, method = follow(root, "create-note", entry)
key = str(uuid.uuid4())  # persist with payload before retryable submission
created, headers = request(create_url, method,
    {"title": "Integration example", "content": "# Hello\n"},
    {"Idempotency-Key": key})
note_url = urljoin(create_url, headers["Location"])
note, headers = request(note_url)
edit_url, method = follow(note, "edit", note_url)
updated, headers = request(edit_url, method,
    {"title": note["title"], "content": "# Hello\n\nEdited through the API.\n"},
    {"If-Match": headers["ETag"]})
delete_url, method = follow(updated, "delete", edit_url)
request(delete_url, method, headers={"If-Match": headers["ETag"]})
print("Example note deleted.")
```

## React/TypeScript consumption

Configure the discovery URL at deployment, defaulting to `/api/` on the app origin. Use fetch with omitted credentials and a small API adapter for typed discovery, link arrays, note summaries, full notes and problem responses. Types are client-owned descriptions of JSON, not a dependency on a chosen backend language. Validate required response fields at runtime and resolve links using the response URL.

Keep the note's last successful ETag alongside the editable draft. Preserve unsaved Markdown on request failure; only show saved state after a successful response. Serialize saves per note, retaining any newer edits made while a save is in flight. There is no autosave in v1. On `412`, stop the write and present local and remote content for reconciliation. Confirm permanent deletion in the UI. Render live preview locally with the same safe Markdown rules used for saved notes. Use cursor links for list loading, and invalidate stale list summaries after mutations. No privileged frontend-only API or direct database access exists.

## Acceptance scenarios

These scenarios are acceptance requirements for future implementation, not completed application tests.

1. **Discovery:** Given only the entry URL, a client follows `notes` and `create-note`; all returned links resolve under the configured public origin. Unknown extra fields do not break it.
2. **CRUD:** Create valid Markdown with a unique key → `201` plus Location/ETag; GET returns identical source; PUT with that tag returns updated text/new tag; DELETE with the new tag returns `204`; later GET returns `404`.
3. **Validation:** Missing title, null content, unknown fields and oversized content return the documented errors with no insertion or partial update. Empty content is accepted; blank titles become `Untitled note` and title edges are trimmed. Invalid JSON and unsupported content types are distinguished.
4. **Pagination:** With more notes than the limit, following `next` visits existing unchanged notes once in ordering-key order; the final page omits `next`. Empty collections, bad cursors, tied timestamps and deletion of a cursor boundary are covered. Concurrent changes obey the documented non-snapshot behavior.
5. **Lost update:** Two clients read one tag; the first edit succeeds, the second gets `412` and leaves the first edit intact. Missing If-Match returns `428`; stale deletion cannot remove a newer edit.
6. **Create retry:** Simulate loss of a `201` response, restart the API, then retry the same key and values within 24 hours: only one note exists and the original response is replayed. Different values with that key return `409`. Concurrent equal submissions cannot duplicate notes.
7. **Ambiguous edit/delete:** Drop a success response. Reconciliation GET confirms the new content or absence without overwriting another revision or recreating a deleted note.
8. **Browser access:** Allowed frontend origin passes preflight, reads ETag/Location and edits successfully. Disallowed origin cannot mutate even on an actual request; no-origin command-line CRUD still works. Credentialed cross-origin requests are not enabled.
9. **Persistence and failures:** Replace the container while retaining the mounted SQLite directory; notes and retained create keys survive. Failed database commits never produce success. Storage contention is bounded and produces retryable errors. Disk loss is not represented as recoverable without backups.
10. **Frontend boundary:** React uses only these resources, preserves drafts through failed saves/conflicts and renders untrusted Markdown safely. An independent external client can complete the same CRUD cycle without loading the web app.

The README is consolidated separately; this document follows the agreed v1 scope where the initial concept README differs.
