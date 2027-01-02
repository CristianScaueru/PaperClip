# Observability (operator guide)

Status: this section describes the intended operator setup for feature 4 ([decision 0003](decisions/0003-follow-on-features.md), slice 4E). Read the status table before you rely on it.

| Part | Slice | State in this repository |
| --- | --- | --- |
| Local Grafana and OTLP collector, Compose profile `observability` | 4B | On branch `loc-82-compose-observability`, not yet merged to `main`. |
| Application telemetry (spans, metrics, logs), off unless configured | 4A (LOC-80) | Built on branch `loc-80-otel-4a`. Off unless `OTEL_EXPORTER_OTLP_ENDPOINT` is set. Not verified against a running collector from the agents' machine (see the pull request). |
| Dashboards as files, loaded on start | 4C | Four dashboards in `observability/grafana/dashboards`, loaded by Grafana on start (section 3). Panels fill once the profile runs the app with telemetry on. |
| Leak test on a running stack and criteria 3-5 | 4F | **Not run.** The in-process leak test is in `tests/test_telemetry.py`. |

Browser telemetry is not part of this release (slice 4D is not being built).

## 1. Switching telemetry on

Telemetry is off by default. The production image and the Portainer stack do not send anything unless you set the variables below. With no endpoint set, the process loads no exporter code and opens no outbound connection, and its logs are unchanged.

| Variable | Purpose | Example |
| --- | --- | --- |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Base address of an OTLP/HTTP collector. Setting it is the only switch: the app reads no other variable to turn telemetry on. | `http://otel-collector.internal:4318` |
| `OTEL_SERVICE_NAME` | Service name attached to every signal. Default `paperclip`. | `paperclip` |
| `OTEL_EXPORTER_OTLP_TIMEOUT` | Per-export timeout in seconds. Default when unset: 2 seconds, so a dead collector costs little. | `2` |

The exporter libraries also read their standard variables, and the app does not override them: `OTEL_EXPORTER_OTLP_HEADERS` (for example a token header the collector requires), the per-signal `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` and `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT`, the certificate variables, `OTEL_RESOURCE_ATTRIBUTES`, and the batch and export-interval variables (`OTEL_BSP_*`, `OTEL_BLRP_*`, `OTEL_METRIC_EXPORT_INTERVAL`). Headers are sent with every export, so keep the collector on a private network.

To point the app at a collector you already run:

- The collector must accept OTLP over HTTP on its standard paths.
- The app must be able to reach the collector's address from its container or host process.
- Exporting is asynchronous and bounded. Each signal has a bounded queue; records that do not fit, or that cannot be delivered, are dropped. Export failures are not printed to stdout.
- If the collector is down, requests keep working, readiness stays healthy, and shutdown flushes for at most 3 seconds before it stops waiting. The process still exits within the limits in [self-hosting](self-hosting.md) (exit within 20 seconds).

## 2. What is and is not sent

The app applies one privacy rule to every span, metric and log record: **no note content and no request content**.

Sent:

- Per request: HTTP method, route template (for example `/api/v1/notes/{id}`, never the concrete id), status code, stable problem code, and the request id (`X-Request-Id`, a random value generated per request).
- Per storage operation: operation name, duration, retry attempt count, and busy or full outcomes.
- Counts and sizes: requests by route, method and status; requests in flight; request and response sizes in bytes; number of notes and folders; readiness state; database and WAL file sizes; process CPU and memory.
- Logs: the existing severity, timestamp and request-id records, plus one access record per request. Log records carry the trace id of the request they describe. The exporter's own warnings are not exported or printed.

Not sent, in any span, metric, log record or stdout line:

- note titles, note bodies, folder names and search text;
- query strings (search text travels in `q`, so it is note content), and full URLs containing them;
- request and response bodies;
- idempotency keys;
- concrete note or folder ids in metric labels.

Operators should treat a new field in a telemetry record as a change that needs the same review as a change to the privacy rule. The leak test that checks this rule on a running stack is criterion 6 of [feature 4](tasks/follow-on-traceability.md) and is run by slice 4F.

### Names emitted by the app (for dashboards)

Metric names are stable; slice 4C dashboards refer to them. Label values are bounded sets.

| Metric | Type | Labels |
| --- | --- | --- |
| `paperclip.http.requests` | counter, request | `http.request.method`, `http.route`, `http.response.status_code` |
| `paperclip.http.request.duration` | histogram, seconds | same as above |
| `paperclip.http.request.body.size` | histogram, bytes | `http.request.method`, `http.route` |
| `paperclip.http.response.body.size` | histogram, bytes | `http.request.method`, `http.route` |
| `paperclip.http.requests.in_flight` | up-down counter | none |
| `paperclip.api.events` | counter, event | `paperclip.event` (`created`, `updated`, `moved`, `deleted`, `replayed`, `precondition_failed` = 412, `precondition_required` = 428, `validation_failed` = 422), `paperclip.resource` (`notes`, `folders`) |
| `paperclip.storage.transaction.duration` | histogram, seconds | `paperclip.storage.operation` (`read`, `write`, `probe`), `paperclip.storage.outcome` (`ok` or a problem code) |
| `paperclip.storage.transaction.attempts` | histogram | `paperclip.storage.operation` |
| `paperclip.storage.errors` | counter, failed attempt | `paperclip.storage.operation`, `paperclip.storage.error` (`database_busy`, `storage_full`, `storage_unavailable`, `rollback_failed`) |
| `paperclip.readiness` | gauge, 1 or 0 | none |
| `paperclip.notes.count`, `paperclip.folders.count` | gauge | none |
| `paperclip.database.size`, `paperclip.wal.size` | gauge, bytes | none |
| `paperclip.process.cpu.time` | counter, seconds | none |
| `paperclip.process.memory.rss` | gauge, bytes | none |

Spans: `request` (renamed on completion to the method and route template, for example `GET /api/v1/notes/{id}`; children are `storage.read`, `storage.write` and `storage.probe`, each with one event per attempt), `readiness.probe`, `startup` and `shutdown`. Logs: one access record per request, `request requestId=… method=… route=… status=… durationMs=…`, carrying the trace id. When telemetry is on, these records also go to stdout.

## 3. Local commands and the dashboard address

These commands use the Compose files in the repository root. Docker is the only requirement.

```sh
# Start the app and the local observability stack (the app is at http://localhost:8080).
docker compose -f compose.yaml -f compose.observability.yaml --profile observability up --build --wait app

# Stop both. Notes are kept in the app volume; the Grafana data is discarded.
docker compose -f compose.yaml -f compose.observability.yaml --profile observability down
```

- Grafana: `http://127.0.0.1:3000`. In this local profile Grafana allows anonymous admin access. Keep the port on loopback; do not publish it.
- OTLP (HTTP) from the host: `http://127.0.0.1:4318`. The app reaches the same collector inside Compose as `http://otel-lgtm:4318`.
- The four PaperClip dashboards are in the PaperClip folder at the Grafana address above, loaded from `observability/grafana/dashboards` when the profile starts. No import is needed. They are: API overview, storage, notes activity, and logs and traces by request id (enter an `X-Request-Id` in the variable at the top of that last one).
- The dashboards use the Prometheus names in `observability/metrics.json` (the names above after OTLP translation, for example `paperclip_http_requests_total`). `tests/observability/check_dashboards.py` checks in CI that the dashboards refer only to names in that file.
- Plain `docker compose up` does not read `compose.observability.yaml` and does not start the observability profile. The default app sends nothing.
- `down -v` also deletes the app's notes. Do not use it to stop telemetry.

## 4. Scope: the Portainer stack does not include observability

The production stack in [`deploy/portainer/paperclip-stack.yml`](../deploy/portainer/paperclip-stack.yml) is a single app container. It does not include Grafana, a collector, or any other observability service, and the production image contains no observability container or dashboard.

- The stack template does not set `OTEL_EXPORTER_OTLP_ENDPOINT` or `OTEL_SERVICE_NAME`. If you add them in your own Portainer stack, the app sends telemetry to the collector you name, and you are responsible for running that collector.
- Adding an observability stack to the Portainer template would change the agreed single-container deployment path. That needs a separate decision and is not part of this release.

## 5. Not in this release

- Browser telemetry (page load, save timing, script errors).
- Alerting, long-term retention, and any hosted telemetry service.
- Telemetry in the production stack by default.

Related: [decision 0003](decisions/0003-follow-on-features.md) (scope of the nine follow-on features), [self-hosting and persistence](self-hosting.md), [operator deployment guide](deployment.md).
