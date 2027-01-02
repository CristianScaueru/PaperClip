# PaperClip

A small, self-hosted notes app for Markdown writing, live preview, folders, search and straightforward integrations.

**Status: implemented, not yet released.** The repository contains the Python API (`api/`), the React/Vite web app (`web/`), a root Dockerfile, a Portainer stack template (`deploy/portainer/`), and automated API, client, container and browser tests that run in CI. [Acceptance traceability](docs/tasks/traceability.md) records which scenarios are verified and which remain pending; [the support matrix](docs/support-matrix.md) records what was and was not verified here. Release qualification (T21) is still open.

Start with the [product definition and nine main flows](docs/README.md). Detailed definitions cover:

- [Writing and editing notes](docs/writing-notes.md)
- [Organizing, finding and deleting notes](docs/organizing-notes.md)
- [Integrations through the REST API](docs/integrations.md)
- [Self-hosting and SQLite persistence](docs/self-hosting.md)
- [Operator deployment guide (not yet qualified)](docs/deployment.md)
- [Observability for operators (telemetry switches, privacy rule, local stack)](docs/observability.md)

## First-version scope

Create notes, edit Markdown with live preview, explicitly save/reopen, organize in flat folders, search saved titles/content, and permanently delete with confirmation. External tools use the same separate REST API with HATEOAS as the web app. React/TypeScript is preferred for the frontend; the API language remains undecided.

SQLite stores notes and folders. The complete data directory must live on a mounted, retained volume so acknowledged saves survive restarts and container replacement. One root Dockerfile must produce a runnable image containing both API and built web app. A documented Portainer template is the proposed one-button deployment path after prerequisites; both artifacts are in the repository, but the image and the Portainer import are not yet qualified.

There is **no built-in authentication or backup/restore feature**. Anyone who can reach the API can read and change the notes. Use a trusted private environment or independently configured access controls. A mounted volume does not protect against disk loss, and a single instance does not provide high availability. Trash/history, real-time collaboration and advanced databases are outside this version.

## Getting started

### Run locally with Docker Compose

You need only [Docker](https://docs.docker.com/get-docker/) with Compose (Docker Desktop includes it). Run these commands from the repository root:

```sh
docker compose up --build                              # start the app; open http://localhost:8080
docker compose --profile api-tests run --rm api-tests  # run every test in tests/ as CI does (API, acceptance, client, lifecycle)
docker compose --profile e2e run --rm e2e              # run the Chromium browser tests against a separate test app
docker compose --profile e2e rm -sf app-e2e && docker volume rm paperclip-local_e2e-data   # discard the test app and its data
```

- Open the app at exactly `http://localhost:8080`. Saves are refused from any other address (for example `127.0.0.1`).
- Notes are kept in the Compose volume `paperclip-local_notes-data` across `docker compose down` and `docker compose up`. `docker compose down -v` deletes them.
- The test commands never write to `paperclip-local_notes-data`. The browser tests use their own `app-e2e` instance, whose notes live in the separate volume `paperclip-local_e2e-data`. That volume is discarded by the command above. If you run the browser tests again without discarding it first, they reuse the same instance and its notes.
- The app is published on `127.0.0.1` only and has no authentication. The stack is for local use and testing; production deployment is described in the [operator deployment guide](docs/deployment.md). The stack itself is in [`compose.yaml`](compose.yaml).

The [operator deployment guide](docs/deployment.md) is not yet qualified, so its steps are not a tested installation procedure. Developer checks are the commands in `.github/workflows/ci.yml`. Remaining technology and release decisions are listed in the [product definition](docs/README.md#remaining-decisions-and-implementation-gates).

### Component catalogue (developer tool)

The component catalogue shows each interface component alone, in each of its states, with fixture data only. It is a Storybook developer tool: it is never part of the production image (the Dockerfile runtime stage copies only `api/` and `web/dist`). Run these from `web/`:

```sh
npm ci                      # once: install dependencies
npm run catalogue           # start the catalogue locally at http://localhost:6006
npm run catalogue:build     # build it to static files in web/storybook-static
npm run catalogue:coverage  # fail if an exported component in src/components/atoms has no entry
npm run catalogue:test      # browser checks on the static build (needs Chromium: npx playwright install chromium)
```

- Entries sit next to their component as `*.stories.tsx`. Slice 2A covers the primitives in `src/components/atoms`; composed components are added in a later slice.
- CI builds the catalogue on every pull request and uploads `storybook-static` as the `component-catalogue` artifact.

## Addresses

This is every address you can reach, taken from the code and the Compose files. `{id}` is the id of a note or folder. None of these addresses has authentication: anyone who can reach an address can use it. `tests/test_readme_endpoints.py` fails in CI when this list and the code disagree (see [Checks](#checks)).

### App (`docker compose up --build`, port 8080)

The app and the API share one origin, `http://localhost:8080`, published on loopback only. Open the web pages at exactly `http://localhost:8080`, because the API refuses saves from any other browser origin. Scripts and API clients that send no `Origin` header can use `http://127.0.0.1:8080`.

<!-- readme-endpoints:start -->
Web pages:

| Method | Path | What it is |
| --- | --- | --- |
| GET | `/` | Web app: note list, editor with live preview, folders and search. `/?folder={id}`, `/?list=unfiled` and `/?q=text` open a folder, the unfiled notes or a search. |
| GET | `/notes/{id}` | Web app with that note open in the editor. |
| GET | `/notes/{id}/view` | Read-only rendered note, without the app chrome (the note's `view` link). |
| GET | `/notes/{id}/view/plain` | The saved Markdown as plain text, exactly as stored (the note's `view-plain` link). |

REST API. Start at the entry document and follow its links. [Integrations](docs/integrations.md) describes how.

| Method | Path | What it is |
| --- | --- | --- |
| GET | `/api/` | Entry document: links to every other operation. |
| GET | `/api/v1/search` | Search note titles and content (`?q=`, `scope`, `limit`, `cursor`). |
| GET | `/api/v1/notes` | List notes. |
| POST | `/api/v1/notes` | Create a note (`Idempotency-Key` makes retries safe). |
| GET | `/api/v1/notes/{id}` | Read a note, with its `ETag`. |
| PUT | `/api/v1/notes/{id}` | Edit a note (requires `If-Match`). |
| DELETE | `/api/v1/notes/{id}` | Delete a note permanently (requires `If-Match`). |
| PUT | `/api/v1/notes/{id}/folder` | Move a note to a folder, or out of one (requires `If-Match`). |
| GET | `/api/v1/folders` | List folders. |
| POST | `/api/v1/folders` | Create a folder. |
| GET | `/api/v1/folders/{id}` | Read a folder. |
| PUT | `/api/v1/folders/{id}` | Rename a folder (requires `If-Match`). |
| DELETE | `/api/v1/folders/{id}` | Delete an empty folder (requires `If-Match`). |
| GET | `/api/v1/folders/{id}/notes` | List the notes in a folder. |

API description and documentation page:

| Method | Path | What it is |
| --- | --- | --- |
| GET | `/api/openapi.json` | OpenAPI 3.1 description, generated from the code when the app starts (the entry document's `service-desc` link). |
| GET | `/api/docs` | Swagger UI for that description (the entry document's `service-doc` link). "Try it out" sends real requests to this instance and changes real notes. Open it at `http://localhost:8080/api/docs`. |

Health checks:

| Method | Path | What it is |
| --- | --- | --- |
| GET | `/health/live` | `200` while the process runs. It does not check storage. |
| GET | `/health/ready` | `200` when the app accepts writes, otherwise `503` with the reason in `status`. |
<!-- readme-endpoints:end -->

The Swagger UI page loads its own files from `/swagger-ui/` (`swagger-ui.css`, `swagger-ui-bundle.js`, `swagger-init.js`). Those files are part of the page and are not a separate address.

### MCP server for AI assistants (no address; started by the assistant)

The [MCP server](docs/mcp.md) has no HTTP address. The assistant starts it as a local program and talks to it over standard input and output. It reaches the app through the API entry document at `http://127.0.0.1:8080/api/`. Set it up from the repository checkout:

```sh
python3 -m pip install -r mcp_server/requirements.txt
PYTHONPATH="$PWD/mcp_server" python3 -m paperclip_mcp --api-url http://127.0.0.1:8080/api/ --read-only   # check by hand
```

For Claude Desktop, add the `mcpServers` entry from [the sample client configuration](docs/mcp.md#sample-client-configuration) to `claude_desktop_config.json`. Read [the security notes](docs/mcp.md#read-this-first) first. Write tools are on by default, `--read-only` turns them off, and deleting needs `--enable-delete`.

### Component catalogue (developer tool, not in the image)

`http://localhost:6006`, served by `npm run catalogue` from `web/` after `npm ci`. It is Storybook, so it shows the interface components with fixture data only (see [Component catalogue](#component-catalogue-developer-tool)).

### Observability profile (local only)

```sh
docker compose -f compose.yaml -f compose.observability.yaml --profile observability up --build --wait app
```

This starts the app as above, plus the `otel-lgtm` service (Grafana with an OpenTelemetry collector). Both are published on loopback only, and Grafana allows anonymous admin access. See [the observability guide](docs/observability.md#3-local-commands-and-the-dashboard-address).

| Address | What it is |
| --- | --- |
| `http://127.0.0.1:3000` | Grafana. The four dashboards are in its PaperClip folder. |
| `http://127.0.0.1:3000/d/paperclip-api-overview` | Dashboard: API overview (requests, statuses, errors, latency). |
| `http://127.0.0.1:3000/d/paperclip-storage` | Dashboard: storage (transaction timings). |
| `http://127.0.0.1:3000/d/paperclip-notes-activity` | Dashboard: notes activity (creates, edits, deletes, conflicts). |
| `http://127.0.0.1:3000/d/paperclip-logs-traces` | Dashboard: logs and traces for one `X-Request-Id`. |
| `http://127.0.0.1:4318` | OTLP/HTTP collector, reachable from the host. Inside Compose the app sends to `http://otel-lgtm:4318`. |

## Contributing

Ideas and contributions are welcome through repository issues and pull requests. Keep proposals focused on simple note-taking and practical self-hosting.

### Checks

These are the Python commands that the `api` and `repository-checks` jobs in CI run (`.github/workflows/ci.yml`). Both jobs install only the pinned `requirements.txt` (`waitress==3.0.2`) and nothing else. Python 3.11 is the reference version. The web build and the Compose stack have their own jobs in the same file and are not covered by this sentence.

```bash
python -m pip install -r requirements.txt
python -m compileall -q api tests
python -m unittest discover -s tests -v            # full suite
bash tests/container/process_lifecycle.sh python    # production path without Docker
python3 tests/docs/check_links.py
python3 tests/deployment/check_stack.py
```

The full suite runs the whole `tests/` directory. CI's `api` job excludes one strict shutdown test, which runs in its own job (`t17-strict-shutdown`) while its tracking issue is open.

With Docker, the image checks and the documented client examples run against a built image:

```bash
docker build -t paperclip:local .
bash tests/container/image_checks.sh paperclip:local
bash tests/container/client_examples.sh paperclip:local /tmp/paperclip-client-examples
```

## License

This project is licensed under the [MIT License](LICENSE).

## Engineering and implementation backlog

Read the [engineering principles](docs/engineering-principles.md), [ordered implementation tasks](docs/tasks/README.md) and [acceptance traceability](docs/tasks/traceability.md). The traceability rows say which checks are verified; rows still marked pending have no passing run recorded.
