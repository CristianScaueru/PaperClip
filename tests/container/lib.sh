# Shared helpers for the lifecycle and image checks. Sourced, never executed.
# Every check prints PASS/FAIL lines; the first failure aborts with a non-zero status.

PC_PASSES=0

pass() {
  PC_PASSES=$((PC_PASSES + 1))
  printf 'PASS %s\n' "$1"
}

fail() {
  printf 'FAIL %s\n' "$1" >&2
  exit 1
}

# expect_status URL EXPECTED_STATUS [EXPECTED_TYPE_SUBSTRING] [label]
expect_status() {
  local url=$1 want=$2 type_part=${3:-} label=${4:-$1}
  local got
  got=$(curl -s -o /tmp/pc-body.$$ -D /tmp/pc-head.$$ -w '%{http_code}' "$url") || got=000
  if [ "$got" != "$want" ]; then
    fail "$label: expected HTTP $want, got $got"
  fi
  if [ -n "$type_part" ] && ! grep -qi "^content-type: .*$type_part" /tmp/pc-head.$$; then
    fail "$label: content-type does not contain '$type_part'"
  fi
  pass "$label -> $want"
}

# wait_ready BASE_URL TIMEOUT_SECONDS -> prints elapsed whole seconds on stdout
wait_ready() {
  local base=$1 limit=$2 start now code
  start=$(date +%s)
  while :; do
    code=$(curl -s -o /dev/null -w '%{http_code}' "$base/health/ready") || code=000
    if [ "$code" = 200 ]; then
      now=$(date +%s)
      echo $((now - start))
      return 0
    fi
    now=$(date +%s)
    if [ $((now - start)) -ge "$limit" ]; then
      return 1
    fi
    sleep 1
  done
}

# create_note BASE_URL TITLE CONTENT -> prints "id" on stdout; fails on non-201
create_note() {
  local base=$1 title=$2 content=$3 key body code
  key=$(python3 -c 'import secrets; print(secrets.token_hex(16))')
  body=$(python3 -c 'import json,sys; print(json.dumps({"title": sys.argv[1], "content": sys.argv[2]}))' "$title" "$content")
  code=$(curl -s -o /tmp/pc-create.$$ -w '%{http_code}' \
    -H 'Accept: application/json' -H 'Content-Type: application/json' \
    -H "Idempotency-Key: $key" -X POST --data "$body" "$base/api/v1/notes") || code=000
  if [ "$code" != 201 ]; then
    cat /tmp/pc-create.$$ >&2 || true
    fail "create note: expected HTTP 201, got $code"
  fi
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "/tmp/pc-create.$$"
}

# note_field BASE_URL NOTE_ID FIELD -> prints the field of a note
note_field() {
  local base=$1 id=$2 field=$3 code
  code=$(curl -s -o /tmp/pc-note.$$ -w '%{http_code}' -H 'Accept: application/json' "$base/api/v1/notes/$id") || code=000
  [ "$code" = 200 ] || fail "read note $id: expected HTTP 200, got $code"
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "/tmp/pc-note.$$" "$field"
}

pc_cleanup_tmp() {
  rm -f /tmp/pc-body.$$ /tmp/pc-head.$$ /tmp/pc-create.$$ /tmp/pc-note.$$
}
