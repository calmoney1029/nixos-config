#!/usr/bin/env bash
# Synthetic source tree, without indexing any personal or project files.
set -euo pipefail
umask 077
export CODEGRAPH_NO_DAEMON=1 CODEGRAPH_NO_WATCH=1 CODEGRAPH_NO_UPDATE_CHECK=1 DO_NOT_TRACK=1
work=$(mktemp -d /tmp/codex-retrieval.XXXXXXXX)
mkdir "$work/src"
cat > "$work/src/core.py" <<'PY'
def normalize(value):
    return value.strip().lower()
PY
cat > "$work/src/pipeline.py" <<'PY'
from core import normalize

def process(value):
    return normalize(value)

def validate(value):
    return bool(normalize(value))
PY
for i in $(seq 1 250); do
  printf '# normalize is defined elsewhere.\ndef unrelated_%s(value):\n    return value + %s\n' "$i" "$i" > "$work/src/module_$i.py"
done
cd "$work"
printf 'Fixture: %s\n' "$work"
measure() {
  local label=$1 start end
  shift
  start=$(date +%s%N)
  "$@" > "$work/$label.out"
  end=$(date +%s%N)
  printf '%s elapsed_ms=%s bytes=%s\n' "$label" "$(((end-start)/1000000))" "$(wc -c < "$work/$label.out")"
}
measure index codegraph init --yes --local-only .
for run in 1 2 3; do
  measure "rg-$run" rg -n normalize src
  measure "rg-specific-$run" rg -n 'normalize\(' src
  measure "graph-$run" codegraph --no-color callers normalize --path .
done
printf '\ndef clean(value):\n    return normalize(value)\n' >> src/pipeline.py
measure sync codegraph sync .
measure updated codegraph --no-color callers normalize --path .
cat "$work/graph-3.out" "$work/updated.out"
printf 'Index size: '; du -sh .codegraph
