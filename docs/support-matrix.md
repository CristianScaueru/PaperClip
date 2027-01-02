# Support matrix (version 1)

Status: a record of what the repository targets and what has been verified. It makes
no capacity or production-readiness claim. "Verified" means a command or CI job ran
and its result is recorded; anything else is listed as not verified.

| Area | Target | Source of the pin | Status |
| --- | --- | --- | --- |
| Operating system (release candidate) | Linux, amd64 | [0001 decisions](decisions/0001-implementation.md) | CI runner is `ubuntu-24.04`; the release architecture is not yet built or tested. |
| API runtime | Python 3.11 | `ci.yml` and [0001](decisions/0001-implementation.md) | Verified by the `api` CI job. |
| HTTP server | Waitress 3.0.2 | `requirements.txt` | Verified against the acceptance suite. |
| Telemetry SDK (off unless `OTEL_EXPORTER_OTLP_ENDPOINT` is set) | OpenTelemetry API, SDK and OTLP/HTTP exporter 1.29.0 | `requirements.txt`; [observability guide](observability.md) | Unit and failure-tolerance tests in `tests/test_telemetry.py` run in the `api` job. Export to a running collector is not verified here. |
| Database | SQLite (standard-library `sqlite3`), WAL, synchronous FULL | [0001](decisions/0001-implementation.md) | Verified by the API tests and the acceptance suite. |
| Web build | Node 24, npm from `web/package-lock.json` | `ci.yml`, lock file | Verified by the `web-and-browser` CI job. |
| Browser for end-to-end tests | Chromium, installed by Playwright in CI | `ci.yml` | Verified in CI only. Not run in the sandbox. |
| Container image | Built from the root `Dockerfile`; runs as UID/GID 10001 | `Dockerfile` | Not verified here. No Docker in the sandbox. |
| Deployment | Portainer CE stack template | `deploy/portainer/` | Not verified here. No Portainer in the sandbox. |
| Docker and Portainer versions | Not yet qualified | [0001](decisions/0001-implementation.md) | Open. Qualify during T21. |
| Capacity | Not claimed. Test fixture only: 2 CPUs, 2 GiB RAM, 1 GiB free storage, 1,000 notes up to 10 KiB, five clients | [0001](decisions/0001-implementation.md) | Open. Measure before any claim. |
| Registry | `ghcr.io/cristianscaueru/paperclip` (proposed) | [0001](decisions/0001-implementation.md) | Not published. Release is manual after qualification. |
| Licence | MIT | [`LICENSE`](../LICENSE), [README](../README.md#license) | Selected and present in the repository. |
| Browsers for users | Not specified | none | Not verified beyond the CI Chromium run. |

## Not supported in version 1

- Built-in authentication and authorisation (protect the port at the network or proxy).
- Backup and restore; retained volumes are not backups.
- High availability, replication and more than one instance per database.
- Any database other than the bundled SQLite file.
- Production use of the local Docker Compose stack (`compose.yaml`). It is for local use and testing only; the production path is the Portainer CE stack template in `deploy/portainer/`.

See [scope review](decisions/0002-scope-review.md) for how the decisions were checked
against these exclusions.
