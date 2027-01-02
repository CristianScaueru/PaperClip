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
