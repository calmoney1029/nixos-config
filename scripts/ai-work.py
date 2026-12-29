#!/usr/bin/env python3
"""Run an isolated Antigravity engineering task and independent checks in one operation."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import uuid
import ai_protocol as protocol
import ai_capacity as capacity


def cancel(signum, frame):
    raise KeyboardInterrupt


def git(cwd, *args):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def changed_paths(worktree):
    output = subprocess.check_output(["git", "status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all"],
                                     cwd=worktree, text=True)
    return sorted({entry[3:] for entry in output.split("\0") if entry})


def scope_passes(paths, allowed):
    return all(any(path == prefix or path.startswith(prefix + "/") for prefix in allowed) for path in paths)


def worktree_matches(worktree, base, branch):
    current = subprocess.run(["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
                             cwd=worktree, capture_output=True, text=True)
    return current.returncode == 0 and current.stdout.strip() == branch and git(worktree, "rev-parse", "HEAD") == base


def create_worktree(source, destination, branch):
    if git(source, "status", "--porcelain"):
        raise RuntimeError("Source has uncommitted changes. Use an existing clean linked worktree based on the intended committed revision.")
    root = Path(git(source, "rev-parse", "--show-toplevel")).resolve()
    if destination.is_relative_to(root):
        raise RuntimeError("Worker worktree must be outside the source repository")
    destination.parent.mkdir(parents=True, exist_ok=True)
    base = git(source, "rev-parse", "HEAD")
    git(source, "worktree", "add", "-b", branch, str(destination), base)
    return base


def run_worker(args, worktree, task, job_dir, resume=None):
    prompt = protocol.compact(protocol.task(task))
    cmd = ["ai-task", "antigravity", "--cloud", "--edit", "--task-json", "--cwd", str(worktree),
           "--timeout", str(args.timeout), "--result-file", str(job_dir / ("repair.txt" if resume else "worker.txt"))]
    if resume:
        cmd.extend(["--resume", resume])
    if args.model:
        cmd.extend(["--model", args.model])
    process = subprocess.Popen(cmd, cwd=worktree, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        stdout, _ = process.communicate(input=prompt)
    except KeyboardInterrupt:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
        raise
    try:
        result = json.loads(stdout)
        if not isinstance(result, dict):
            raise ValueError("Invalid worker result")
    except ValueError:
        result = {"status": "error", "error_kind": "protocol", "response": "Worker returned no structured result"}
    result["exit"] = process.returncode
    return result


def run_checks(worktree, checks, timeout, job_dir, attempt):
    results = []
    for index, command in enumerate(checks, 1):
        log = job_dir / f"{attempt}-check-{index}.log"
        start = time.monotonic()
        with log.open("x", encoding="utf-8") as stream:
            try:
                process = subprocess.Popen(command, cwd=worktree, stdout=stream, stderr=subprocess.STDOUT,
                                           start_new_session=True, stdin=subprocess.DEVNULL)
                try:
                    status = process.wait(timeout=timeout)
                except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                    if isinstance(error, KeyboardInterrupt):
                        raise
                    status = 124
            except OSError:
                status = 127
        results.append({"check": index, "exit": status, "seconds": round(time.monotonic()-start, 2), "log": str(log)})
    paths = changed_paths(worktree)
    diff = subprocess.run(["git", "diff", "--check", "HEAD"], cwd=worktree, capture_output=True)
    diff_log = job_dir / f"{attempt}-diff-check.log"
    diff_log.write_bytes(diff.stdout + diff.stderr)
    return results, paths, diff.returncode == 0, diff_log


def failure_identifiers(log):
    """Extract test identifiers, never arbitrary assertion values or raw log text."""
    pattern = re.compile(r"^(?:FAIL|ERROR): ([A-Za-z_][A-Za-z0-9_.]*(?: \([A-Za-z_][A-Za-z0-9_.]*\))?)\s*$|^FAILED ([A-Za-z0-9_./:-]+)(?:\s|$)")
    matches = []
    with Path(log).open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            match = pattern.match(line)
            if match:
                name = match.group(1) or match.group(2)
                if len(name) <= 180 and name not in matches:
                    matches.append(name)
                if len(matches) >= 8:
                    break
    return matches


def publish(path, result):
    """An atomic, no-overwrite completion marker serves as the wake-up event."""
    path = path.parent.resolve() / path.name
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=".ai-work-", delete=False) as stream:
        temporary = Path(stream.name)
        json.dump(result, stream)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(temporary, path)
    finally:
        temporary.unlink()


def task_usage(task_id, state):
    totals = {}
    calls = 0
    blocked = 0
    try:
        with (state.parent / "usage.jsonl").open(encoding="utf-8") as stream:
            for line in stream:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(event, dict) or event.get("task_id") != task_id or event.get("worker") != "antigravity":
                    continue
                if event.get("admitted") is False:
                    blocked += 1
                    continue
                calls += 1
                usage = event.get("usage", {})
                if not isinstance(usage, dict):
                    continue
                for key, value in usage.items():
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        totals[key] = totals.get(key, 0) + value
    except FileNotFoundError:
        return {}
    return {"calls": calls, **({"blocked_calls": blocked} if blocked else {}), **totals} if calls or blocked else {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cloud", required=True, action="store_true", help="Authorize Google delegation for this workspace")
    parser.add_argument("--repo", required=True, type=Path, help="Source repository, with no uncommitted changes")
    parser.add_argument("--worktree", type=Path, help="New worktree path (defaults to a private job directory)")
    parser.add_argument("--timeout", type=int, default=900, help="Worker timeout in seconds")
    parser.add_argument("--check-timeout", type=int, default=300, help="Timeout per independent check")
    parser.add_argument("--check", action="append", required=True, help="Independent local command, parsed as argv without a shell; repeat as needed")
    parser.add_argument("--allow-path", action="append", required=True, help="Repository-relative file or directory allowed to change; repeat as needed")
    parser.add_argument("--repair-once", action="store_true", help="Authorize one same-conversation repair after failed checks")
    parser.add_argument("--completion-file", type=Path, help="New private JSON file published atomically on completion")
    parser.add_argument("--task-json", action="store_true", help="Read a versioned task object instead of a plain objective")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--model", help="Explicit Antigravity model slug from agy models")
    selection.add_argument("--tier", choices=tuple(capacity.MODELS), help="Select the measured Antigravity model for declared task complexity")
    args = parser.parse_args()
    if args.tier:
        args.model = capacity.MODELS[args.tier]
    if args.timeout < 1 or args.check_timeout < 1:
        parser.error("Timeouts must be positive")
    checks = [shlex.split(check) for check in args.check]
    if any(not check for check in checks):
        parser.error("Empty check command")
    allowed = [str(Path(path)) for path in args.allow_path]
    if any(Path(path).is_absolute() or path == "." or ".." in Path(path).parts for path in allowed):
        parser.error("Allowed paths must be specific repository-relative files or directories")
    prompt = sys.stdin.read().strip()
    if not prompt:
        parser.error("Provide an objective on standard input")
    try:
        task = protocol.task(prompt) if args.task_json else {"v": 1, "objective": prompt}
        if ("scope" in task and task["scope"] != allowed) or ("checks" in task and task["checks"] != checks):
            raise ValueError("Task scope/checks must match the authoritative CLI options")
        task.update(scope=allowed, checks=checks)
        task["constraints"] = [*task.get("constraints", []),
                               "Manager independently runs checks; finish edits and report any unchecked items.",
                               "If sandbox fails, leave shell verification to manager; do not request unsandboxed execution.",
                               "Do not commit or merge changes."]
        protocol.task(task)
    except ValueError as error:
        parser.error(str(error))
    os.umask(0o077)
    state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "ai-task" / "jobs"
    job_id = uuid.uuid4().hex
    job_dir = (state / job_id).resolve()
    job_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
    completion = args.completion_file or job_dir / "completion.json"
    if completion.exists() or completion.is_symlink() or not completion.parent.is_dir():
        parser.error("Completion file must not exist and its parent directory must exist")
    worktree = (args.worktree or job_dir / "worktree").resolve()
    branch = f"ai-worker/{job_id}"
    result = {"v": 1, "job_id": job_id, "status": "error", "worktree": str(worktree), "branch": branch,
              "completion_file": str(completion.resolve()), **({"worker_model": args.model} if args.model else {})}
    start = time.monotonic()
    signal.signal(signal.SIGTERM, cancel)
    try:
        if worktree.exists():
            raise RuntimeError("Worker worktree destination already exists")
        source = args.repo.resolve(strict=True)
        base = create_worktree(source, worktree, branch)
        result["base_commit"] = base
        attempts = []
        worker = run_worker(args, worktree, task, job_dir)
        result["task_id"] = worker.get("task_id")
        for attempt in range(1, 3):
            if worker["exit"] != 0:
                result["worker"] = worker
                result["status"] = worker["status"] if worker.get("status") in {"blocked", "escalate", "canceled"} else "error"
                break
            result["worker"] = worker
            paths = changed_paths(worktree)
            scope_ok = worktree_matches(worktree, base, branch) and scope_passes(paths, allowed)
            if scope_ok:
                verification, paths, diff_ok, diff_log = run_checks(worktree, checks, args.check_timeout, job_dir, attempt)
                scope_ok = worktree_matches(worktree, base, branch) and scope_passes(paths, allowed)
            else:
                verification, diff_ok, diff_log = [], False, None
            passed = diff_ok and scope_ok and all(check["exit"] == 0 for check in verification)
            attempts.append({"attempt": attempt, "checks": verification, "diff_check": diff_ok, "scope_ok": scope_ok,
                             **({"diff_log": str(diff_log)} if diff_log else {})})
            result.update({"attempts": attempts, "changed_paths": paths[:100], "changed_count": len(paths),
                           "status": "complete" if passed else "verification_failed"})
            recoverable = all(0 <= check["exit"] < 124 for check in verification)
            if passed or not (args.repair_once and attempt == 1 and scope_ok and recoverable and worker.get("task_id")):
                break
            failed = []
            for check in verification:
                if check["exit"] != 0:
                    names = failure_identifiers(check["log"])
                    failed.append({"check": check["check"], "exit": check["exit"], **({"tests": names} if names else {})})
            repair = {"v": 1, "kind": "repair", "objective": "Repair the failed independent checks under the original task constraints.",
                      "failed_checks": failed, "diff_check": diff_ok, "constraints": ["Do not modify verification checks."]}
            worker = run_worker(args, worktree, repair, job_dir, worker["task_id"])
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        result["error"] = str(error)[:1000]
    except KeyboardInterrupt:
        result["status"] = "canceled"
    if result.get("task_id"):
        result["worker_usage"] = task_usage(result["task_id"], state)
    if result.get("base_commit") and worktree.exists():
        try:
            paths = changed_paths(worktree)
            result.update({"changed_paths": paths[:100], "changed_count": len(paths),
                           "diff_stat": git(worktree, "diff", "--stat", result["base_commit"])[:2000],
                           "untracked_paths": git(worktree, "ls-files", "--others", "--exclude-standard").splitlines()[:100]})
        except (OSError, subprocess.SubprocessError):
            result["review_unavailable"] = True
    if worker_result := result.get("worker"):
        response = worker_result.get("response", "")
        if len(response) > 2000 and worker_result.get("result_file"):
            worker_result["response"] = response[:2000]
            worker_result["truncated"] = True
    result["seconds"] = round(time.monotonic()-start, 2)
    publish(completion, result)
    print(protocol.compact(result))
    return {"complete": 0, "escalate": 3, "blocked": 4, "verification_failed": 4, "canceled": 130}.get(result["status"], 1)


if __name__ == "__main__":
    sys.exit(main())
