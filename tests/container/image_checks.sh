#!/usr/bin/env bash
# Container acceptance checks for one image (T18, T19 and T20 release criteria, H01/H03/H11
# behaviour), run against an image reference passed as the first argument. Uses disposable
# named volumes, and one disposable tmpfs for the full-volume check, that this script creates
# and removes; it never touches the operator's paperclip-data.
#
# Usage: tests/container/image_checks.sh IMAGE [HOST_PORT]
# Requires: docker with the daemon reachable, curl, python3 on the host, and passwordless
# sudo for the full-volume check (it mounts a 1 MiB tmpfs and remounts it larger). Without
# sudo the check fails; it is never skipped.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
IMAGE=${1:?usage: image_checks.sh IMAGE [HOST_PORT]}
PORT=${2:-18280}
BASE="http://127.0.0.1:$PORT"
RUN=pc-img-$$
NAME="$RUN-app"
VOL="$RUN-data"
RESTART_NAME="$RUN-restart"
SMALL_NAME="$RUN-small"
SMALL_DIR=""
# EVIDENCE_DIR, when set by the caller (CI), keeps the concurrency state file for the CI build
# evidence (tests/container/evidence.py). Otherwise a scratch directory is removed on exit.
EVIDENCE_DIR_GIVEN=${EVIDENCE_DIR:-}
EVIDENCE=${EVIDENCE_DIR:-$RUN-evidence}
CONC_STATE="$EVIDENCE/concurrency.json"
mkdir -p "$EVIDENCE"
# shellcheck source=lib.sh
. "$HERE/lib.sh"

cleanup() {
  docker rm -f "$NAME" "$RESTART_NAME" "$SMALL_NAME" > /dev/null 2>&1 || true
  docker volume rm "$VOL" "$VOL-empty" > /dev/null 2>&1 || true
  if [ -n "$SMALL_DIR" ]; then
    sudo -n umount "$SMALL_DIR" > /dev/null 2>&1 || true
    rmdir "$SMALL_DIR" > /dev/null 2>&1 || true
  fi
  rm -f "$RUN-empty.log" "$RUN-ro.log" "$RUN-init.log" "$RUN-small-init.log" "$RUN-large.json"
  if [ -z "$EVIDENCE_DIR_GIVEN" ]; then rm -rf "$EVIDENCE"; fi
  pc_cleanup_tmp
}
trap cleanup EXIT

# start_app: one container on the given volume, bound to loopback only.
start_app() {
  docker run -d --name "$NAME" -p "127.0.0.1:$PORT:8080" -v "$VOL:/data" "$IMAGE" > /dev/null
}

# stop_app: SIGTERM with the 30-second grace; the exit code must be 0 and the stop under 20 seconds.
stop_app() {
  local start end code
  start=$(date +%s)
  docker stop --time 30 "$NAME" > /dev/null
  end=$(date +%s)
  code=$(docker inspect --format '{{.State.ExitCode}}' "$NAME")
  [ "$code" = 0 ] || { docker logs "$NAME" | tail -40 >&2; fail "stop exit code $code, expected 0"; }
  [ $((end - start)) -le 20 ] || fail "docker stop took $((end - start))s (limit 20s)"
  if docker logs "$NAME" 2>&1 | grep -q Traceback; then fail "stop logged a traceback"; fi
  STOP_SECONDS=$((end - start))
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

# check_volume_mount: /data must be the named volume, not an anonymous one.
check_volume_mount() {
  local mount_name
  mount_name=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' "$NAME")
  [ "$mount_name" = "$VOL" ] || fail "/data is backed by '$mount_name', expected '$VOL'"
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

# --- explicit first-use initialization ---------------------------------------------
docker run --rm -v "$VOL:/data" "$IMAGE" python -m api init > "$RUN-init.log" 2>&1 \
  || { cat "$RUN-init.log"; fail "explicit init failed"; }
grep -q "Initialized" "$RUN-init.log" || fail "init did not report success"
pass "explicit init on a named volume"

# --- forced start failure: at most three automatic restarts (T19 step 5, H11) -----------
# The stack uses restart: on-failure:3. The uninitialized volume makes every start fail the
# same way, so the engine must retry exactly three times and then stop.
docker run -d --name "$RESTART_NAME" --restart on-failure:3 -v "$VOL-empty:/data" "$IMAGE" > /dev/null
settled=0
for i in $(seq 1 60); do
  status=$(docker inspect --format '{{.State.Status}}' "$RESTART_NAME")
  if [ "$status" = exited ]; then settled=1; break; fi
  sleep 2
done
[ "$settled" = 1 ] || fail "restart policy never settled; last status '$status'"
sleep 15
count=$(docker inspect --format '{{.RestartCount}}' "$RESTART_NAME")
[ "$count" = 3 ] || fail "restart count is $count, expected exactly 3 (on-failure:3)"
[ "$(docker inspect --format '{{.State.Status}}' "$RESTART_NAME")" = exited ] || fail "container restarted after the limit"
docker logs "$RESTART_NAME" 2>&1 | grep -q "Initialized database or marker missing" \
  || fail "forced start failure did not log the operator message"
docker rm -f "$RESTART_NAME" > /dev/null
pass "forced start failure: exactly 3 automatic restarts, then stopped (on-failure:3)"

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
check_volume_mount
pass "/data is the named volume, not an anonymous volume"

# --- routes ------------------------------------------------------------------------
expect_status "$BASE/" 200 text/html "web root"
expect_status "$BASE/notes/abc123" 200 text/html "direct note route falls back to web app"
expect_status "$BASE/api/" 200 application/json "API discovery"
expect_status "$BASE/api/v1/does-not-exist" 404 problem+json "unknown API route is JSON 404"
expect_status "$BASE/health/does-not-exist" 404 "" "unknown health route is 404"

# --- committed state: a note, a folder with a note moved into it, and a deleted note -----
NOTE_ID=$(create_note "$BASE" "Container" "# Survives replacement")
[ "$(note_field "$BASE" "$NOTE_ID" content)" = "# Survives replacement" ] || fail "note mismatch before replacement"
FOLDER_ID=$(create_folder "$BASE" "Work")
MOVED_ID=$(create_note "$BASE" "Moved" "# Moves to Work")
move_note "$BASE" "$MOVED_ID" "$FOLDER_ID"
[ "$(note_field "$BASE" "$MOVED_ID" folderId)" = "$FOLDER_ID" ] || fail "folder move not visible before replacement"
DELETED_ID=$(create_note "$BASE" "Deleted" "# Removed before replacement")
delete_note "$BASE" "$DELETED_ID"
[ "$(http_code "$BASE/api/v1/notes/$DELETED_ID")" = 404 ] || fail "deleted note still readable before replacement"
pass "note, folder move and deletion committed before replacement"

# --- SIGTERM drain within the 30-second stop grace ----------------------------------
stop_app
pass "docker stop exits 0 in ${STOP_SECONDS}s"

# --- three container replacements on the same volume and image -----------------------
# After each replacement the note, the folder move and the deletion must all still hold.
for round in 1 2 3; do
  docker rm "$NAME" > /dev/null
  start_app
  elapsed=$(wait_ready "$BASE" 30) || fail "replacement $round not ready within 30 seconds"
  [ "$(note_field "$BASE" "$NOTE_ID" content)" = "# Survives replacement" ] || fail "note lost after replacement $round"
  [ "$(note_field "$BASE" "$MOVED_ID" folderId)" = "$FOLDER_ID" ] || fail "folder move lost after replacement $round"
  [ "$(http_code "$BASE/api/v1/notes/$DELETED_ID")" = 404 ] || fail "deleted note came back after replacement $round"
  check_volume_mount
  pass "replacement $round ready after ${elapsed}s; note, folder move and deletion held on the same named volume"
  stop_app
  pass "replacement $round stopped with exit 0 in ${STOP_SECONDS}s"
done

# --- read-only volume: start must fail visibly and change nothing ------------------------
docker run --rm -v "$VOL:/data:ro" "$IMAGE" > "$RUN-ro.log" 2>&1 && rc=0 || rc=$?
[ "$rc" -ne 0 ] || fail "read-only volume started without error"
grep -q "startup_failed" "$RUN-ro.log" || fail "read-only start failed without the startup_failed log line"
if grep -q "listening on port" "$RUN-ro.log"; then fail "read-only start reported listening"; fi
pass "read-only volume fails visibly at startup (rc=$rc)"

# The failed read-only start must not have damaged the store: a normal start still holds the data.
docker rm "$NAME" > /dev/null
start_app
elapsed=$(wait_ready "$BASE" 30) || fail "not ready after the read-only attempt"
[ "$(note_field "$BASE" "$NOTE_ID" content)" = "# Survives replacement" ] || fail "note lost after read-only attempt"
pass "normal start after the read-only attempt is ready after ${elapsed}s and the note is intact"
stop_app
pass "stop after recovery exits 0 in ${STOP_SECONDS}s"

# --- concurrent writes to the running image, then a restart (T18, T19, T20; LOC-105) -------
# Creates (distinct keys, and reused keys sent twice at once), stale-ETag edits of one note, and
# a folder move racing a folder delete are sent at the same time. The recorded responses must meet
# the invariants in concurrency_checks.py. After a restart on the same volume, every acknowledged
# write must still be there. The negative control for those invariants is its --self-test mode.
docker rm "$NAME" > /dev/null
start_app
elapsed=$(wait_ready "$BASE" 30) || { docker logs "$NAME" >&2 || true; fail "not ready before concurrent writes"; }
python3 -I "$HERE/concurrency_checks.py" write --base "$BASE" --state "$CONC_STATE" \
  || fail "concurrent writes broke an invariant before the restart"
pass "concurrent writes before restart meet the invariants (ready after ${elapsed}s)"
stop_app
pass "stop after concurrent writes exits 0 in ${STOP_SECONDS}s"
docker start "$NAME" > /dev/null
elapsed=$(wait_ready "$BASE" 30) || { docker logs "$NAME" >&2 || true; fail "not ready after the restart"; }
python3 -I "$HERE/concurrency_checks.py" verify --base "$BASE" --state "$CONC_STATE" \
  || fail "storage or an invariant broke after the restart"
check_volume_mount
pass "storage intact after restart: every acknowledged write and folder outcome verified (ready after ${elapsed}s)"
stop_app
pass "stop after the restart exits 0 in ${STOP_SECONDS}s"

# --- small volume: full gives 507, reads still work, and recovery needs no restart --------
# A 1 MiB tmpfs bind mount stands in for a small volume. It is not a named volume, so this
# proves the 507 path only. The operator's step (more space) is simulated with a remount.
SMALL_DIR=$(mktemp -d /tmp/pc-small-XXXXXX)
sudo -n mount -t tmpfs -o size=1m,mode=0755 tmpfs "$SMALL_DIR" \
  || fail "cannot mount a 1 MiB tmpfs; this check needs passwordless sudo on the runner"
sudo -n chown 10001:10001 "$SMALL_DIR"
docker run --rm -v "$SMALL_DIR:/data" "$IMAGE" python -m api init > "$RUN-small-init.log" 2>&1 \
  || { cat "$RUN-small-init.log"; fail "init on the small volume failed"; }
pass "init on a 1 MiB tmpfs bind mount"

docker run -d --name "$SMALL_NAME" -p "127.0.0.1:$PORT:8080" -v "$SMALL_DIR:/data" "$IMAGE" > /dev/null
elapsed=$(wait_ready "$BASE" 30) || { docker logs "$SMALL_NAME" >&2 || true; fail "small-volume container not ready"; }
SMALL_NOTE=$(create_note "$BASE" "Small" "kept while the volume is small")

python3 - "$RUN-large.json" <<'PY'
import json, secrets, sys
text = secrets.token_urlsafe(196608)[:262144]
with open(sys.argv[1], 'w', encoding='utf-8') as f:
    json.dump({'title': 'Large', 'content': text}, f)
PY
FULL=0
wrote=0
for i in $(seq 1 20); do
  code=$(post_note_file "$BASE" "$RUN-large.json") || code=000
  if [ "$code" = 507 ]; then FULL=1; break; fi
  [ "$code" = 201 ] || { cat /tmp/pc-large.$$ >&2 || true; fail "large write $i: expected 201 or 507, got $code"; }
  wrote=$((wrote + 1))
done
[ "$FULL" = 1 ] || fail "small volume never reported 507 after $wrote writes"
grep -q '"storage_full"' /tmp/pc-large.$$ || fail "507 response is not the storage_full problem"
pass "full small volume gives 507 storage_full after $wrote writes"
[ "$(note_field "$BASE" "$SMALL_NOTE" content)" = "kept while the volume is small" ] || fail "reads failed while the volume is full"
pass "reads still work while the volume is full"

# Recovery: more space is made available, and the same running container accepts writes again.
# A 507 clears the app's readiness, so writes answer 503 until its background probe succeeds
# again (up to about 5 seconds). Only 503 or 507 is acceptable while waiting, then 201 is required.
sudo -n mount -o remount,size=8m "$SMALL_DIR" || fail "could not remount the tmpfs larger"
recovered=0
for i in $(seq 1 30); do
  code=$(post_note_file "$BASE" "$RUN-large.json") || code=000
  if [ "$code" = 201 ]; then recovered=1; break; fi
  if [ "$code" != 503 ] && [ "$code" != 507 ]; then
    cat /tmp/pc-large.$$ >&2 || true
    fail "write after more space: unexpected HTTP $code"
  fi
  sleep 1
done
[ "$recovered" = 1 ] || fail "writes did not recover within 30 seconds after more space"
[ "$(note_field "$BASE" "$SMALL_NOTE" content)" = "kept while the volume is small" ] || fail "note lost during recovery"
pass "writes recover after more space is available, with no container restart"

docker stop --time 30 "$SMALL_NAME" > /dev/null
small_code=$(docker inspect --format '{{.State.ExitCode}}' "$SMALL_NAME")
[ "$small_code" = 0 ] || fail "small-volume container stop exit code $small_code, expected 0"
pass "small-volume container stops with exit 0"
echo "image checks passed for $IMAGE"
