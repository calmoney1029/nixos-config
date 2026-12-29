#!/usr/bin/env python3
"""Two quota-consuming trials, identical synthetic task and model."""
import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("model")
args = parser.parse_args()
os.umask(0o077)
work = Path(tempfile.mkdtemp(prefix="codex-effort-"))
print(f"Private artifacts: {work}", flush=True)
prompt = """Fix ledger.py total to ignore void entries, preserving signed integer cents.
Run python3 -m unittest -q. Edit only ledger.py. Report briefly."""
for effort in ("medium", "low"):
    repo = work / effort
    repo.mkdir()
    (repo / "ledger.py").write_text("def total(entries):\n    return sum(row['cents'] for row in entries)\n")
    tests = """import unittest
from ledger import total
class TestLedger(unittest.TestCase):
    def test_signed(self):
        self.assertEqual(total([{'cents': 50}, {'cents': -20}]), 30)
    def test_void(self):
        self.assertEqual(total([{'cents': 50}, {'cents': 20, 'void': True}]), 50)
    def test_empty(self):
        self.assertEqual(total([]), 0)
"""
    (repo / "test_ledger.py").write_text(tests)
    command = ["codex", "--ask-for-approval", "never", "exec", "--ephemeral",
               "--skip-git-repo-check", "--sandbox", "workspace-write",
               "--web-search", "disabled", "--no-subagents", "--model", args.model,
               "--effort", effort, "--json", prompt]
    start = time.monotonic()
    with (work / f"{effort}.jsonl").open("w") as out, (work / f"{effort}.stderr").open("w") as err:
        proc = subprocess.run(command, cwd=repo, stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=180)
    elapsed = time.monotonic() - start
    # RUSAGE_CHILDREN is a high-water mark across children of this process.
    peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    events = [json.loads(line) for line in (work / f"{effort}.jsonl").read_text().splitlines()]
    usage = next((e["usage"] for e in reversed(events) if e.get("type") == "turn.completed"), {})
    if "input_tokens" in usage and "cached_input_tokens" in usage:
        usage["uncached_input_tokens"] = usage["input_tokens"] - usage["cached_input_tokens"]
    calls = sum(e.get("type") == "item.completed" and e.get("item", {}).get("type") == "command_execution" for e in events)
    check = subprocess.run(["python3", "-m", "unittest", "-q"], cwd=repo, capture_output=True)
    print(json.dumps({"effort": effort, "elapsed_seconds": round(elapsed, 3), "exit": proc.returncode,
                      "child_peak_rss_kib_high_water": peak, "command_calls": calls,
                      "tests_exit": check.returncode, "tests_unchanged": (repo / "test_ledger.py").read_text() == tests,
                      "usage": usage}), flush=True)
