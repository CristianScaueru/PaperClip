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

