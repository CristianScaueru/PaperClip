# PaperClip API contract and independent client

Status: implemented in the API module (`api/`). Verified by `tests/test_api.py` and
`tests/test_integration_client.py`. Not yet verified against a built container image;
that belongs to [T21](../tasks/T21-release-verification.md).

This guide is for someone who wants to call PaperClip without the web app and without
touching SQLite. The example client lives in `examples/python_client/` and needs only
the Python standard library. Paths below are the ones the repository uses today. They
differ from the proposal in [T16](../tasks/T16-client-examples.md), which listed
`examples/`, `docs/api/` and `tests/integration-client/`.

## Start from the entry document

`GET /api/` returns the discovery document. Every later URL comes from a returned
`links` entry with a matching `rel` and method. Clients should not construct note or
folder paths by hand.

| rel | method | href | Purpose |
| --- | --- | --- | --- |
| `self` | GET | `/api/` | This document |
| `notes` | GET | `/api/v1/notes` | Notes, oldest first by `createdAt` |
| `create-note` | POST | `/api/v1/notes` | Create a note (keyed) |
| `folders` | GET | `/api/v1/folders` | Folders, by folded name |
| `create-folder` | POST | `/api/v1/folders` | Create a folder (keyed) |
| `search` | GET | `/api/v1/search` | Literal search across notes |
| `unfiled` | GET | `/api/v1/search?scope=unfiled` | Notes without a folder |
| `service-desc` | GET | `/api/openapi.json` | The OpenAPI 3.1 description of this API |
| `service-doc` | GET | `/api/docs` | A Swagger UI page for the description, with "Try it out" |

`apiVersion` is `"1"`. The entry document contains no data, so it is safe to poll.

## Machine-readable description

`GET /api/openapi.json` returns the OpenAPI 3.1 document for version 1 of the API. Its
description tells clients to start at `/api/` and follow `links`: the paths it lists are there
so that people and tools can see what exists, not so that clients can build URLs by hand.
`GET /api/docs` is a Swagger UI page that renders the document. It is served by the app
from files bundled in the image (`web/dist/swagger-ui/`), so it needs no other origin or container.

"Try it out" is on for every operation. Each request goes to the same instance that serves the
page, and it reads and changes your real notes. Nothing is simulated. The page asks for the headers that
the API requires before it sends a request:

- **Create** (POST) needs an `Idempotency-Key`: 16 to 128 characters from `A-Z a-z 0-9 _ -`. Type a new
  key for each new note or folder. Sending the same key and body again returns the first result and
  creates nothing new.
- **Edit, move, rename and delete** (PUT and DELETE) need `If-Match`. Copy the `ETag` response header
  from the last read or write of that resource, including the double quotes, for example
  `"n_0123…-r1"`. A stale value returns `412`; a missing one returns `428`.

For example, to create, edit and delete a note: run *Create a note* with a new key, copy the `ETag`
from the response headers and the `id` from the body, run *Edit a note* with that id and ETag, copy the
new `ETag`, then run *Delete a note* with it.

The page adds no access control. The API has no login, so anyone who can open `/api/docs` could already
send the same requests with `curl`; "Try it out" does not widen who can change notes. Restrict
network access at the network or reverse-proxy layer, as for the rest of the API (see
[self-hosting](../self-hosting.md)). Browser writes are checked against the configured origin: open the
page at the address in `PAPERCLIP_PUBLIC_ORIGIN` (or one listed in `PAPERCLIP_CORS_ALLOWED_ORIGINS`), or
writes from it return `403 origin_not_allowed`. The page sets `Accept: application/json` on its `/api`
requests, because Swagger UI would otherwise ask only for `application/problem+json` on a delete.

The page is the one exception to two rules. It answers `text/html` under `/api`, which the JSON-only
rule would otherwise refuse (`api/app.py` exempts `/api/docs` by path). It also carries a relaxed
Content-Security-Policy header, which is the only response in the app with that header:

```
default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

Compared with the strict header used everywhere else (`img-src 'none'`), one source changes:
`img-src` allows `data:` images. Swagger UI 5.36.0 draws its icons from `data:` URIs in its stylesheet, and
without this source three of them are refused. `style-src` stays `'self'`: expanding every operation in
Chromium with that policy produced no Content-Security-Policy violation, so the page does not need
`'unsafe-inline'`. Both checks were run in Chromium for LOC-76, and the negative control (`style-src 'none'`)
showed that violations are reported.

`script-src` stays `'self'` with no `'unsafe-eval'`, and there is no inline script: the configuration is
`/swagger-ui/swagger-init.js`. Nothing on the page names another origin. The configuration sets
`validatorUrl: null`, so the description is not sent to the public validator, and `connect-src` falls back
to `'self'`. The files are `/swagger-ui/swagger-ui.css`, `/swagger-ui/swagger-ui-bundle.js` and
`/swagger-ui/swagger-init.js`. They are copied into the image by `swagger/build.sh` from the versions pinned
in `swagger/package.json` and `swagger/package-lock.json` (swagger-ui-dist 5.36.0, Apache-2.0, with its
`LICENSE`). npm runs with `--ignore-scripts`. The relaxed header applies to `/api/docs` only; every other
page keeps the strict header, and `tests/test_swagger_ui.py` checks both.

The document is generated from the code by `api/openapi.py` when the service starts; there is no
hand-written copy. Paths, methods, path and query parameters, the `If-Match` and `Idempotency-Key`
headers, request bodies and responses come from the route table (`ROUTES`, `query_names` and
`body_kind` in `api/app.py`). The limits come from the constants in `api/contract.py` that the
validation code uses: 200 code points for a title or folder name, 1 MiB (1,048,576 bytes) of
Markdown, 2 MiB (2,097,152 bytes) per request, page size 1 to 100, and the id, ETag and key patterns.
Only the operation ids, tags and the sentences people read are kept by hand, in the `OPERATIONS`
table next to the generator.

Every served route needs an `OPERATIONS` entry, and every entry needs a served route. If they disagree,
generation fails with the list of routes to fix. CI runs this as a drift check,
`python -m api.openapi --check`, which also validates the document against OpenAPI 3.1. To read the
document without starting the service, run `python -m api.openapi`.

`tests/test_openapi.py` checks the generated document. It validates it against OpenAPI 3.1, compares
its paths and methods with the route table (`api/app.py`, plus the routes in `api/openapi.py`),
checks that adding a route or method without documentation fails generation, checks real responses
against the document, and checks that every operation has an example in `examples/http/`. The
validator and schema packages are test-only and listed in `requirements-test.txt`; CI installs them
and does not skip these tests.

## Resources

All JSON. Timestamps are UTC strings ending in `Z`.

- **Note**: `id` (`n_…`), `createdAt`, `updatedAt`, `title`, `folderId` (string or `null`),
  `content` (omitted in list and search results), `links`.
- **Folder**: `id` (`f_…`), `createdAt`, `updatedAt`, `name`, `links`.
- **Collection**: `items` (summaries, no `content`) and `links`.
  Search items also carry `excerpt`, and an `open` link to the note's web route.

Each resource's `links` contains `self`, `collection`, `edit` (PUT), `delete` (DELETE),
and for notes `move` (PUT, `/api/v1/notes/{id}/folder`). For folders it contains `notes`
(GET, the notes in that folder). Every note, full or summary, also carries `view` and
`view-plain` (see [Note views](#note-views)).

## Note views

`view` (GET `/notes/{id}/view`) and `view-plain` (GET `/notes/{id}/view/plain`) are for people
opening a note in a browser. They are not integration contracts and are not a sharing feature:
they add no access control, and anyone who can reach the instance can already read every note.

- `/notes/{id}/view` serves the web app shell (`text/html`). The view page shows only the rendered
  saved note with its title as the tab title. It reads the note through `GET /api/v1/notes/{id}`,
  the note's self path, built from the id in its own address. This is the one place a client
  builds a note path: the page cannot find its note without paging every note, and the entry
  document has no single-note link. Integrations should keep following `self` instead.
- `/notes/{id}/view/plain` serves `text/plain; charset=utf-8` with `X-Content-Type-Options: nosniff`.
  The body is the saved Markdown exactly as stored, byte-for-byte equal to the `content` field of
  `GET /api/v1/notes/{id}`. An empty note is an empty body. It reads storage directly and does not
  render Markdown.
- Unknown or deleted notes return `404`: `view` with the app shell, which shows its own "Note not
  found" message; `view-plain` with the usual problem document. Methods other than GET and HEAD return
  `405` with `Allow: GET, HEAD`.
- Both responses carry the same strict content security header as the web app.

## Writing

| Operation | Request | Success | Notes |
| --- | --- | --- | --- |
| Create note | `POST` `create-note` link, body `{title, content, folderId}` | `201`, `Location`, `ETag` | Requires `Idempotency-Key` |
| Create folder | `POST` `create-folder` link, body `{name}` | `201`, `Location`, `ETag` | Requires `Idempotency-Key` |
| Edit note | `PUT` `edit` link, body `{title, content}` | `200`, new `ETag` | Requires `If-Match` |
| Move note | `PUT` `move` link, body `{folderId}` | `200`, new `ETag` | Requires `If-Match`; `folderId` may be `null` |
| Rename folder | `PUT` folder `edit` link, body `{name}` | `200`, new `ETag` | Requires `If-Match` |
| Delete | `DELETE` `delete` link | `204` | Requires `If-Match`; deleted notes are not recoverable |

Headers:

- `Accept: application/json` (or `*/*`). Other types return `406`.
- `Content-Type: application/json` on POST and PUT. Other types return `415`.
- `Idempotency-Key`: 16 to 128 characters from `A-Z a-z 0-9 _ -`. Reusing a key with a
  different payload returns `409 idempotency_conflict`. Reusing it with the same payload
  returns the original `201` response and creates nothing new. Replays are kept
  indefinitely, which exceeds the 24-hour minimum.
- `If-Match`: exactly one strong ETag, copied from the last read or write of that resource.
  Missing returns `428`. Stale returns `412 revision_conflict`. A malformed value returns `400`.

Validation rules, enforced identically for every write:

- `title` and folder `name`: 1 to 200 Unicode code points after trimming; one line only
  (no CR, LF, VT, FF, NEL, LS or PS). A blank note title is stored as `Untitled note`.
  The names `All notes` and `Unfiled` are reserved, compared case-insensitively.
- `content`: valid Unicode, at most 1,048,576 UTF-8 bytes.
- Request body: at most 2 MiB (2,097,152 bytes), else `413`.
- Malformed JSON or duplicate keys return `400`. Missing, unknown or read-only fields and
  field-level rule failures return `422` with `errors[]`.

Folder names are unique case-insensitively. Deleting a folder that still contains notes
returns `409 folder_not_empty`. Move its notes first.

## Reading, pagination and search

- `limit`: integer 1 to 100, default 50. Anything else returns `400`.
- `cursor`: opaque. It is bound to the exact path and query it came from. Reuse with a
  different query returns `400`. Follow the `next` link rather than building cursors.
- Ordering: notes by `createdAt`, folders by folded name, and folder-note and search
  results by `updatedAt` descending. Ties break on `id`.
- Deleted items are never resurrected. A cursor that points at a deleted boundary still
  yields the correct next page.
- `q`: literal, case-folded substring match on title and content. Unicode case folding
  applies, so `Straße` matches `STRASSE`. Regular expressions and wildcards are not
  supported. An empty `q` lists everything.
- `scope`: `all` (default) or `unfiled`. Other values return `400`.
- `/api/v1/folders/{id}/notes` lists one folder's notes.

Listing is not a backup and not a change feed.

## Errors

Errors use `application/problem+json`:

```json
{"type":"about:blank","title":"Unprocessable Entity","status":422,
 "code":"validation_failed","detail":"Correct the listed fields.",
 "requestId":"req-…","retryable":false,
 "errors":[{"pointer":"/title","code":"invalid","message":"Use 1–200 Unicode code points."}]}
```

`requestId` is the value to quote to an operator; it is also the `X-Request-Id` header.
Logs contain no payloads, queries or exception text.

| Status | `code` | Meaning | Retry? |
| --- | --- | --- | --- |
| 400 | `invalid_request` | Malformed JSON, duplicate keys, bad query or header | No |
| 403 | `origin_not_allowed` | Browser `Origin` not in the configured list | No |
| 404 | `not_found` | No such note or folder (deleted or never existed) | No |
| 405 | `method_not_allowed` | See `Allow` header | No |
| 406 | `not_acceptable` | Request not JSON | No |
| 409 | `idempotency_conflict`, `folder_name_conflict`, `folder_not_empty` | Business conflict | No |
| 412 | `revision_conflict` | `If-Match` is stale; read and review the saved version | No (GET first) |
| 413 | `body_too_large` | Over 2 MiB | No |
| 415 | `unsupported_media_type` | Not `application/json` | No |
| 422 | `validation_failed` | Field rules; see `errors[]` | No |
| 428 | `precondition_required` | `If-Match` missing | No |
| 503 | `database_busy` | Bounded busy wait expired; `Retry-After: 1` | Yes |
| 503 | `storage_unavailable` | Not ready (startup, storage fault, shutdown) | Yes |
| 507 | `storage_full` | Disk full; the write was not acknowledged | No, until space is freed |
| 500 | `internal_error` | Unexpected failure; reconcile writes before resending | Reconcile first |

## Retry and reconciliation policy

The example client implements this; other clients should match it.

1. **Reads (`GET`)** may retry up to three times on `502`, `503`, `504` or a dropped
   connection. Backoff is 1 s, 2 s, 4 s plus up to 0.25 s of jitter. A `Retry-After` value
   (capped at 10 s) replaces the backoff. Exhaustion is reported as an uncertain outcome.
2. **Keyed creates (`POST` with `Idempotency-Key`)** follow the same bounded retries with
   the same key and payload. If the first response was lost after the server committed,
   the replay returns the original resource, so one note is created.
3. **`PUT` and `DELETE` are never resent automatically.** After `502`, `503`, `504` or a
   dropped connection, the change may or may not have been saved. Fetch the resource:
   - For an update, compare the fetched title and content with what you sent. If they
     match, it was saved; use the new ETag. If not, and the ETag is unchanged, the write
     did not land and may be resent with the fetched ETag.
   - For a delete, a `404` on GET means it was deleted. A `200` means it was not; resend
     with the fetched ETag.
4. **`412`** means someone else changed the resource. Never resend with the old ETag or
   overwrite blindly. Read the saved version, show both sides to the person, then write
   with the fresh ETag.
5. **Permanent deletion** has no undo. A delete that reports success is final.

## Browser access and public origin

`PAPERCLIP_PUBLIC_ORIGIN` and `PAPERCLIP_CORS_ALLOWED_ORIGINS` name exact origins
(scheme, host and port, no path, no wildcard). Requests from other origins to `/api/`
return `403`. Preflight allows `Content-Type`, `If-Match`, `Idempotency-Key` and `Accept`
headers and exposes `ETag`, `Location` and `Retry-After`. Actual mutations from a disallowed
origin fail with `403`, including their preflight requests. The API has no authentication; restrict
access at the network or reverse-proxy layer.

## Using the example client

```python
import sys
sys.path.insert(0, "examples/python_client")
from paperclip_client import PaperClip, ApiError

client = PaperClip("http://localhost:8080/api/")       # discovery happens here
folder = client.create_folder("Inbox")
note = client.create_note("Straße", "first draft", folder_id=folder.id)
note = client.update_note(note, "Plan", "second draft")  # uses the fresh ETag
for item in client.iter_items(client.search("second draft")):  # follows `next` links; matches the body
    print(item["id"])
```

Handle `ApiError` with `code == "revision_conflict"` by reading the saved version with
`client.get(note)`. Handle `UncertainOutcome` as described in the policy above.

Run the disposable-data smoke test against a running instance:

```bash
python examples/python_client/smoke.py http://localhost:8080/api/
```

It creates one folder and two notes with a random tag, exercises edit, stale-write
rejection, search, move and folder listing, then deletes exactly what it created. It prints
IDs and outcomes, never note content. It does not list or delete existing data.

Tests: `python -m unittest tests.test_integration_client` runs the client against the real
API in-process, with injected gateway errors and dropped responses, plus one real-socket
round trip.

## Request examples

`examples/http/` holds one `.http` file per group of calls: discovery, notes, folders,
search and paging, and errors. Each request states the status it must return. Open them
in VS Code with the REST Client extension, or run them from the command line with
`python3 examples/http/run_examples.py --base-url URL`. They change data, so run them only
against a disposable instance. See [the examples README](../../examples/http/README.md).

## Not covered here

- Installation, Docker and Portainer: see [deployment](../deployment.md) and T18–T19.
- Health checks: `GET /health/live` and `GET /health/ready` exist in the API. Their timing
  and shutdown behaviour are verified under [T17](../tasks/T17-health-shutdown.md).
- Backups and restore are out of scope for v1.

[Back to documentation index](../README.md)
