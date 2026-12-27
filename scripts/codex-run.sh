#!/usr/bin/env bash
# Run a command exactly once, preserving its status and a full private log.
set -u
if [[ $# -eq 0 ]]; then
  echo "Usage: codex-run COMMAND [ARG ...]" >&2
  exit 2
fi
umask 077
log_dir=$(mktemp -d "${TMPDIR:-/tmp}/codex-run.XXXXXXXX") || exit 1
log="$log_dir/output.log"
printf 'Full log: %s\n' "$log"
status=0
"$@" >"$log" 2>&1 || status=$?
printf 'Exit status: %s\n' "$status"
printf 'Output: %s bytes, %s lines\n' "$(wc -c < "$log")" "$(wc -l < "$log")"
if [[ $status -eq 0 ]]; then
  tail -c 8192 "$log" | tail -n 20
else
  tail -c 16384 "$log" | tail -n 80
fi
exit "$status"
