#!/usr/bin/env bash
# The image must not depend on the build machine's file permissions (LOC-142).
#
# Exports the committed tree into a scratch directory under umask 077 and removes all group and
# other permissions, the way a checkout on a host with a restrictive umask looks. It then builds
# the image from that copy and checks that the container starts as its non-root user, that `/`
# and `/api/` answer, and that the app files are readable but not writable by that user.
#
# Usage: tests/container/restrictive_checkout.sh [HOST_PORT]   (run from the repository root)
# Requires: git, docker with the daemon reachable, curl.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
PORT=${1:-18290}
BASE="http://127.0.0.1:$PORT"
RUN=pc-umask-$$
IMAGE="paperclip:$RUN"
NAME="$RUN-app"
VOL="$RUN-data"
SRC=$(mktemp -d)
# shellcheck source=lib.sh
. "$HERE/lib.sh"

cleanup() {
  docker rm -f "$NAME" > /dev/null 2>&1 || true
  docker volume rm "$VOL" > /dev/null 2>&1 || true
  docker image rm "$IMAGE" > /dev/null 2>&1 || true
  rm -rf "$SRC"
}
trap cleanup EXIT

# 1. A copy of the committed tree with owner-only permissions.
(umask 077 && git -C "$ROOT" archive --format=tar HEAD | tar -x -C "$SRC")
chmod -R go-rwx "$SRC"
mode=$(stat -c '%a' "$SRC/api/app.py")
[ "$mode" = 600 ] || fail "precondition: api/app.py in the scratch copy should be 600, is $mode"
dmode=$(stat -c '%a' "$SRC/api")
[ "$dmode" = 700 ] || fail "precondition: api/ in the scratch copy should be 700, is $dmode"
pass "scratch checkout is owner-only (api/ $dmode, api/app.py $mode)"

# 2. Build from it.
docker build -q -t "$IMAGE" "$SRC" > /dev/null || fail "image build from the owner-only checkout"
pass "image builds from the owner-only checkout"

# 3. Initialise a fresh volume and start the container.
docker volume create "$VOL" > /dev/null
docker run --rm -v "$VOL:/data" "$IMAGE" python -m api init > /dev/null 2>&1 \
  || fail "python -m api init in the image built from the owner-only checkout"
docker run -d --name "$NAME" -p "127.0.0.1:$PORT:8080" -v "$VOL:/data" "$IMAGE" > /dev/null
if ! secs=$(wait_ready "$BASE" 30); then
  docker logs "$NAME" 2>&1 | tail -n 20 >&2 || true
  fail "container did not become ready within 30 s"
fi
pass "container is ready after ${secs}s"
expect_status "$BASE/" 200 text/html "/ (web app)"
code=$(curl -s -o /dev/null -w '%{http_code}' -H 'Accept: application/json' "$BASE/api/") || code=000
[ "$code" = 200 ] || fail "/api/: expected HTTP 200, got $code"
pass "/api/ (entry document) -> 200"

# 4. Runtime user and file modes inside the container.
uid=$(docker exec "$NAME" id -u)
[ "$uid" = 10001 ] || fail "container runs as uid $uid, expected the non-root 10001"
pass "container runs as non-root uid 10001"
for path in /app/api /app/api/app.py /app/web/dist/index.html; do
  docker exec "$NAME" test -r "$path" || fail "$path is not readable by the runtime user"
  if docker exec "$NAME" test -w "$path"; then fail "$path is writable by the runtime user"; fi
done
pass "app files are readable and not writable by the runtime user"
docker exec "$NAME" test -w /data || fail "/data is not writable by the runtime user"
pass "/data is writable by the runtime user"

printf 'restrictive checkout checks passed: %s\n' "$PC_PASSES"
