#!/usr/bin/env bash
# Host-process lifecycle check for the production path (python -m api serve, Waitress).
# Needs no Docker. Covers: first-use init, readiness timing, route behaviour,
# a committed write, SIGTERM drain within the stop grace, a second instance refused
# by the ownership lock, reuse after restart, and a missing store failing visibly.
#
# Usage: tests/container/process_lifecycle.sh [PYTHON]   (default: python3)
# Requires the pinned requirements (waitress) to be importable by PYTHON.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
PY=${1:-python3}
PORT=${PORT:-18180}
BASE="http://127.0.0.1:$PORT"
WORK=$(mktemp -d)
# shellcheck source=lib.sh
. "$HERE/lib.sh"

PID=""
cleanup() {
  if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then kill -KILL "$PID" 2>/dev/null || true; fi
  pc_cleanup_tmp
  rm -rf "$WORK"
}
trap cleanup EXIT

cd "$ROOT"
ASSETS="$WORK/assets"
mkdir -p "$ASSETS"
printf '<!doctype html><title>PaperClip test</title>' > "$ASSETS/index.html"
DATA="$WORK/data"
mkdir -p "$DATA"

# 1. Ordinary start on an uninitialized directory must refuse and create no database.
set +e
"$PY" -m api serve --data "$DATA" --assets "$ASSETS" --port "$PORT" > "$WORK/uninit.log" 2>&1
rc=$?
set -e
[ "$rc" -ne 0 ] || fail "serve on uninitialized data directory exited 0"
[ ! -e "$DATA/paperclip.sqlite3" ] || fail "serve created a database without initialization"
pass "uninitialized store refuses to start (rc=$rc)"

# 2. Explicit initialization.
"$PY" -m api init --data "$DATA" > "$WORK/init.log" 2>&1 || fail "init failed"
pass "explicit init succeeds"

# 3. Second init on the same store must refuse and leave it untouched.
set +e
"$PY" -m api init --data "$DATA" > "$WORK/reinit.log" 2>&1
rc=$?
set -e
[ "$rc" -ne 0 ] || fail "re-init of an initialized store exited 0"
pass "re-init refused (rc=$rc)"

# start_server: runs serve in this shell so $! is the server process.
start_server() {
  "$PY" -m api serve --data "$DATA" --assets "$ASSETS" --port "$PORT" > "$WORK/server.log" 2>&1 &
  PID=$!
}

start_server
elapsed=$(wait_ready "$BASE" 30) || { cat "$WORK/server.log"; fail "not ready within 30 seconds"; }
pass "ready after ${elapsed}s (limit 30s)"

# 4. Routes: web at /, SPA note route, JSON API, no HTML fallback for API or health.
expect_status "$BASE/" 200 text/html "web root"
expect_status "$BASE/notes/abc123" 200 text/html "direct note route falls back to web app"
expect_status "$BASE/api/" 200 application/json "API discovery"
expect_status "$BASE/api/v1/does-not-exist" 404 problem+json "unknown API route is JSON 404"
expect_status "$BASE/health/does-not-exist" 404 "" "unknown health route is 404"
expect_status "$BASE/api/v1/notes" 200 application/json "note list"

# 5. Committed write, then a read that must return it.
NOTE_ID=$(create_note "$BASE" "Lifecycle" "# Survives restart")
[ "$(note_field "$BASE" "$NOTE_ID" content)" = "# Survives restart" ] || fail "note content mismatch before restart"
pass "note created and read back"

# 6. A second instance on the same store must be refused by the ownership lock.
set +e
"$PY" -m api serve --data "$DATA" --assets "$ASSETS" --port "$((PORT + 1))" > "$WORK/second.log" 2>&1
rc=$?
set -e
[ "$rc" -ne 0 ] || fail "second instance started on an owned data directory"
grep -q "Another instance owns this data directory" "$WORK/second.log" || fail "second instance failed without the ownership message"
pass "second instance refused by ownership lock"

# 7. SIGTERM: process must drain and exit 0 well inside the 30-second stop grace (H02: 20s).
STOP_START=$(date +%s)
kill -TERM "$PID"
set +e
wait "$PID"
rc=$?
set -e
STOP_END=$(date +%s)
PID=""
[ "$rc" -eq 0 ] || { cat "$WORK/server.log"; fail "SIGTERM exit code $rc, expected 0"; }
[ $((STOP_END - STOP_START)) -le 20 ] || fail "SIGTERM shutdown took $((STOP_END - STOP_START))s (limit 20s)"
grep -q "Traceback" "$WORK/server.log" && { cat "$WORK/server.log"; fail "shutdown logged a traceback"; }
pass "SIGTERM exits 0 in $((STOP_END - STOP_START))s"

# 8. Reuse: restart on the same store; the acknowledged note must still be there.
start_server
elapsed=$(wait_ready "$BASE" 30) || { cat "$WORK/server.log"; fail "restart not ready within 30 seconds"; }
pass "restart ready after ${elapsed}s"
[ "$(note_field "$BASE" "$NOTE_ID" content)" = "# Survives restart" ] || fail "note missing after restart"
pass "acknowledged note survives restart"
kill -TERM "$PID"
set +e
wait "$PID"
rc=$?
set -e
PID=""
[ "$rc" -eq 0 ] || fail "second SIGTERM exit code $rc, expected 0"
pass "second SIGTERM exits 0"

# 9. Missing store: the database file removed from an initialized directory must fail visibly.
MISSING="$WORK/missing"
cp -r "$DATA" "$MISSING"
rm -f "$MISSING/paperclip.sqlite3"
set +e
"$PY" -m api serve --data "$MISSING" --assets "$ASSETS" --port "$PORT" > "$WORK/missing.log" 2>&1
rc=$?
set -e
[ "$rc" -ne 0 ] || fail "serve with a missing database exited 0"
[ ! -e "$MISSING/paperclip.sqlite3" ] || fail "serve recreated the missing database"
pass "missing database fails visibly without recreating it (rc=$rc)"

echo "process lifecycle checks passed: $PC_PASSES"
