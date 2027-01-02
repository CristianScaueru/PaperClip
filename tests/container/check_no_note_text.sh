#!/usr/bin/env bash
# Fails (exit 1) when LOG contains note text that the documented client examples send.
# The strings are the fixed titles and bodies in docs/api/README.md and
# examples/python_client/smoke.py. A hit prints its position in the list, never the text.
# An unreadable log is an error (exit 2), not a pass.
#
# Usage: tests/container/check_no_note_text.sh LOG
set -euo pipefail

LOG=${1:?usage: check_no_note_text.sh LOG}
SENTINELS=(
  "first draft"
  "second draft"
  "Straße"
  "Plan"
  "Inbox"
  "Unfiled body"
  "must not land"
  "alpha"
  "beta"
  "Smoke"
  "stale write"
)

[ -r "$LOG" ] || { echo "ERROR: cannot read $LOG" >&2; exit 2; }

hits=0
for i in "${!SENTINELS[@]}"; do
  rc=0
  grep -F -q -- "${SENTINELS[$i]}" "$LOG" || rc=$?
  case $rc in
    0) echo "FAIL: $LOG contains example note text (list position $((i + 1)) of ${#SENTINELS[@]})" >&2
       hits=$((hits + 1)) ;;
    1) ;;
    *) echo "ERROR: grep failed on $LOG (exit $rc)" >&2; exit 2 ;;
  esac
done

[ "$hits" -eq 0 ]
