#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d "${TMPDIR:-/tmp}/codex-benchmark.XXXXXXXX")
awk 'BEGIN {for (i=1; i<=10000; i++) printf "[build] compiled source_%05d.c successfully\n", i}' > "$work/raw.log"
./scripts/codex-run.sh cat "$work/raw.log" > "$work/bounded.log"
wc -lc "$work/raw.log" "$work/bounded.log"
awk -v raw="$(wc -c < "$work/raw.log")" -v bounded="$(wc -c < "$work/bounded.log")" \
  'BEGIN {printf "Terminal byte reduction: %.2f%%\n", 100*(1-bounded/raw)}'
status=0
./scripts/codex-run.sh bash -c 'echo "error: expected failure" >&2; exit 37' > "$work/failure.log" || status=$?
[[ $status -eq 37 ]]
echo "Failure exit code preserved: $status"
echo "Benchmark fixture and outputs: $work"
