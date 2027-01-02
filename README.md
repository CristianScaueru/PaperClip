# PaperClip

A small, self-hosted notes app for Markdown writing, live preview, folders, search and straightforward integrations.

**Status: implemented, not yet released.** The repository contains the Python API (`api/`), the React/Vite web app (`web/`), a root Dockerfile, a Portainer stack template (`deploy/portainer/`), and automated API, client, container and browser tests that run in CI. [Acceptance traceability](docs/tasks/traceability.md) records which scenarios are verified and which remain pending; [the support matrix](docs/support-matrix.md) records what was and was not verified here. Release qualification (T21) is still open.

Start with the [product definition and nine main flows](docs/README.md). Detailed definitions cover:

- [Writing and editing notes](docs/writing-notes.md)
- [Organizing, finding and deleting notes](docs/organizing-notes.md)
- [Integrations through the REST API](docs/integrations.md)
- [Self-hosting and SQLite persistence](docs/self-hosting.md)
- [Operator deployment guide (not yet qualified)](docs/deployment.md)

## First-version scope

Create notes, edit Markdown with live preview, explicitly save/reopen, organize in flat folders, search saved titles/content, and permanently delete with confirmation. External tools use the same separate REST API with HATEOAS as the web app. React/TypeScript is preferred for the frontend; the API language remains undecided.

SQLite stores notes and folders. The complete data directory must live on a mounted, retained volume so acknowledged saves survive restarts and container replacement. One root Dockerfile must produce a runnable image containing both API and built web app. A documented Portainer template is the proposed one-button deployment path after prerequisites; both artifacts are in the repository, but the image and the Portainer import are not yet qualified.

There is **no built-in authentication or backup/restore feature**. Anyone who can reach the API can read and change the notes. Use a trusted private environment or independently configured access controls. A mounted volume does not protect against disk loss, and a single instance does not provide high availability. Trash/history, real-time collaboration and advanced databases are outside this version.

## Getting started

The [operator deployment guide](docs/deployment.md) is not yet qualified, so its steps are not a tested installation procedure. Developer checks are the commands in `.github/workflows/ci.yml`. Remaining technology and release decisions are listed in the [product definition](docs/README.md#remaining-decisions-and-implementation-gates).

## Contributing

Ideas and contributions are welcome through repository issues and pull requests. Keep proposals focused on simple note-taking and practical self-hosting.

## License

This project is licensed under the [MIT License](LICENSE).

## Engineering and implementation backlog

Read the [engineering principles](docs/engineering-principles.md), [ordered implementation tasks](docs/tasks/README.md) and [acceptance traceability](docs/tasks/traceability.md). The traceability rows say which checks are verified; rows still marked pending have no passing run recorded.
