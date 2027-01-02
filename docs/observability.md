# Observability (operator guide)

Status: this section describes the intended operator setup for feature 4 ([decision 0003](decisions/0003-follow-on-features.md), slice 4E). Read the status table before you rely on it.

| Part | Slice | State in this repository |
| --- | --- | --- |
| Local Grafana and OTLP collector, Compose profile `observability` | 4B | On branch `loc-82-compose-observability`, not yet merged to `main`. |
| Application telemetry (spans, metrics, logs), off unless configured | 4A (LOC-80) | **Not built.** No telemetry code exists on `main` or any branch. Setting the variables below changes nothing until 4A lands. |
| Dashboards as files, loaded on start | 4C | **Not built.** Grafana starts without PaperClip dashboards. |
| Leak test and running-stack verification | 4F | **Not run.** The privacy rule in section 2 is a requirement, not yet a tested result. |

Browser telemetry is not part of this release (slice 4D is not being built).

## 1. Switching telemetry on

Telemetry is off by default. The production image and the Portainer stack do not send anything unless you set the variables below.

| Variable | Purpose | Example |
| --- | --- | --- |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Base address of an OTLP (HTTP) collector. Telemetry is switched on by this variable; when it is unset, the app opens no outbound connection. | `http://otel-collector.internal:4318` |
| `OTEL_SERVICE_NAME` | Service name attached to every signal. | `paperclip` |

Slice 4A must confirm that these are the only switches it reads, and record any other standard OpenTelemetry variable it honours.

To point the app at a collector you already run:

- The collector must accept OTLP over HTTP. The app sends traces, metrics and logs to that collector's standard OTLP paths.
- The app must be able to reach the collector's address from its container or host process. Keep that path on a private network, as for the app itself.
- This design has no setting for exporter credentials or custom headers. If your collector requires them, do not expose it to the app without a network-level control, and raise the gap with the maintainers.
- Exporting is asynchronous and bounded. If the collector is down, requests keep working, readiness stays healthy and shutdown still completes within the limits in [self-hosting](self-hosting.md) (exit within 20 seconds). Telemetry that cannot be delivered is dropped. Slice 4F must verify this with nothing listening at the endpoint.

## 2. What is and is not sent

The app applies one privacy rule to every span, metric and log record: **no note content and no request content**.

Sent:

- Per request: HTTP method, route template (for example `/api/v1/notes/{id}`, never the concrete id), status code, stable problem code, and the request id (`X-Request-Id`, a random value generated per request).
- Per storage operation: operation name, duration, retry attempt count, and busy or full outcomes.
- Counts and sizes: requests by route, method and status; requests in flight; request and response sizes in bytes; number of notes and folders; readiness state; database and WAL file sizes; process CPU and memory.
- Logs: the existing severity, timestamp and request-id records, plus one access record per request. Log records carry the trace id of the request they describe.

Not sent, in any span, metric, log record or stdout line:

- note titles, note bodies, folder names and search text;
- query strings (search text travels in `q`, so it is note content), and full URLs containing them;
- request and response bodies;
- idempotency keys;
- concrete note or folder ids in metric labels.

Operators should treat a new field in a telemetry record as a change that needs the same review as a change to the privacy rule. The leak test that checks this rule on a running stack is criterion 6 of [feature 4](tasks/follow-on-traceability.md) and is run by slice 4F.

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
- Dashboards will open at the Grafana address above once slice 4C adds them. Until then, no PaperClip dashboard exists.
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
