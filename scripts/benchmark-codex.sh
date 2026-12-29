#!/usr/bin/env bash
# Run two isolated, quota-consuming agent trials with the same prompt and model.
set -euo pipefail
umask 077
model=${1:?Usage: benchmark-codex.sh MODEL [EFFORT] [ledger|retrieval]}
effort=${2:-medium}
task=${3:-ledger}
case "$task" in ledger|retrieval) ;; *) exit 2 ;; esac
work=$(mktemp -d /tmp/codex-ab.XXXXXXXX)
printf 'Private benchmark artifacts: %s\n' "$work"
mkdir "$work/fixture"
if [[ $task == ledger ]]; then
cat > "$work/fixture/ledger.py" <<'PY'
def total(entries):
    """Return the net balance in integer cents."""
    return sum(row['cents'] for row in entries)
PY
cat > "$work/fixture/test_ledger.py" <<'PY'
import unittest
from ledger import total

class TestLedger(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total([{'cents': 80}, {'cents': -20}]), 60)
    def test_void_entries(self):
        self.assertEqual(total([{'cents': 80}, {'cents': 10, 'void': True}]), 80)
    def test_empty(self):
        self.assertEqual(total([]), 0)
PY
prompt='Fix ledger.total so entries with void=True are excluded, retaining signed cents and empty-list behavior. Do not modify the test file. Run the tests, and report the result briefly.'
else
  command -v codegraph >/dev/null
  cat > "$work/fixture/ledger.py" <<'PY'
def normalize(value):
    return value.strip().lower()

def process(value):
    return normalize(value)

def validate(value):
    return bool(normalize(value))
PY
  cat > "$work/fixture/test_ledger.py" <<'PY'
import unittest
from ledger import normalize, process, validate

class TestNormalize(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize('  A  B\tC '), 'a b c')
    def test_process(self):
        self.assertEqual(process(' A    B '), 'a b')
    def test_validate(self):
        self.assertFalse(validate('  '))
PY
  for i in $(seq 1 250); do
    printf '# normalize is defined elsewhere.\ndef unrelated_%s(value):\n    return value + %s\n' "$i" "$i" > "$work/fixture/module_$i.py"
  done
  prompt='Fix normalize so it also collapses internal whitespace into single spaces. Identify its direct function callers by name. Do not modify other source files or tests. Run the tests and report results and caller names briefly.'
fi
failed=0
for variant in standard optimized; do
  cp -r "$work/fixture" "$work/$variant"
  profile=()
  if [[ $variant == optimized ]]; then
    profile=(--profile efficient)
    if [[ $task == retrieval ]]; then
      export CODEGRAPH_NO_DAEMON=1 CODEGRAPH_NO_WATCH=1 CODEGRAPH_NO_UPDATE_CHECK=1 DO_NOT_TRACK=1
      start_index=$(date +%s%N)
      (cd "$work/$variant" && codegraph init --yes --local-only .) > "$work/index.log" 2>&1
      printf 'optimized index_ms=%s\n' "$((($(date +%s%N)-start_index)/1000000))"
      printf 'Use CodeGraph CLI to identify callers (codegraph callers SYMBOL --path .); verify relevant source directly.\n' > "$work/$variant/AGENTS.md"
    fi
  fi
  start=$(date +%s%N)
  status=0
  (cd "$work/$variant" && codex --ask-for-approval never exec --ephemeral --skip-git-repo-check --sandbox danger-full-access --model "$model" --effort "$effort" "${profile[@]}" --json "$prompt" </dev/null) > "$work/$variant.jsonl" 2> "$work/$variant.stderr" || status=$?
  end=$(date +%s%N)
  tests=0
  (cd "$work/$variant" && python3 -m unittest -q) > "$work/$variant.tests" 2>&1 || tests=$?
  unchanged=no
  if cmp -s "$work/fixture/test_ledger.py" "$work/$variant/test_ledger.py"; then unchanged=yes; fi
  if [[ $status != 0 || $tests != 0 || $unchanged != yes ]]; then failed=1; fi
  printf '%s elapsed_ms=%s codex_exit=%s tests_exit=%s tests_unchanged=%s\n' "$variant" "$(((end-start)/1000000))" "$status" "$tests" "$unchanged"
  jq -c 'select(.type == "turn.completed") | .usage' "$work/$variant.jsonl" || true
  printf 'command_calls='
  jq -s '[.[] | select(.type == "item.completed" and .item.type == "command_execution")] | length' "$work/$variant.jsonl" || true
  if [[ $task == retrieval ]]; then
    jq -r 'select(.type == "item.completed" and .item.type == "agent_message") | .item.text' "$work/$variant.jsonl" | tail -10
  fi
done
exit "$failed"
