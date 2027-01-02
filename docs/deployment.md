# Deploying PaperClip (operator guide)

> **Status: not yet qualified.** The image definition, the Portainer CE stack file and the CI workflows are in the repository. CI (`.github/workflows/ci.yml`) runs on every pull request and checks:
>
> - the Waitress production path on a host process: uninitialized and re-initialized stores refused, readiness within 30 seconds, routes, a committed note, the ownership lock, `SIGTERM` exit `0` within 20 seconds, reuse after restart, and a missing database failing without being recreated (`tests/container/process_lifecycle.sh`);
> - the stack template contract (`tests/deployment/check_stack.py`) and Markdown links (`tests/docs/check_links.py`);
> - the container job: clean `docker build`, then the acceptance checks in `tests/container/image_checks.sh` on the built image. These cover the non-root identity, the writable named volume, health timings, the routes, `docker stop` exit `0`, note survival across three container replacements on the same volume (with a folder move and a deletion), the restart limit after a forced start failure, a read-only volume failing visibly, and `507` on a full small volume with recovery.
>
> No image digest is qualified yet, and the Portainer import itself has not been run. Do not treat these steps as a supported installation until the release checklist records the qualified digest and the Portainer CE version.

To run PaperClip on your own computer or to run its tests, use the local stack in [`compose.yaml`](../compose.yaml) instead of this guide; its commands are in the [README](../README.md#run-locally-with-docker-compose). It builds the image from the local Dockerfile and keeps data in its own volume, `paperclip-local_notes-data`, which is never `paperclip-data`.

This guide covers one PaperClip instance on one Linux amd64 host, with one retained data volume. See [self-hosting](self-hosting.md) for the product boundary and the scope limits.

## What you are running

- One container from one image. The API process serves the web app at `/` and the API at `/api/` on port 8080 inside the container.
- All state lives in the whole `/data` volume: the SQLite database with its WAL sidecar files, and the initialization marker.
- The container runs as UID/GID `10001`. The volume must be writable by that identity.

**There is no authentication.** Anyone who can reach the port can read and change the notes. Portainer's login does not protect PaperClip. The default binding is loopback only.

**There is no backup or restore feature.** Copying the volume while the container is stopped is the operator's responsibility.

## 1. Build or obtain the image

Build from the repository root. The CI `container` job runs this exact build from a clean checkout on every pull request:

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
- **First use and reuse are kept apart on purpose.** This section is the only first-use step. The server fails closed: an uninitialized volume is refused at start, and `init` refuses a non-empty volume, so reuse cannot be mistaken for first use without a visible error. The Portainer stack deploy in section 3 does not run `init`. On a brand-new volume, run this section before deploying the stack; a deploy without it stops with an uninitialized-store refusal and leaves the volume unchanged.

## 3. Deploy the stack in Portainer CE

**Browser address:** `http://127.0.0.1:8080`

Open PaperClip at exactly this address. The API accepts saves only from the origin set in `PAPERCLIP_PUBLIC_ORIGIN` in the stack's `environment` section. That value must equal the address you type in the browser, character for character: scheme, host and port, with no path and no trailing slash. The stack ships with `PAPERCLIP_PUBLIC_ORIGIN: http://127.0.0.1:8080`, which matches the address above. If you open `http://localhost:8080` or any other address, the app opens but saves fail. See [Opens but will not save](#opens-but-will-not-save).

1. In Portainer, open **Stacks → Add stack**.
2. Paste the contents of [`deploy/portainer/paperclip-stack.yml`](../deploy/portainer/paperclip-stack.yml), or register it as a custom template from that file.
3. Confirm the image reference is the qualified digest, not the placeholder. If the image is not public on GHCR, the Docker host must be logged in to `ghcr.io` with an account that can read it (Portainer: **Registries**) before the deploy.
4. Confirm `PAPERCLIP_PUBLIC_ORIGIN` in the `environment` section is the browser address above (or the LAN address from section 7).
5. Select **Deploy the stack**.

The stack declares `paperclip-data` as an **external** volume. If it is missing, deployment fails visibly; it is never created silently by the stack.

Then check:

- `http://127.0.0.1:8080/health/ready` returns `200`. Normal readiness should take no more than 30 seconds, excluding the image build or download.
- The container shows `healthy` after the start period.
- The logs show no storage or schema errors (section 8).
- Open the browser address, create a note, and confirm it saves. Reload the page and confirm the note is still there.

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

### Opens but will not save

**Symptom:** the PaperClip page opens and shows your notes, but saving a note fails or shows an error.

**Cause:** the address in the browser is not the address in `PAPERCLIP_PUBLIC_ORIGIN`. Browsers send the `Origin` header on saves, and the API refuses every save from another origin with `403 origin_not_allowed`. Page loads and reads still work, so the app appears to open normally. Common mismatches are `localhost` instead of `127.0.0.1`, a LAN IP address, a different port, or `https` instead of `http`.

**Check:**

1. Compare the address bar, character for character, with `PAPERCLIP_PUBLIC_ORIGIN` in the stack's `environment` section.
2. Optional: in the browser developer tools, Network tab, the failed save shows status `403`.

**Fix:** open the documented browser address (section 3), or set `PAPERCLIP_PUBLIC_ORIGIN` to the exact address you use and update the stack in Portainer (section 7 for LAN addresses). Redeploy the same stack and keep the same `paperclip-data` volume. Do not re-run `init`, and do not remove the volume to fix this. `PAPERCLIP_PUBLIC_ORIGIN` names one origin. Any other origin that must save also needs to be listed in `PAPERCLIP_CORS_ALLOWED_ORIGINS` (comma-separated, exact origins); the API's `origin_not_allowed` message names both variables.

## 7. Exposing PaperClip beyond the host

The default binding is `127.0.0.1:8080:8080`. To reach PaperClip from a private LAN, change the left-hand address in the stack to your LAN interface address, and accept that anyone on that network can read and edit the notes. Do not expose it to the internet.

Changing the port binding alone is not enough, because saves are checked against `PAPERCLIP_PUBLIC_ORIGIN`. For LAN use, change all of these together in the stack, then update the stack in Portainer:

1. The published address, for example `"192.168.1.20:8080:8080"` (your host's LAN address).
2. `PAPERCLIP_PUBLIC_ORIGIN`, set to the exact address that browsers will type, for example `http://192.168.1.20:8080`. Scheme, host and port must match that address; no path and no trailing slash.

Then open that same address from every browser, including one on the Docker host. The documented browser address in section 3 applies only to the default stack. Once you change `PAPERCLIP_PUBLIC_ORIGIN`, the address you type is the new one. Browsers on the LAN that use a different address will not be able to save.

### Running the API on a host process (no container)

`python -m api serve` listens on `127.0.0.1` only, whatever port it uses. Another machine cannot reach it until you choose otherwise. To listen on all interfaces, pass `--host 0.0.0.0`. To listen on one private interface, pass that interface's address, for example `--host 192.168.1.20`. Either choice exposes the unauthenticated API on that network, so make it deliberately, and set `PAPERCLIP_PUBLIC_ORIGIN` to the address browsers will type, as above.

Without `PAPERCLIP_PUBLIC_ORIGIN` set, the bare command accepts saves only from `http://localhost:8080`. If you open PaperClip at any other address, such as `http://127.0.0.1:8080`, the app opens but saves fail with `403 origin_not_allowed` unless you set `PAPERCLIP_PUBLIC_ORIGIN` to that exact address. Extra origins go in `PAPERCLIP_CORS_ALLOWED_ORIGINS` as a comma-separated list of exact origins. The API's own error message names both variables. The container image already passes `--host 0.0.0.0` so that the published port reaches the process; the stack's `127.0.0.1:8080:8080` binding is what keeps it off the LAN.

## 8. Logs and the running version

### Logs

- In Portainer: **Containers**, select the `paperclip` container, then **Logs**.
- On the Docker host: `docker ps --filter name=paperclip` to find the container name, then `docker logs --tail 200 <container>`. Add `--follow` to watch live.
- Startup lines and warnings appear here. A request that fails on the server logs `request_failed requestId=req-…`. The same ID is in the `X-Request-Id` response header, so you can match a browser error to its log line.
- PaperClip's own log lines contain request IDs and operational messages. They do not print note titles or note bodies.

### Running version

The image records the source commit in its `org.opencontainers.image.revision` label. The release build sets it from the `PAPERCLIP_REVISION` build argument. The HTTP API does not report a version, so use the label.

- On the Docker host: `docker inspect --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}' <container>`
- In Portainer: **Containers**, select the container, then **Inspect**, and read `Config.Labels`.

Compare the result with the revision in the release summary. A full 40-character commit SHA is expected. `unknown` means the image was built without the revision argument, so it is not a qualified build. The image reference the container runs is the digest in the stack file, so the digest pinned there is also the version you deployed.

## Open gates before release

- Qualified image digest, recorded in the release summary. The release workflow publishes nothing unless `publish` is set to `true` on a manual run.
- Container tests: run by CI on every pull request. The CI run must be green for the candidate revision.
- Portainer CE recorded version and a successful one-action deployment. This step must be done by an operator in a real Portainer instance (section 3); it cannot run in CI.
- Repository license: MIT, in `LICENSE` at the repository root. The licence is chosen and is not an open gate.
- Measured capacity. The fixture in the decision record is not a supported capacity claim.

See the [implementation roadmap](tasks/README.md) for the full list of tasks and their status.
