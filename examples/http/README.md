# HTTP request examples

These files show how to call the PaperClip API one request at a time. They use the
VS Code REST Client format. A small standard-library runner, `run_examples.py`, runs the
same files from the command line, for CI and for checking the examples against a real
server.

**Warning: these requests create, change and permanently delete data.** The API has no
authentication. Run them only against an instance you control. Do not run them against
an instance that holds notes you need.

## Files

Each file creates the data it needs and deletes what it creates, so the files can run in
any order.

| File | What it shows | Changes data |
| --- | --- | --- |
| `01-discovery.http` | The entry document, the notes list, health probes | No |
| `02-notes.http` | Create, read, edit, move and delete a note, with ETag chaining | Yes |
| `03-folders.http` | Create, read, rename, list, and delete folders, and list a folder's notes | Yes |
| `04-search-and-paging.http` | Search, unfiled notes, `limit`, and following a `next` link | Yes |
| `05-errors.http` | The error statuses that a running instance returns | Yes |

Each request has an `Expect` comment above it. It gives the status the request must return,
and for errors the problem `code` too.

Each request also has an `# Operation:` line naming the operation it exercises, by the
`operationId` in the generated description (`GET /api/openapi.json`, built by
`api/openapi.py`). `none` marks a probe of a path or method that the document
does not list; only `404` or `405` expectations may use it. `tests/test_openapi.py` checks these
names, so a new operation needs at least one request here.

## Base URL

Each file starts with one variable:

```http
@baseUrl = http://127.0.0.1:8080
```

Change it there if your instance listens somewhere else. `run_examples.py` can also
override it with `--base-url`.

## Running in VS Code

1. Install the **REST Client** extension (`humao.rest-client`).
2. Start a disposable instance (see below).
3. Open a file and click **Send Request** above each request, top to bottom.

## Running from the command line

From the repository root, with a disposable instance running:

```bash
python3 examples/http/run_examples.py                                  # every file, base URL from each file
python3 examples/http/run_examples.py --base-url http://127.0.0.1:8081 # or point every file elsewhere
python3 examples/http/run_examples.py examples/http/05-errors.http     # one file
```

The runner sends each request in order and compares its status (and its `code`, where the
`Expect` comment names one) with the comment. It stops a file at the first mismatch, because
later steps depend on earlier responses. It prints the request path and the result, never
the response bodies. Exit status is `0` when everything matches, `1` on a mismatch, and `2`
when a file cannot be parsed.

## Continuous integration

The CI job `http-examples` in `.github/workflows/ci.yml` runs these files unchanged against
a freshly initialized server on `http://127.0.0.1:8080`, the `@baseUrl` in the files. It
fails on any status or `code` that differs from an `Expect` comment. Its assets directory
holds a placeholder `index.html`, because the API is not ready without one; the examples
call only `/api` and `/health`.

### Why not httpyac

[httpyac](https://httpyac.github.io/) 6.16.7 runs `01-discovery.http` unchanged. It does not
resolve `{{name.response.body.$.id}}` or `{{name.response.headers.ETag}}`, which is the
REST Client and JetBrains syntax for reading an earlier response. It expects
`{{name.id}}` instead. Files 02 to 05 depend on that chaining, so httpyac cannot run them
unchanged. The runner in this folder reads the REST Client syntax directly.

## Starting a disposable instance

Use a separate data directory so the files never touch real notes:

```bash
mkdir -m 700 /tmp/paperclip-examples
python3 -m api init --data /tmp/paperclip-examples
python3 -m api serve --data /tmp/paperclip-examples --assets web/dist --port 8081
```

`init` needs its directory to exist already. `--assets` must name an existing directory;
the API alone does not need the built web app inside it. Use the port that matches
`--base-url` or the `@baseUrl` in the files.

## How the files follow the API

- **IDs and ETags** come from earlier responses. Nothing is typed by hand. The one literal
  value is the idempotency key in `05-errors.http`, which is fixed on purpose (see below).
- **Writes** send `If-Match` with the ETag from the last read or write of that resource.
  Each create uses a new `Idempotency-Key` (`{{$guid}}`), so a re-run creates new data
  instead of replaying old data.
- **Paths** are shown literally so you can read them. Real clients follow the `links`
  returned in each response, as [integrations.md](../../docs/integrations.md) requires.
  Search paging does this: the `next` link is taken from the previous response.

## Known limits

- `05-errors.http` does not produce `413`, `500`, `503` or `507`. Those need a large body
  or a fault. `tests/test_api.py` covers them.
- The `errors-example-key-0001` idempotency key is fixed. The first run creates one note
  named `Idempotency example`. Later runs replay it and create nothing new, so that one note
  stays on the instance.
- The view and plain-text requests are added later, with the view feature.
