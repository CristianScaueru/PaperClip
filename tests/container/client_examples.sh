#!/usr/bin/env bash
# Runs the client examples from docs/api/README.md exactly as written, against one image
# started the way the docs address it (http://localhost:8080). Then fails if the container's
# logs contain any note text the examples sent (check_no_note_text.sh). The example commands
# are extracted from the docs at run time, so the docs and this check cannot drift apart.
#
# Usage: tests/container/client_examples.sh IMAGE OUTPUT_DIR
# Requires: docker, curl, python3, and `python` (the docs' command name). The client uses only
# the Python standard library. Uses port 8080 on loopback and one disposable named volume.
# OUTPUT_DIR receives the example output, the service log and the leak-check negative control.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
IMAGE=${1:?usage: client_examples.sh IMAGE OUTPUT_DIR}
OUT=${2:?usage: client_examples.sh IMAGE OUTPUT_DIR}
RUN=pc-client-$$
NAME="$RUN-app"
VOL="$RUN-data"
DOC="$ROOT/docs/api/README.md"
# shellcheck source=lib.sh
. "$HERE/lib.sh"

mkdir -p "$OUT"
cleanup() {
  docker rm -f "$NAME" > /dev/null 2>&1 || true
  docker volume rm "$VOL" > /dev/null 2>&1 || true
  pc_cleanup_tmp
}
trap cleanup EXIT

# 1. Take the two example commands from the docs: the Python block and the smoke-test command.
python3 - "$DOC" "$OUT/python-example.py" "$OUT/smoke-command.txt" <<'PY' || fail "could not extract the examples from docs/api/README.md"
import re, sys
doc, py_out, cmd_out = sys.argv[1:4]
text = open(doc, encoding='utf-8').read()
section = text.split('## Using the example client', 1)[1].split('\n## ', 1)[0]
py = re.findall(r'^```python\n(.*?)^```', section, re.S | re.M)
sh = re.findall(r'^```bash\n(.*?)^```', section, re.S | re.M)
if len(py) != 1 or len(sh) != 1:
    raise SystemExit(f'expected one python and one bash block, found {len(py)} and {len(sh)}')
smoke = [line for line in sh[0].splitlines() if line.startswith('python examples/python_client/smoke.py ')]
if len(smoke) != 1:
    raise SystemExit('expected exactly one smoke-test command in the bash block')
open(py_out, 'w', encoding='utf-8').write(py[0])
open(cmd_out, 'w', encoding='utf-8').write(smoke[0] + '\n')
PY
pass "examples extracted from docs/api/README.md"

# 2. Start the image the way the docs address it: fresh volume, explicit init, then serve.
docker volume create "$VOL" > /dev/null
docker run --rm -v "$VOL:/data" "$IMAGE" python -m api init > "$OUT/init.log" 2>&1 \
  || { cat "$OUT/init.log" >&2; fail "init on a fresh volume failed"; }
docker run -d --name "$NAME" -p 127.0.0.1:8080:8080 -v "$VOL:/data" "$IMAGE" > /dev/null
wait_ready http://localhost:8080 60 > /dev/null \
  || { docker logs "$NAME" >&2 || true; fail "container not ready on http://localhost:8080 within 60 seconds"; }
pass "container ready on http://localhost:8080"

# 3. Run the examples from the repository root, as the docs do.
cd "$ROOT"
python "$OUT/python-example.py" > "$OUT/python-example.out" 2>&1 \
  || { cat "$OUT/python-example.out" >&2; fail "documented Python example failed"; }
# The example prints the ID of each note its search finds. Exactly one must be printed, so an
# example that silently finds nothing fails the job.
[ "$(grep -c . "$OUT/python-example.out")" -eq 1 ] \
  || { cat "$OUT/python-example.out" >&2; fail "documented Python example must print exactly one note ID"; }
pass "documented Python example ran verbatim and printed one note ID"

bash -c "$(cat "$OUT/smoke-command.txt")" > "$OUT/smoke.out" 2>&1 \
  || { cat "$OUT/smoke.out" >&2; fail "documented smoke-test command failed"; }
grep -q '^smoke test passed$' "$OUT/smoke.out" || { cat "$OUT/smoke.out" >&2; fail "smoke test did not report success"; }
pass "documented smoke-test command ran verbatim and passed"

# 4. Leak check on the service logs. An empty or listener-less log would prove nothing, so it
#    must show the listener first.
docker logs "$NAME" > "$OUT/service.log" 2>&1
grep -q 'listening on port 8080' "$OUT/service.log" \
  || fail "service log shows no listener; the leak check would prove nothing"
bash "$HERE/check_no_note_text.sh" "$OUT/service.log" \
  || fail "service logs contain example note text"
pass "service logs contain no example note text"

# 5. Negative control: the same check must fail on a log that does contain example note text.
printf 'negative control: first draft\n' > "$OUT/negative-control.log"
if bash "$HERE/check_no_note_text.sh" "$OUT/negative-control.log" 2> /dev/null; then
  fail "leak check passed its negative control"
fi
pass "leak check fails on its negative control"
echo "client examples passed for $IMAGE"
