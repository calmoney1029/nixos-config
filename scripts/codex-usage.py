#!/usr/bin/env python3
"""Summarize locally recorded Codex usage without printing prompts or responses."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import uuid

FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens",
          "cache_write_input_tokens")


def valid_counter(value):
    return type(value) is int and value >= 0


def valid_usage(value):
    return (isinstance(value, dict) and any(key in value for key in FIELDS)
            and all(valid_counter(value[key]) for key in FIELDS if key in value)
            and value.get("cached_input_tokens", 0) <= value.get("input_tokens", 0))


def resolve_session(directory, raw_id):
    try:
        session_id = str(uuid.UUID(raw_id))
    except ValueError:
        raise ValueError("Invalid session UUID") from None
    if raw_id.lower() != session_id:
        raise ValueError("Invalid session UUID")
    matches = [path for path in directory.rglob(f"*-{session_id}.jsonl") if path.is_file()]
    if len(matches) != 1:
        raise ValueError("Expected exactly one session matching the supplied UUID")
    with matches[0].open(encoding="utf-8") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict) and event.get("type") == "session_meta":
                payload = event.get("payload")
                if isinstance(payload, dict) and payload.get("id") == session_id:
                    return matches[0]
                break
    raise ValueError("Session metadata does not match the supplied UUID")


def read_session(path):
    usage = {}
    context = {}
    model = effort = None
    calls = 0
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue  # A live writer may have an incomplete final line.
            if not isinstance(event, dict):
                continue
            payload = event.get("payload")
            if not isinstance(payload, dict):
                continue
            kind = event.get("type")
            if kind == "turn_context":
                if isinstance(payload.get("model"), str):
                    model = payload["model"]
                if isinstance(payload.get("effort"), str):
                    effort = payload["effort"]
            elif kind == "event_msg" and payload.get("type") == "token_count":
                info = payload.get("info")
                if isinstance(info, dict):
                    candidate = info.get("total_token_usage")
                    if valid_usage(candidate):
                        usage = candidate
                    if valid_counter(info.get("model_context_window")):
                        context = info
            elif kind == "token_usage_record":
                candidate = payload.get("thread_token_usage")
                if valid_usage(candidate):
                    usage = candidate
                if isinstance(payload.get("model"), str):
                    model = payload["model"]
            elif kind == "response_item" and payload.get("type") in ("function_call", "custom_tool_call"):
                calls += 1
    if not usage:
        return None
    stats = {key: usage.get(key, 0) for key in FIELDS}
    stats["uncached_input_tokens"] = stats["input_tokens"] - stats["cached_input_tokens"]
    stats["recorded_tool_calls"] = calls
    stats["model"] = model
    stats["effort"] = effort
    stats["context_window_tokens"] = context.get("model_context_window")
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selector = parser.add_mutually_exclusive_group()
    selector.add_argument("--latest", action="store_true", help="Show the most recently modified session with usage.")
    selector.add_argument("--session", metavar="UUID", help="Show the exact persisted session with this UUID.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable counters.")
    parser.add_argument("--codex-home", type=Path,
                        default=Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")))
    args = parser.parse_args()
    sessions_dir = args.codex_home / "sessions"
    if args.session is not None:
        try:
            paths = [resolve_session(sessions_dir, args.session)]
        except UnicodeError:
            parser.error("Could not read the requested session metadata")
        except (OSError, ValueError) as error:
            parser.error(str(error) if isinstance(error, ValueError) else "Could not read the requested session")
    else:
        paths = sorted(sessions_dir.rglob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True)
    totals = Counter()
    count = 0
    latest = None
    for path in paths:
        try:
            stats = read_session(path)
        except FileNotFoundError:
            if args.session is not None:
                parser.error("Requested session disappeared during reading")
            continue
        if stats is None:
            continue
        if latest is None:
            latest = stats
        count += 1
        totals.update({key: stats[key] for key in (*FIELDS, "uncached_input_tokens", "recorded_tool_calls")})
        if args.latest:
            break
    report = {"sessions_with_usage": count, **totals, "latest_session": latest}
    if args.json:
        print(json.dumps(report))
    else:
        print(f"Local session logs: {count} with recorded usage")
        for key, value in totals.items():
            print(f"{key:25} {value:>14,}")
        if totals["input_tokens"]:
            print(f"Cache hit fraction        {totals['cached_input_tokens'] / totals['input_tokens']:>13.1%}")
        if latest:
            print(f"Latest: {latest['model']} / {latest['effort']} / context window {latest['context_window_tokens']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
