# Self-hosting and SQLite persistence

Status: first-version product requirements for flows 8–9. This document specifies future behavior; it does not announce a runnable application. Dockerfile, image, deployment template, commands, endpoints, timing budgets, and acceptance checks below must be implemented and verified before being offered as working instructions. The API language remains undecided; React/TypeScript is preferred for the web app.

## Scope and operating boundary

PaperClip is a simple notes app with Markdown editing and live preview. A separately structured REST API with HATEOAS supports the web app and external integrations. A single release image contains both. Integrations use documented HTTP resources and links; they must not open the database directly.

There is no built-in authentication, user/tenant isolation, backup/restore feature, replication, or high availability in version one. Everyone who can reach the API can access and change the notes. Deploy only to a trusted private network or loopback interface. Portainer's own login does not protect PaperClip. Internet access requires independently configured access control and TLS at the network/proxy boundary; protect every API route as well as the web app, and prevent direct access to the container port. Default cross-origin access must not be unrestricted, but CORS is not authentication.

One application instance on one host owns one database. No horizontal replicas, shared network filesystem, or rolling deployment with two writers is supported. Container replacement includes downtime. A persistent volume protects against container deletion, not volume deletion, lost disks, host loss, or filesystem/hardware failures. Without backups, permanently lost or corrupted storage may be unrecoverable. Backup/restore workflows are explicitly outside this release.

## Packaging contract

- One root Dockerfile builds the API and the web app in separate build stages and produces one runnable image. API source and web source remain separate modules; choosing a deployment package does not choose the API language.
- The production API process serves built static web assets at `/` and the REST API under `/api`, on container port `8080`. Browser and integration clients use the same API. No frontend development server, external database service, or extra runtime container is required.
- API and health paths must never fall through to the web app's HTML fallback. API links must work through the documented reverse-proxy setup. Default support is hosting at the origin root; subpath hosting is not promised.
- Run as a documented non-root user. The image includes its health probe and requires no package downloads at startup. Publish versioned release images and immutable digests; deployment definitions pin a tested digest rather than `latest`.
- Keep logs on stdout/stderr with timestamps, severity, request correlation, and actionable error codes. Exclude note bodies and sensitive request contents. Operators configure bounded log retention separately from the data volume.

## Persistent storage contract

The database is `/data/paperclip.sqlite3`. Mount the entire `/data` directory from a durable local Docker named volume, with the stable default name `paperclip-data`. Database sidecar files must stay in that same directory. Do not mount only the database file, store notes in the image layer, or let deployment replacement silently select a fresh anonymous volume.

The operator must provision a local filesystem with working locking and synchronization, sufficient free space, and write permissions for the documented runtime user. Network filesystems are unsupported. The template must retain the named volume when replacing/removing the app. Removing a volume is data deletion and must never be part of routine restart instructions.

Use SQLite transactions, WAL journaling, and `synchronous=FULL` on every writing connection; verify effective settings rather than assuming configuration succeeded. Retain SQLite's WAL and shared-memory files for recovery. WAL's same-host requirement and sidecar behavior are described in [SQLite WAL documentation](https://www.sqlite.org/wal.html); the durability setting is described in [SQLite synchronous documentation](https://www.sqlite.org/pragma.html#pragma_synchronous). These settings depend on the underlying storage honoring synchronization; they do not promise survival of disk loss.

All fields changed by one note mutation, including metadata and any persistent search index, commit atomically. Return success only after the database commit succeeds. Never acknowledge a queued or merely in-memory write as saved. Release readers promptly, bound transaction duration, and checkpoint without discarding an active WAL; checkpoint trouble must not trigger deletion of database files.

Acquire an exclusive application ownership lock in `/data` before opening for service; a second app instance must refuse startup. Initialize a database only through an explicit first-deployment initialization action. Record a persistent initialization marker; subsequent starts require both the marker and database and must fail clearly when either is missing. A missing/wrong volume must not look like successful recovery with an empty notes list. A genuinely new instance requires the operator to explicitly choose initialization again.

## Flow 8 — Deploy and start

**Actor and goal:** a self-hosting operator makes one private PaperClip instance available and confirms that its notes have durable storage.

**One-button target:** a project-maintained Portainer custom stack template on a standalone Docker host. After prerequisites and settings are completed, one **Deploy the stack** action must launch the one app container with its retained volume, health check, port binding, and bounded restart policy. Portainer supports [custom templates](https://docs.portainer.io/user/docker/templates/custom) and [stack deployment from templates](https://docs.portainer.io/user/docker/templates/deploy-stack). The PaperClip template is a required future artifact, not an existing listing or badge. One-button deployment does not provision a server or install Docker/Portainer. Target Portainer Community Edition using fixed template defaults and ordinary stack configuration; do not depend on Business Edition-only custom-template variables. Installing the project template and adjusting non-default settings are prerequisites to the deployment action.

Prerequisites: an already functioning Docker host and Portainer installation, permission to deploy stacks and manage local volumes, access to the released image, an available private/loopback port, adequate writable local storage, and a trusted network boundary. A proposed acceptance baseline is Linux x86-64 with 2 CPUs, 2 GiB RAM and 1 GiB free data space; this is a test target, not a measured minimum. Supported versions and architectures must be published with the tested release.

1. Operator selects the template, release digest, stable volume, private binding, and explicit first-use initialization if appropriate. The template exposes storage retention and the absence of authentication before deployment. Default host binding is loopback; private LAN exposure is an explicit choice.
2. The single deployment action starts the image with `/data` mounted. Initialization is one-time intent, not a permanently enabled setting that recreates missing storage on every boot. The template must distinguish first use from reuse and require explicit operator confirmation to initialize a new volume.
3. Startup validates configuration, ownership lock, mount/permissions, database identity, schema compatibility, and database access. Apply only supported transactional migrations before readiness. Unsupported or newer schemas fail without rewriting data; no automatic downgrade or destructive reset is allowed.
4. Readiness becomes successful only after web assets are present, database reads work, and a small committed write to an internal health record succeeds. A process listening on a port alone is not ready.
5. Operator opens the private URL, creates a note, waits for **Saved**, and reloads to confirm it. The release guide must show how to find the chosen volume, logs, readiness status, and image version.

On invalid settings, permissions, missing initialized data, or incompatible schema, startup fails with an actionable message and no destructive repair. Allow at most 30 seconds for transient startup database contention, then exit nonzero. On the baseline test fixture below, normal startup must become ready within 30 seconds, excluding image download/build time.

### Intended command interface — not usable instructions yet

These examples define required behavior once a Dockerfile and image exist. `paperclip:local` is a proposed local tag, not a published image. The initial volume must already have completed the explicit initialization flow above. No initialization CLI is specified or implemented here.

```sh
# Future build requirement: one Dockerfile creates the complete runnable image.
docker build -t paperclip:local .

# Future ordinary start/replacement requirement: reuse initialized retained data.
docker run -d --name paperclip \
  --mount type=volume,source=paperclip-data,target=/data \
  -p 127.0.0.1:8080:8080 \
  --restart on-failure:3 --stop-timeout 30 paperclip:local

# Future orderly restart requirement.
docker stop --time 30 paperclip
docker start paperclip
```

The implemented template must provide equivalent settings and retain an explicitly named external volume across stack replacement. Initial volume provisioning and initialization must be documented before release. Do not present the examples as a complete install procedure today.

## Health, shutdown, and bounded recovery

| Interface/event | Required behavior |
| --- | --- |
| `GET /health/live` | `200` when the process can serve requests; no database dependency. Return within 1 second under the baseline load. |
| `GET /health/ready` | `200` only when startup completed and a recent database read/write probe succeeded; otherwise `503` with a stable, non-sensitive reason code. Probe every 5 seconds with a 1-second deadline; expire success after 10 seconds. |
| Docker health check | Check readiness every 10 seconds, 2-second timeout, 30-second start period, unhealthy after 3 failures. An unhealthy container alone is not a promise of automatic restart. |
| SIGTERM | Immediately become unready, refuse new mutations with `503`, finish or roll back active transactions within 10 seconds, close connections and exit within 20 seconds. Docker grace period is 30 seconds. |
| Unexpected process exit | Deployment allows at most 3 automatic on-failure restart attempts per failure episode. Then require operator diagnosis. No unbounded application restart loop. |
| Storage fault while running | Mark unready and reject new mutations; retry the small health probe at the fixed interval, with no overlapping probes. Resume only after read/write access succeeds. This probe never replays user saves. |

A single mutation has a 5-second server deadline including contention waits. Permit at most three transaction attempts total with short backoff and an aggregate SQLite busy-wait budget of 2 seconds. Retry only transient lock contention after a confirmed rollback; do not retry full disks, permissions, corruption, or an ambiguous commit. Never multiply this budget by automatic browser retries. A browser timeout or lost response means **Save status unknown**, not **Saved** or a proven rollback. Preserve the draft and reconcile the server version before an explicit retry, preventing duplicate creations and stale overwrites through the API's mutation identity/version contract.

## Flow 9 — Restart or recover after failure

**Actor and goal:** the operator restores service while preserving all acknowledged saves on intact storage; the note author can distinguish saved, unsaved, and uncertain changes.

For planned restarts, drain and stop the old process, retain the named volume, and start the same or a schema-compatible image with that exact volume. Never run the replacement concurrently with the original. SQLite performs its normal transaction recovery during startup. Confirm readiness, then read previously saved notes before resuming editing. Do not delete WAL/journal files to force startup. Schema-changing upgrades need separately documented compatibility rules; switching back to an older image is not guaranteed to work.

For a crash or forced kill, the UI must show connectivity loss and retain the current draft in the open editor. This does not promise draft survival after a tab close or browser crash. On reconnection, fetch the committed note/version and reconcile before saving again. An interrupted transaction yields either its full committed result or the previous state, never half a note. A committed save whose response was lost may already be present.

| Failure | API/UI result | Operator recovery |
| --- | --- | --- |
| Disk full / `SQLITE_FULL` | `507`, code `storage_full`; no success acknowledgement. Mark unsaved, retain draft, stop automatic save retries. | Free unrelated storage or expand the same volume; do not delete database sidecars. Wait for successful readiness, then explicitly retry/reconcile. |
| Database busy after bounded attempts | `503`, code `database_busy`, `Retry-After: 1`; display retryable failure. | Find long transactions or an unintended second process; remove contention. Retry only within the stated budget, then leave an explicit Retry action. |
| Database unavailable, read-only, permissions, or I/O fault | `503`, code `storage_unavailable`; readiness fails. UI keeps draft and explains service is unavailable. | Restore the original mount/permissions or underlying storage access; restart if needed and verify notes. Never substitute a fresh database silently. |
| Corrupt database / incompatible schema | `503` while responding or explicit startup failure; no automatic rewrite/reset. | Stop writes and preserve files for diagnosis. Recovery is not guaranteed; application backup/restore and automatic salvage are out of scope. |
| Network disconnect / response timeout | **Save status unknown** for an in-flight request; never show **Saved** without confirmed committed state. | Reconnect and read/reconcile the note before retry; do not blindly replay creates or stale updates. |

REST errors must have a documented stable code, human-readable message, request correlation, and retryability indicator, consistent with the separate API contract. The editor's **Saved** label applies only to the exact draft revision acknowledged as committed; newer edits remain unsaved even if an older response arrives.

## Measurable acceptance scenarios

These are future release gates, not tests claimed to have passed. Use the baseline host above, local durable volume, one instance, 1,000 notes of up to 10 KiB each, and up to five simultaneous clients. Record image digest, runtime versions, storage type, timing and results. Fault-injection tests use disposable test volumes.

| Scenario | Pass condition |
| --- | --- |
| First deployment | After prerequisites, one template deployment action starts one container. Within 30 seconds after process start both web and API are ready. A Markdown note saves and reads back exactly. |
| Orderly restart | Save 100 uniquely identified notes; stop/start 10 times. Every acknowledged title, body, identifier and metadata value survives. Process exits within 20 seconds each time. |
| Container replacement | Save notes, remove only the stopped container, recreate from the same digest and same named volume, and repeat three times. All acknowledged notes remain; no anonymous replacement volume appears. |
| Forced kill | Kill the process during a mutation at least 20 times. On restart, each mutation is wholly present or absent, earlier acknowledged notes remain, and SQLite integrity checks pass. No partial metadata/index updates appear. |
| Full disk | Exhaust available space during a write. Within the 5-second request budget return `507`; never display Saved for that draft. Existing committed notes remain intact. After space is restored, readiness recovers within 10 seconds and an explicit save succeeds. |
| Lock contention | Hold a competing write lock beyond 5 seconds. Mutation returns `503` within its deadline with at most three attempts. Release the lock; a later explicit save succeeds without duplicating the operation. |
| Storage missing/read-only | Start against a missing initialized database or read-only volume. Startup never initializes an empty replacement; readiness remains unsuccessful and the log identifies the problem. |
| Unexpected second instance | Start another instance on the same volume. It fails ownership validation without changing the data; the first remains usable. |
| Lost success response | Commit a mutation but drop its HTTP response. UI shows uncertainty, preserves the draft, and reconciles on reconnect; no duplicate creation or silent overwrite follows. |
| Shutdown during save | Send SIGTERM during a mutation. New writes receive `503`; active write commits completely or rolls back. No failed/unfinished write is labelled Saved. |
| Retry exhaustion | Inject persistent startup failure/process crashes. No more than three automatic restart attempts occur before operator action is required; logs identify the failure. |
| Known limitations | Deployment documentation explicitly states no built-in auth, no backup/restore, single-instance downtime and no lost-disk protection. No public unprotected binding is the default. |

Documentation acceptance also requires verified links, separately identified implementation gaps, and agreement with the first-version scope. Runtime acceptance remains pending until the application and deployment artifacts exist.
