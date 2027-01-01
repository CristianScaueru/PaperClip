# Deploying PaperClip (operator guide)

> **Status: not yet qualified.** The image definition, the Portainer CE stack file and CI workflows are in the repository. The process-level behaviour below was checked locally. The Docker build, the container tests, and the Portainer import have **not** been run yet, and no image digest has been qualified. Do not treat these steps as a supported installation until the release checklist records the qualified digest.

This guide covers one PaperClip instance on one Linux amd64 host, with one retained data volume. See [self-hosting](self-hosting.md) for the product boundary and the scope limits.

## What you are running

- One container from one image. The API process serves the web app at `/` and the API at `/api/` on port 8080 inside the container.
- All state lives in the whole `/data` volume: the SQLite database with its WAL sidecar files, and the initialization marker.
- The container runs as UID/GID `10001`. The volume must be writable by that identity.

**There is no authentication.** Anyone who can reach the port can read and change the notes. Portainer's login does not protect PaperClip. The default binding is loopback only.

**There is no backup or restore feature.** Copying the volume while the container is stopped is the operator's responsibility.

## 1. Build or obtain the image

Build from the repository root (this works today, but has not yet been run in CI):

```sh
docker build --build-arg PAPERCLIP_REVISION="$(git rev-parse HEAD)" -t paperclip:local .
```

A published image is only valid after release qualification. Its digest is recorded in the release summary and substituted into `deploy/portainer/paperclip-stack.yml`. Use the digest form, not a mutable tag.

## 2. Initialize the volume (first use only)

Initialization is an explicit, one-time action. Ordinary starts never create a database.

```sh
docker run --rm -v paperclip-data:/data paperclip:local python -m api init
```

Expected output: `Initialized. Ordinary starts now require this database and marker.`

- This creates the `paperclip-data` volume if it does not exist, and Docker gives it the image's `10001` ownership. Do **not** pre-create it with `docker volume create`, which produces a root-owned volume that initialization cannot write to.
- Running `init` against a non-empty volume refuses and leaves existing files untouched.
- If a previous initialization was interrupted, the store is diagnosed rather than repaired or repeated. Preserve the volume and investigate.

## 3. Deploy the stack in Portainer CE

1. In Portainer, open **Stacks → Add stack**.
2. Paste the contents of [`deploy/portainer/paperclip-stack.yml`](../deploy/portainer/paperclip-stack.yml), or register it as a custom template from that file.
3. Confirm the image reference is the qualified digest, not the placeholder.
4. Select **Deploy the stack**.

The stack declares `paperclip-data` as an **external** volume. If it is missing, deployment fails visibly; it is never created silently by the stack.

Then check:

- `http://127.0.0.1:8080/health/ready` returns `200`. Normal readiness should take no more than 30 seconds, excluding the image build or download.
- The container shows `healthy` after the start period.
- The logs show no storage or schema errors.

## 4. Reuse, replacement and removal

- Stopping, restarting, or removing and redeploying the stack keeps the same `paperclip-data` volume. Your notes are unchanged.
- Never include volume removal in routine replacement. Deleting `paperclip-data` deletes the data.
- Only one instance may use a data directory. A second instance fails with "Another instance owns this data directory."

## 5. Restart and shutdown

- The container restarts on failure at most **three** times (`on-failure:3`). After that, diagnose the cause instead of restarting again.
- An unhealthy status alone does not restart the container. Diagnose it first.
- Stop grace is **30 seconds**. On SIGTERM the process stops accepting work and finishes in-flight requests. Committed notes are never lost.

## 6. Failures that stop the service

| Symptom | Meaning | Action |
| --- | --- | --- |
| "Initialized database or marker missing" | The volume is not the initialized one, or the store is incomplete. No data was created. | Restore the original volume. Do not re-run `init` on it. |
| "Unsupported database schema" | The store was written by a different version. No migration is performed. | Run the matching image version. |
| "Database integrity check failed" | SQLite reported corruption. | Preserve the volume and investigate. |
| "Another instance owns this data directory." | A second process holds the store. | Stop the other instance. |
| "Readiness failed: assets_missing" | The image does not contain the web build. | Rebuild the image. |

Unsupported or corrupt states fail visibly. The service never repairs or deletes data automatically.

## 7. Exposing PaperClip beyond the host

The default binding is `127.0.0.1:8080:8080`. To reach PaperClip from a private LAN, change the left-hand address in the stack to your LAN interface address, and accept that anyone on that network can read and edit the notes. Do not expose it to the internet.

## Open gates before release

- Qualified image digest, recorded in the release summary.
- Container tests: non-root volume access, health timing, signal drain, and volume reuse.
- Portainer CE recorded version and a successful one-action deployment.
- Repository license. Until one is chosen, no public release is made.
- Measured capacity. The fixture in the decision record is not a supported capacity claim.

See the [implementation roadmap](tasks/README.md) for the full list of tasks and their status.
