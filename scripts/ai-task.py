#!/usr/bin/env python3
"""Delegate bounded tasks to Ollama or Google Antigravity and record usage."""
import argparse
import datetime
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
import ai_protocol as protocol
import ai_capacity as capacity

LOCAL_MODEL = "qwen2.5-coder:3b"
ROUTE_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["complete", "escalate"]},
        "response": {"type": "string"},
    },
    "required": ["status", "response"],
}


class WorkerFailure(RuntimeError):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


def cancel(signum, frame):
    raise KeyboardInterrupt


def failure_kind(diagnostic):
    text = diagnostic.lower()
    patterns = {
        "quota": ("quota", "rate limit", "resource_exhausted", "429 too many"),
        "sandbox": ("sandbox server", "sandbox unavailable", "sandbox failed"),
        "network": ("dial tcp", "i/o timeout", "name resolution", "connection refused", "network unreachable"),
        "auth": ("authentication required", "authentication failed", "unauthenticated", "token exchange failed", "invalid_grant"),
        "timeout": ("timed out", "deadline exceeded", "timeout"),
    }
    for kind, phrases in patterns.items():
        if any(phrase in text for phrase in phrases):
            return kind
    return "worker"


def state_dir():
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "ai-task"


def record(worker, status, elapsed, usage, task_id, **details):
    state = state_dir()
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    event = {"v": 1, "time": datetime.datetime.now(datetime.timezone.utc).isoformat(),
             "task_id": task_id, "worker": worker, "status": status,
             "seconds": round(elapsed, 2), "usage": usage, **details}
    fd = os.open(state / "usage.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as stream:
        stream.write(protocol.compact(event) + "\n")


def local_task(prompt, timeout, task_id, route=False, structured=False):
    instruction = ("You are a local assistant without filesystem, shell, or network tools. "
                   "You cannot read files or execute commands. Never invent file contents, "
                   "execution results, or facts absent from the provided evidence. Be concise.")
    if structured:
        instruction += " " + protocol.WORKER_INSTRUCTION
    if route:
        instruction += (" Return status complete only if the task can be answered reliably from the "
                        "supplied input. Return escalate for repository access, execution, edits, "
                        "complex investigation or uncertainty. In response, put your answer or a short "
                        "summary of what the next worker needs to do.")
    payload = {"model": LOCAL_MODEL, "stream": False, "keep_alive": "1m",
               "options": {"num_ctx": 4096, "num_predict": 768, "temperature": 0.1, "num_thread": 4},
               "messages": [{"role": "system", "content": instruction},
                            {"role": "user", "content": prompt}]}
    if structured:
        structured_task = protocol.task(prompt)
        payload["format"] = protocol.result_schema(structured_task)
    elif route:
        payload["format"] = ROUTE_SCHEMA
    request = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                                     data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    start = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            result = json.load(reply)
        if not result.get("done") or result.get("done_reason") == "length":
            raise RuntimeError("Local response incomplete or output limit reached")
        response = result["message"]["content"]
        if structured:
            try:
                response = protocol.result(response, structured_task.get("metric_keys", []))
            except ValueError as error:
                raise WorkerFailure("protocol", "Ollama returned invalid structured result: " + str(error)) from None
        elif route:
            response = json.loads(response)
            if response.get("status") not in {"complete", "escalate"} or not isinstance(response.get("response"), str):
                raise RuntimeError("Invalid local routing response")
    except Exception as error:
        record("ollama", "error", time.monotonic() - start, {}, task_id, error_kind=getattr(error, "kind", "local"))
        raise
    usage = {key: result[key] for key in ("model", "prompt_eval_count", "eval_count", "eval_duration", "load_duration") if key in result}
    record("ollama", "success", time.monotonic() - start, usage, task_id,
           **({"result_status": response["status"]} if structured else {}))
    return response


def previous_conversation(task_id, cwd, edit):
    """Only continue a conversation recorded in this exact workspace and mode."""
    latest = None
    with (state_dir() / "usage.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("task_id") == task_id and event.get("worker") == "antigravity" and event.get("conversation_id"):
                latest = event
    if not latest or latest.get("workspace") != str(cwd) or latest.get("edit") != edit:
        raise RuntimeError("Resume requires a recorded Antigravity task in the same workspace and mode")
    return latest["conversation_id"]


def cloud_task(prompt, timeout, cwd, edit, task_id, resume=False, structured=False, model=None):
    cwd = cwd.resolve(strict=True)
    conversation_id = previous_conversation(task_id, cwd, edit) if resume else None
    mode = "accept-edits" if edit else "plan"
    if edit:
        # Initial edits require a clean linked worktree; recorded continuations may repair its diff.
        git_dir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], cwd=cwd, text=True).strip()
        common = subprocess.check_output(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=cwd, text=True).strip()
        if git_dir == common or (not resume and subprocess.check_output(["git", "status", "--porcelain"], cwd=cwd, text=True).strip()):
            raise RuntimeError("Initial editing requires a clean linked Git worktree")
    settings = {"useG1Credits": False, "enableTerminalSandbox": True,
                "toolPermission": "proceed-in-sandbox", "allowNonWorkspaceAccess": False}
    command = ["agy", "--mode", mode, "--sandbox", "--disable-slash-commands",
               "--settings", json.dumps(settings), "--input-format", "stream-json",
               "--output-format", "stream-json", "--print-timeout", f"{timeout}s"]
    if conversation_id:
        command.extend(["--conversation", conversation_id])
    if model:
        command.extend(["--model", model])
    if structured:
        structured_task = protocol.task(prompt)
        command.extend(["--json-schema", protocol.compact(protocol.result_schema(structured_task))])
        prompt = protocol.WORKER_INSTRUCTION + "\n" + prompt
    message = protocol.compact({"event": "user", "message": {"content": prompt}}) + "\n"
    quota = capacity.google_capacity()
    if capacity.google_exhausted(quota):
        record("antigravity", "error", 0, {}, task_id, workspace=str(cwd), edit=edit,
               conversation_id=conversation_id, error_kind="quota", requested_model=model, admitted=False)
        raise WorkerFailure("quota", "Observed Gemini allowance exhausted; defer cloud task until reset")
    start = time.monotonic()
    process = subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, start_new_session=True)
    result = {}
    warnings = 0
    diagnostic = ""
    try:
        try:
            stdout, diagnostic = process.communicate(input=message, timeout=timeout + 10)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.communicate()
            if isinstance(error, KeyboardInterrupt):
                raise
            raise WorkerFailure("timeout", "Antigravity timed out") from None
        for line in stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                warnings += 1
                continue
            if isinstance(event, dict) and event.get("event") == "result" and isinstance(event.get("result"), dict):
                result = event["result"]
        if process.returncode or result.get("status") != "SUCCESS":
            kind = failure_kind(diagnostic + "\n" + str(result.get("error", "")))
            if kind == "worker" and not result:
                kind = "protocol"
            raise WorkerFailure(kind, f"Antigravity failed (exit {process.returncode}, category {kind})")
        if structured:
            try:
                response = protocol.result(result.get("structured_output") or result.get("response"), structured_task.get("metric_keys", []))
            except ValueError as error:
                raise WorkerFailure("protocol", "Antigravity returned invalid structured result: " + str(error)) from None
        else:
            response = result["response"]
        if not structured and not isinstance(response, str):
            raise WorkerFailure("protocol", "Antigravity returned an invalid response")
    except (Exception, KeyboardInterrupt) as error:
        kind = "canceled" if isinstance(error, KeyboardInterrupt) else getattr(error, "kind", "protocol")
        record("antigravity", "canceled" if kind == "canceled" else "error", time.monotonic() - start,
               result.get("usage", {}), task_id, workspace=str(cwd), edit=edit,
               conversation_id=result.get("conversation_id") or conversation_id, error_kind=kind,
               exit_code=process.returncode, parse_warnings=warnings, requested_model=model)
        raise
    record("antigravity", "success", time.monotonic() - start, result.get("usage", {}), task_id,
           workspace=str(cwd), edit=edit, conversation_id=result.get("conversation_id") or conversation_id,
           exit_code=process.returncode, parse_warnings=warnings, requested_model=model,
           **({"result_status": response["status"]} if structured else {}))
    return response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", choices=("ollama", "antigravity", "auto"))
    parser.add_argument("--cloud", action="store_true", help="Permit sending prompt and workspace context to Google")
    parser.add_argument("--edit", action="store_true", help="Allow Antigravity edits in a clean linked Git worktree")
    parser.add_argument("--cwd", type=Path, help="Workspace directory; auto routes workspace tasks directly to Antigravity")
    parser.add_argument("--timeout", type=int, default=300, help="Maximum seconds per worker")
    parser.add_argument("--resume", metavar="TASK_ID", help="Continue a recorded Antigravity task in the same workspace and mode")
    parser.add_argument("--result-file", type=Path, help="Save the full response in a new private file")
    parser.add_argument("--task-json", action="store_true", help="Read and return versioned structured task/result data")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--model", help="Explicit Antigravity model slug from agy models")
    selection.add_argument("--tier", choices=tuple(capacity.MODELS), help="Select the measured Antigravity model for declared task complexity")
    args = parser.parse_args()
    if args.tier:
        args.model = capacity.MODELS[args.tier]
    if args.timeout < 1:
        parser.error("--timeout must be positive")
    if args.worker == "antigravity" and not args.cloud:
        parser.error("Antigravity requires --cloud")
    if args.model and (args.worker == "ollama" or not args.cloud):
        parser.error("--model requires authorized Antigravity delegation")
    if args.edit and (args.worker != "antigravity" or not args.cloud):
        parser.error("--edit requires explicit Antigravity delegation with --cloud")
    if args.worker == "ollama" and args.cwd is not None:
        parser.error("Ollama has no workspace access; supply excerpts on stdin")
    if args.resume and (args.worker != "antigravity" or not args.cloud or args.cwd is None):
        parser.error("--resume requires explicit Antigravity delegation with --cloud and --cwd")
    prompt = sys.stdin.read().strip()
    if not prompt:
        parser.error("Provide a task on standard input")
    if args.task_json:
        try:
            envelope = protocol.task(prompt)
            prompt = protocol.compact(envelope)
        except ValueError as error:
            parser.error(str(error))
        if args.worker == "auto" and args.cwd is None and any(envelope.get(key) for key in ("files", "scope", "checks")):
            parser.error("Structured workspace references require --cwd when using auto")
    if (args.worker == "ollama" or (args.worker == "auto" and args.cwd is None)) and len(prompt.encode()) > 8000:
        parser.error("Local input exceeds 8000 bytes; send a targeted excerpt or explicitly use Antigravity")
    task_id = args.resume or uuid.uuid4().hex
    result_stream = None
    signal.signal(signal.SIGTERM, cancel)
    try:
        if args.result_file:
            fd = os.open(args.result_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            result_stream = os.fdopen(fd, "w", encoding="utf-8")
        worker = args.worker
        if args.worker == "ollama":
            response = local_task(prompt, args.timeout, task_id, structured=args.task_json)
        elif args.worker == "antigravity":
            response = cloud_task(prompt, args.timeout, args.cwd or Path.cwd(), args.edit, task_id, bool(args.resume), args.task_json, args.model)
        elif args.cwd is not None:
            if not args.cloud:
                print(protocol.compact({"v": 1, "status": "escalate", "task_id": task_id, "response": "Workspace access requires authorized Antigravity delegation."}))
                return 3
            worker = "antigravity"
            response = cloud_task(prompt, args.timeout, args.cwd, False, task_id, structured=args.task_json, model=args.model)
        else:
            decision = local_task(prompt, args.timeout, task_id, route=True, structured=args.task_json)
            if decision["status"] in {"complete", "blocked"}:
                worker = "ollama"
                response = decision if args.task_json else decision["response"]
            elif args.cloud:
                # Send the original task so the local worker cannot rewrite its requirements.
                worker = "antigravity"
                # A text-only escalation should not implicitly share the caller's project.
                with tempfile.TemporaryDirectory(prefix="ai-task-text-") as empty_workspace:
                    response = cloud_task(prompt, args.timeout, Path(empty_workspace), False, task_id, structured=args.task_json, model=args.model)
            else:
                worker = "ollama"
                response = decision
        response_fields = response if isinstance(response, dict) else {"status": "complete", "response": response}
        body = response_fields["response"]
        if result_stream:
            result_stream.write(protocol.compact({"v": 1, **response_fields}) + "\n" if args.task_json else body)
            result_stream.flush()
        issues = response_fields.get("issues", [])
        compact_issues = [issue[:300] for issue in issues[:8]]
        metrics = response_fields.get("metrics", {})
        compact_metrics = dict(list(metrics.items())[:20])
        print(protocol.compact({"v": 1, "status": response_fields["status"], "task_id": task_id, "worker": worker,
                               "response": body[:6000], **({"issues": compact_issues} if args.task_json else {}),
                               **({"metrics": compact_metrics} if compact_metrics else {}),
                               **({"model": args.model} if worker == "antigravity" and args.model else {}),
                               "truncated": len(body) > 6000 or compact_issues != issues or compact_metrics != metrics,
                               **({"result_file": str(args.result_file)} if args.result_file else {})}))
        return {"complete": 0, "escalate": 3, "blocked": 4}[response_fields["status"]]
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Task {task_id} failed: {error}", file=sys.stderr)
        print(protocol.compact({"v": 1, "status": "error", "task_id": task_id, "error_kind": getattr(error, "kind", "local"),
                          "response": str(error)[:400]}))
        return 1
    except KeyboardInterrupt:
        print(protocol.compact({"v": 1, "status": "canceled", "task_id": task_id, "error_kind": "canceled"}))
        return 130
    finally:
        if result_stream:
            result_stream.close()


if __name__ == "__main__":
    sys.exit(main())
