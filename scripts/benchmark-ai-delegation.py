#!/usr/bin/env python3
"""Compare Codex-only and Codex-managed Antigravity on an isolated engineering fixture."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import ai_protocol as protocol

SOURCES = {
    "jobs.py": '''def normalize_job(row):
    return {"id": row["id"], "priority": row.get("priority", 0)}
''',
    "batch.py": '''from jobs import normalize_job


def select_jobs(rows, limit=None):
    jobs = [normalize_job(row) for row in rows]
    return jobs[:limit]
''',
    ".gitignore": "__pycache__/\n",
    "test_batch.py": '''import copy
import unittest
from jobs import normalize_job
from batch import select_jobs


class JobTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_job({"id": " abc "}), {"id": "abc", "priority": 0})

    def test_invalid(self):
        for row in ({}, {"id": " "}, {"id": 1}, {"id": "x", "priority": True},
                    {"id": "x", "priority": -1}, {"id": "x", "priority": 10},
                    {"id": "x", "priority": "3"}, {"id": "x", "disabled": True}):
            self.assertIsNone(normalize_job(row))

    def test_disabled_false(self):
        self.assertEqual(normalize_job({"id": "a", "disabled": False, "priority": 9}),
                         {"id": "a", "priority": 9})

    def test_deduplicate_and_sort(self):
        rows = [{"id": " a ", "priority": 1}, {"id": "b", "priority": 5},
                {"id": "c", "priority": 5}, {"id": "a", "priority": 5},
                {"id": "d", "priority": 9, "disabled": True}, {"id": "e"}]
        self.assertEqual(select_jobs(rows), [{"id": "a", "priority": 5},
                         {"id": "b", "priority": 5}, {"id": "c", "priority": 5},
                         {"id": "e", "priority": 0}])

    def test_limit(self):
        rows = [{"id": "a"}, {"id": "b", "priority": 9}]
        self.assertEqual(select_jobs(rows, 1), [{"id": "b", "priority": 9}])
        self.assertEqual(select_jobs(rows, 0), [])
        for invalid in (-1, True, 1.5, "1"):
            with self.assertRaises(ValueError):
                select_jobs(rows, invalid)

    def test_input_unchanged(self):
        rows = [{"id": " a ", "priority": 2}, {"id": "a", "priority": 3}]
        original = copy.deepcopy(rows)
        select_jobs(rows)
        self.assertEqual(rows, original)

    def test_empty(self):
        self.assertEqual(select_jobs([]), [])
''',
}
OBJECTIVE = """Implement job selection in jobs.py and batch.py. normalize_job accepts a dict, returns only id (trimmed nonempty string) and priority (integer 0..9, default 0, bool invalid), or None for invalid jobs or disabled=True. select_jobs skips invalid entries, deduplicates normalized IDs keeping the highest priority, sorts descending priority (ties in first valid ID appearance order), and applies limit after sorting. limit=None means no limit; other limits must be nonnegative integers excluding bool, otherwise raise ValueError. Preserve input rows. Edit only jobs.py and batch.py; do not change tests. Run python3 -m unittest -q and report briefly."""
REPAIR = """Follow-up acceptance check fails because select_jobs has no min_priority keyword. Add optional min_priority=0; it must be an integer 0..9 excluding bool, otherwise ValueError. Filter deduplicated jobs to those at or above this priority before applying limit. Preserve all earlier behavior. Edit only batch.py if possible; leave tests unchanged. Run python3 -m unittest -q and report the result briefly."""


def run(cmd, cwd, **kwargs):
    return subprocess.run(cmd, cwd=cwd, text=True, **kwargs)


def fixture(root, name):
    base, worktree = root / f"{name}-repo", root / name
    base.mkdir()
    for key, value in SOURCES.items():
        (base / key).write_text(value)
    run(["git", "init", "-q", "-b", "main"], base, check=True)
    run(["git", "add", "."], base, check=True)
    run(["git", "-c", "user.name=Benchmark", "-c", "user.email=benchmark@example.invalid", "commit", "-qm", "Fixture"], base, check=True)
    run(["git", "worktree", "add", "-qb", "trial", str(worktree)], base, check=True)
    return worktree


def events(path):
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def verify(repo, root, name):
    result = run(["python3", "-m", "unittest", "-q"], repo, capture_output=True)
    (root / f"{name}.tests").write_text(result.stdout + result.stderr)
    changed = run(["git", "status", "--porcelain"], repo, capture_output=True, check=True).stdout.splitlines()
    allowed = all(row[3:] in {"jobs.py", "batch.py"} for row in changed)
    unchanged = all((repo / p).read_text() == SOURCES[p] for p in ("test_batch.py", ".gitignore"))
    mutation = run(["git", "diff", "--check"], repo, capture_output=True).returncode == 0
    return {"test_exit": result.returncode, "tests_unchanged": unchanged,
            "changes_in_scope": allowed, "diff_check": mutation,
            "changed_files": changed, "passed": result.returncode == 0 and unchanged and allowed and mutation}


def codex_trial(root, name, repo, model, effort):
    if name in {"protocol-text", "protocol-json"}:
        objective = ("Implement job selection: normalize_job returns only id (trimmed nonempty string) and priority "
                     "(integer 0..9, default 0, bool invalid), or None for invalid jobs or disabled=True. "
                     "select_jobs skips invalid entries, deduplicates IDs keeping highest priority, sorts descending "
                     "priority (ties in first valid ID appearance order), applies limit after sorting. "
                     "limit=None means no limit; other limits must be nonnegative integers excluding bool, "
                     "otherwise raise ValueError. Preserve input rows.")
        constraints = ["Edit only jobs.py and batch.py; leave tests unchanged.",
                       "Report concise status and unresolved issues. Manager runs acceptance independently; do not bypass sandbox."]
        files = ["jobs.py", "batch.py", "test_batch.py"]
        checks = [["python3", "-m", "unittest", "-q"]]
        if name == "protocol-json":
            payload = protocol.compact({"v": 1, "objective": objective, "constraints": constraints, "files": files,
                                        "scope": ["jobs.py", "batch.py"], "checks": checks})
            flag = " --task-json"
        else:
            payload = objective + "\n" + "\n".join(constraints) + "\nFiles: " + ", ".join(files) + "\nAllowed changes: jobs.py, batch.py. Acceptance: python3 -m unittest -q."
            flag = ""
        instructions = ("This controlled benchmark uses only the current disposable workspace. Do not implement changes yourself, "
                        "read additional skills or call additional AI workers. Execute exactly the following worker command once "
                        "with the supplied stdin, then verify independently. Batch worker, git diff --check, targeted diff and tests "
                        "in one shell invocation and one tool code cell. If terminal yields a session, loop within the same cell "
                        "on tools.write_stdin (30s wait); if the outer cell yields, wait up to 60s. Print only completion evidence. "
                        "If the worker fails, report failure. Review the actual diff.\n"
                        f"ai-task antigravity --cloud --edit --cwd . --timeout 180{flag} <<'AI_TASK' && "
                        "git diff --check && git diff -- jobs.py batch.py && python3 -m unittest -q\n"
                        + payload + "\nAI_TASK\n")
        prompt = instructions
    elif name == "direct":
        instructions = "Complete this benchmark yourself using local tools. Do not delegate to another model. "
        prompt = instructions + OBJECTIVE
    else:
        instructions = ("This is the delegated benchmark. Use the installed ai-task Antigravity worker to implement the entire task. "
                        "Run ai-task antigravity --cloud --edit --cwd . --timeout 180 with the objective below on stdin. "
                        "Review the actual diff and independently run tests. Do not implement the requested changes yourself; if the worker fails, report failure. "
                        "Use only the current synthetic workspace. ")
        if name == "optimized":
            instructions += ("Minimize Codex tool turns: batch the worker call, git diff --check, git diff -- jobs.py batch.py, "
                             "and python3 -m unittest -q in one shell command with &&. Run it in a single tool code cell. "
                             "If the shell yields a running session, use a loop within that same cell to await terminal completion "
                             "(tools.write_stdin with yield_time_ms 30000) and print the final output only. If the code cell yields, "
                             "wait for up to 60 seconds per call. Avoid separate model turns for each progress poll. "
                             "You already have the delegation instructions in this prompt; no additional skill read is needed in this synthetic benchmark. ")
        prompt = instructions + OBJECTIVE
    cmd = ["codex", "--ask-for-approval", "never", "exec", "--ephemeral", "--sandbox", "danger-full-access",
           "--web-search", "disabled", "--no-subagents", "--no-read-memories", "--model", model,
           "--effort", effort, "--json", prompt]
    log = root / f"{name}.jsonl"
    start = time.monotonic()
    with log.open("w") as stdout, (root / f"{name}.stderr").open("w") as stderr:
        try:
            status = run(cmd, repo, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, timeout=400).returncode
        except subprocess.TimeoutExpired:
            status = 124
    elapsed = time.monotonic() - start
    observed = list(events(log))
    usage = next((event.get("usage", {}) for event in reversed(observed) if event.get("type") == "turn.completed"), {})
    if "input_tokens" in usage and "cached_input_tokens" in usage:
        usage["uncached_input_tokens"] = usage["input_tokens"] - usage["cached_input_tokens"]
    if "input_tokens" in usage and "output_tokens" in usage:
        usage["total_tokens"] = usage["input_tokens"] + usage["output_tokens"]
    checks = verify(repo, root, name)
    tool_calls = sum(event.get("type") == "item.completed" and event.get("item", {}).get("type") == "tool_call" for event in observed)
    return {"trial": name, "exit": status, "seconds": round(elapsed, 2), "codex_usage": usage,
            "codex_tool_calls": tool_calls, **checks}


def usage_log():
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "ai-task/usage.jsonl"


def worker_entries(repo):
    return [event for event in events(usage_log()) if event.get("workspace") == str(repo.resolve()) and event.get("worker") == "antigravity"]


def repair_trial(root, repo):
    original = worker_entries(repo)
    if not original or not original[-1].get("task_id") or not original[-1].get("conversation_id"):
        return {"trial": "repair", "passed": False, "reason": "No recorded conversation available"}
    task_id = original[-1]["task_id"]
    start = time.monotonic()
    proc = run(["ai-task", "antigravity", "--cloud", "--edit", "--cwd", str(repo), "--timeout", "180", "--resume", task_id],
               repo, input=REPAIR, capture_output=True, timeout=210)
    (root / "repair.result").write_text(proc.stdout + proc.stderr)
    code = """from batch import select_jobs
assert select_jobs([{'id':'a','priority':2},{'id':'b','priority':8}], min_priority=5) == [{'id':'b','priority':8}]
assert select_jobs([{'id':'a','priority':2}], 0, min_priority=2) == []
for p in (True,-1,10,'2'):
    try: select_jobs([],min_priority=p)
    except ValueError: continue
    raise AssertionError(p)
"""
    extra = run(["python3", "-c", code], repo, capture_output=True)
    checks = verify(repo, root, "repair")
    current = worker_entries(repo)
    same = len(current) > len(original) and current[-1].get("task_id") == task_id
    return {"trial": "repair", "exit": proc.returncode, "seconds": round(time.monotonic()-start, 2),
            "extra_checks_exit": extra.returncode, "same_task": same, "worker_usage": current[len(original):],
            **checks, "passed": proc.returncode == 0 and extra.returncode == 0 and same and checks["passed"]}


def local_trial(root):
    prompt = ('Summarize this synthetic deployment report in exactly one sentence, retaining each count and the cause: '
              '14 checks passed, 3 failed, all failures caused by missing configuration.')
    start = time.monotonic()
    proc = run(["ai-task", "ollama", "--timeout", "90"], root, input=prompt, capture_output=True, timeout=100)
    response = json.loads(proc.stdout) if not proc.returncode else {}
    answer = response.get("response", "")
    correct = all(word in answer.lower() for word in ("14", "3", "missing", "configuration"))
    usage = [event for event in events(usage_log()) if event.get("task_id") == response.get("task_id") and event.get("task_id")]
    return {"trial": "local_summary", "exit": proc.returncode, "seconds": round(time.monotonic()-start, 2),
            "passed": proc.returncode == 0 and correct, "worker_usage": usage, "response": answer}


def local_protocol_trial(root, structured, pair):
    expected = {"passed": 47, "failed": 2}
    name = f"local-{'json' if structured else 'text'}-{pair}"
    args = ["ai-task", "ollama", "--timeout", "90"]
    if structured:
        args.append("--task-json")
        prompt = protocol.compact({"v": 1, "objective": "Return the supplied test counts as numeric metrics.",
                                   "data": expected, "metric_keys": list(expected)})
    else:
        prompt = 'Return only the JSON object of numeric counts with keys passed and failed: passed=47, failed=2.'
    start = time.monotonic()
    proc = run(args, root, input=prompt, capture_output=True, timeout=100)
    (root / f"{name}.result").write_text(proc.stdout + proc.stderr)
    try:
        output = json.loads(proc.stdout)
    except ValueError:
        output = {}
    actual = output.get("metrics") if structured else None
    machine_readable = structured and isinstance(actual, dict)
    if not structured:
        answer = output.get("response", "")
        try:
            actual = json.loads(answer)
            machine_readable = isinstance(actual, dict)
        except ValueError:
            # Record strict parser compatibility separately from semantic correctness.
            lines = answer.strip().splitlines()
            if len(lines) >= 3 and lines[0] in {"```", "```json"} and lines[-1] == "```":
                try:
                    actual = json.loads("\n".join(lines[1:-1]))
                except ValueError:
                    pass
    usage = [event for event in events(usage_log()) if output.get("task_id") and event.get("task_id") == output["task_id"]]
    return {"trial": name, "exit": proc.returncode, "seconds": round(time.monotonic()-start, 2),
            "passed": proc.returncode == 0 and actual == expected, "machine_readable": machine_readable,
            "worker_usage": usage, "metrics": actual}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", default="medium")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--optimized-only", action="store_true", help="Rerun only the optimized delegated trial in a fresh fixture")
    mode.add_argument("--protocol-ab", action="store_true", help="Compare text and v1 tasks under the same current worker/manager workflow")
    args = parser.parse_args()
    os.umask(0o077)
    root = Path(tempfile.mkdtemp(prefix="ai-delegation-bench-"))
    print(f"Private benchmark artifacts: {root}", flush=True)
    results = []
    def report(item):
        results.append(item)
        (root / "report.json").write_text(json.dumps(results, indent=2) + "\n")
        print(json.dumps(item), flush=True)
    if args.protocol_ab:
        # Warm the local model once, then reverse the order in the second pair.
        run(["ai-task", "ollama", "--timeout", "60"], root, input="Reply exactly OK.", capture_output=True, timeout=70)
        for pair, order in enumerate(((False, True), (True, False)), 1):
            for structured in order:
                report(local_protocol_trial(root, structured, pair))
        for name in ("protocol-text", "protocol-json"):
            repo = fixture(root, name)
            result = codex_trial(root, name, repo, args.model, args.effort)
            calls = worker_entries(repo)
            result["worker_usage"] = calls
            result["passed"] = result["passed"] and result["exit"] == 0 and len(calls) == 1 and calls[0].get("status") == "success"
            if name == "protocol-json":
                result["passed"] = result["passed"] and calls[0].get("result_status") == "complete"
            report(result)
        return 0 if all(item["passed"] for item in results) else 1
    if args.optimized_only:
        delegated = fixture(root, "optimized")
        result = codex_trial(root, "optimized", delegated, args.model, args.effort)
        result["worker_usage"] = worker_entries(delegated)
        result["passed"] = result["passed"] and bool(result["worker_usage"]) and result["exit"] == 0
        report(result)
        return 0 if result["passed"] else 1
    report(local_trial(root))
    direct, delegated = fixture(root, "direct"), fixture(root, "delegated")
    report(codex_trial(root, "direct", direct, args.model, args.effort))
    result = codex_trial(root, "delegated", delegated, args.model, args.effort)
    result["worker_usage"] = worker_entries(delegated)
    result["passed"] = result["passed"] and bool(result["worker_usage"]) and result["exit"] == 0
    report(result)
    if result["passed"]:
        report(repair_trial(root, delegated))
    return 0 if all(item["passed"] and item.get("exit", 0) == 0 for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
