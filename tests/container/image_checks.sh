#!/usr/bin/env bash
# Container acceptance checks for one image (T18 and H01/H03 behaviour), run against
# an image reference passed as the first argument. Uses disposable named volumes that
# this script creates and removes; it never touches the operator's paperclip-data.
#
# Usage: tests/container/image_checks.sh IMAGE [HOST_PORT]
# Requires: docker with the daemon reachable, curl, python3 on the host.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
IMAGE=${1:?usage: image_checks.sh IMAGE [HOST_PORT]}
PORT=${2:-18280}
BASE="http://127.0.0.1:$PORT"
RUN=pc-img-$$
NAME="$RUN-app"
VOL="$RUN-data"
# shellcheck source=lib.sh
. "$HERE/lib.sh"

cleanup() {
  docker rm -f "$NAME" > /dev/null 2>&1 || true
  docker volume rm "$VOL" "$VOL-empty" > /dev/null 2>&1 || true
  pc_cleanup_tmp
}
trap cleanup EXIT

# start_app: one container on the given volume, bound to loopback only.
start_app() {
  docker run -d --name "$NAME" -p "127.0.0.1:$PORT:8080" -v "$VOL:/data" "$IMAGE" > /dev/null
}

# wait_healthy: the Docker health status, not only the HTTP probe, must turn healthy.
wait_healthy() {
  local i status
  for i in $(seq 1 60); do
    status=$(docker inspect --format '{{.State.Health.Status}}' "$NAME" 2>/dev/null || echo none)
    if [ "$status" = healthy ]; then return 0; fi
    if [ "$status" = unhealthy ]; then docker logs "$NAME" >&2 || true; return 1; fi
    sleep 2
  done
  return 1
}

# --- image metadata -------------------------------------------------------------
USER_SPEC=$(docker image inspect --format '{{.Config.User}}' "$IMAGE")
[ "$USER_SPEC" = "10001:10001" ] || fail "image user is '$USER_SPEC', expected 10001:10001"
pass "image runs as 10001:10001"

EXPOSED=$(docker image inspect --format '{{json .Config.ExposedPorts}}' "$IMAGE")
case "$EXPOSED" in *8080/tcp*) pass "image exposes 8080/tcp" ;; *) fail "image does not expose 8080/tcp: $EXPOSED" ;; esac

HC=$(docker image inspect --format '{{json .Config.Healthcheck}}' "$IMAGE")
python3 - "$HC" <<'PY' || fail "image healthcheck timings do not match the contract"
import json, sys
hc = json.loads(sys.argv[1])
assert hc['Interval'] / 1e9 == 10
assert hc['Timeout'] / 1e9 == 2
assert hc['StartPeriod'] / 1e9 == 30
assert hc['Retries'] == 3
assert '/health/ready' in ' '.join(hc['Test'])
PY
pass "image healthcheck: 10s interval, 2s timeout, 30s start period, 3 retries"

# --- volume without initialization must fail visibly -----------------------------
# A fresh named volume is created from the image's /data (10001 ownership).
set +e
docker run --rm -v "$VOL-empty:/data" "$IMAGE" > "$RUN-empty.log" 2>&1
rc=$?
set -e
[ "$rc" -ne 0 ] || fail "uninitialized volume started without error"
grep -q "Initialized database or marker missing" "$RUN-empty.log" || fail "uninitialized volume failed without the operator message"
pass "uninitialized volume fails visibly (rc=$rc)"
rm -f "$RUN-empty.log"

# --- explicit first-use initialization ---------------------------------------------
docker run --rm -v "$VOL:/data" "$IMAGE" python -m api init > "$RUN-init.log" 2>&1 \
  || { cat "$RUN-init.log"; fail "explicit init failed"; }
grep -q "Initialized" "$RUN-init.log" || fail "init did not report success"
pass "explicit init on a named volume"

# --- ordinary start: readiness and health -------------------------------------------
start_app
elapsed=$(wait_ready "$BASE" 30) || { docker logs "$NAME" >&2 || true; fail "not ready within 30 seconds"; }
pass "HTTP readiness after ${elapsed}s (limit 30s)"
wait_healthy || fail "container never reported healthy"
pass "container reports healthy"

# --- non-root identity and writable retained volume -------------------------------
[ "$(docker exec "$NAME" id -u)" = 10001 ] || fail "process uid is not 10001"
docker exec "$NAME" sh -c 'touch /data/.write-probe && rm -f /data/.write-probe' \
  || fail "non-root process cannot write to /data"
pass "runs as uid 10001 and can write the mounted /data"

MOUNT_NAME=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' "$NAME")
[ "$MOUNT_NAME" = "$VOL" ] || fail "/data is backed by '$MOUNT_NAME', expected the named volume"
pass "/data is the named volume, not an anonymous volume"

# --- routes ------------------------------------------------------------------------
expect_status "$BASE/" 200 text/html "web root"
expect_status "$BASE/notes/abc123" 200 text/html "direct note route falls back to web app"
expect_status "$BASE/api/" 200 application/json "API discovery"
expect_status "$BASE/api/v1/does-not-exist" 404 problem+json "unknown API route is JSON 404"
expect_status "$BASE/health/does-not-exist" 404 "" "unknown health route is 404"

# --- committed write ---------------------------------------------------------------
NOTE_ID=$(create_note "$BASE" "Container" "# Survives replacement")
[ "$(note_field "$BASE" "$NOTE_ID" content)" = "# Survives replacement" ] || fail "note mismatch before replacement"
pass "note saved and read back"

# --- SIGTERM drain within the 30-second stop grace ----------------------------------
STOP_START=$(date +%s)
docker stop --time 30 "$NAME" > /dev/null
STOP_END=$(date +%s)
EXIT_CODE=$(docker inspect --format '{{.State.ExitCode}}' "$NAME")
[ "$EXIT_CODE" = 0 ] || { docker logs "$NAME" | tail -40 >&2; fail "stop exit code $EXIT_CODE, expected 0"; }
[ $((STOP_END - STOP_START)) -le 20 ] || fail "docker stop took $((STOP_END - STOP_START))s (limit 20s)"
if docker logs "$NAME" 2>&1 | grep -q Traceback; then fail "stop logged a traceback"; fi
pass "docker stop exits 0 in $((STOP_END - STOP_START))s"

# --- container replacement on the same volume and image --------------------------------
docker rm "$NAME" > /dev/null
start_app
elapsed=$(wait_ready "$BASE" 30) || fail "replacement container not ready within 30 seconds"
pass "replacement container ready after ${elapsed}s"
[ "$(note_field "$BASE" "$NOTE_ID" content)" = "# Survives replacement" ] || fail "note lost after container replacement"
pass "acknowledged note survives container replacement"
MOUNT_NAME=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' "$NAME")
[ "$MOUNT_NAME" = "$VOL" ] || fail "replacement mounted '$MOUNT_NAME', expected '$VOL'"
pass "replacement uses the same named volume"

docker stop --time 30 "$NAME" > /dev/null
EXIT_CODE=$(docker inspect --format '{{.State.ExitCode}}' "$NAME")
[ "$EXIT_CODE" = 0 ] || fail "second stop exit code $EXIT_CODE, expected 0"
pass "second stop exits 0"

echo "image checks passed for $IMAGE"
