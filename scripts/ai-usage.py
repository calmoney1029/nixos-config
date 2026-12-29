#!/usr/bin/env python3
"""Local-only CLI usage monitor for Codex, Ollama, and Antigravity."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

REPORT_VERSION = 1

CODEX_COUNTERS = (
    "sessions_with_usage",
    "input_tokens",
    "cached_input_tokens",
    "uncached_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
    "cache_write_input_tokens",
    "recorded_tool_calls",
)

OLLAMA_INT_FIELDS = ("prompt_eval_count", "eval_count")
OLLAMA_NS_FIELDS = ("eval_duration", "load_duration")

ANTIGRAVITY_INT_FIELDS = (
    "input_tokens",
    "output_tokens",
    "thinking_tokens",
    "cache_read_tokens",
    "total_tokens",
)

OLLAMA_COUNTERS = (
    "attempts",
    "status_success",
    "status_error",
    "status_other",
    "attempts_with_usage",
    "seconds_count",
    "seconds_total",
    "prompt_eval_count",
    "eval_count",
    "eval_duration_ns",
    "load_duration_ns",
    "eval_rate_tokens",
    "eval_rate_duration_ns",
    "eval_rate_samples",
)

ANTIGRAVITY_COUNTERS = (
    "attempts",
    "status_success",
    "status_error",
    "status_other",
    "attempts_with_usage",
    "seconds_count",
    "seconds_total",
    "input_tokens",
    "output_tokens",
    "thinking_tokens",
    "cache_read_tokens",
    "total_tokens",
)


def is_valid_nonneg_int(value):
    return type(value) is int and value >= 0


def is_valid_nonneg_number(value):
    if type(value) not in (int, float) or value < 0:
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def default_codex_home():
    env_home = os.environ.get("CODEX_HOME")
    if env_home:
        return Path(env_home)
    return Path.home() / ".codex"


def default_worker_log():
    xdg_state = os.environ.get("XDG_STATE_HOME")
    if xdg_state:
        return Path(xdg_state) / "ai-task" / "usage.jsonl"
    return Path.home() / ".local" / "state" / "ai-task" / "usage.jsonl"


def empty_codex_counters():
    return {key: 0 for key in CODEX_COUNTERS}


def empty_ollama_counters():
    counters = {key: 0 for key in OLLAMA_COUNTERS}
    counters["seconds_total"] = 0.0
    return counters


def empty_antigravity_counters():
    counters = {key: 0 for key in ANTIGRAVITY_COUNTERS}
    counters["seconds_total"] = 0.0
    return counters


def collect_codex_usage(codex_home):
    sessions_dir = codex_home / "sessions"
    if not codex_home.exists() or not sessions_dir.exists() or not sessions_dir.is_dir():
        return {"status": "missing", "counters": empty_codex_counters()}

    helper = Path(__file__).resolve().parent / "codex-usage.py"
    if not helper.is_file():
        return {"status": "error", "counters": empty_codex_counters()}

    try:
        proc = subprocess.run(
            [sys.executable, str(helper), "--codex-home", str(codex_home), "--json"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "error", "counters": empty_codex_counters()}

    if proc.returncode != 0:
        return {"status": "error", "counters": empty_codex_counters()}

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"status": "error", "counters": empty_codex_counters()}

    if not isinstance(data, dict):
        return {"status": "error", "counters": empty_codex_counters()}

    counters = empty_codex_counters()
    for key in CODEX_COUNTERS:
        if key in data:
            value = data[key]
            if not is_valid_nonneg_int(value):
                return {"status": "error", "counters": empty_codex_counters()}
            counters[key] = value

    status = "ok" if counters["sessions_with_usage"] > 0 else "no_usage"
    return {"status": status, "counters": counters}


def _record_status(counters, raw_status):
    if raw_status == "success":
        counters["status_success"] += 1
    elif raw_status == "error":
        counters["status_error"] += 1
    else:
        counters["status_other"] += 1


def collect_worker_usage(worker_log_path):
    ollama = empty_ollama_counters()
    antigravity = empty_antigravity_counters()
    ollama_durations = []
    antigravity_durations = []
    malformed_records = 0
    invalid_value_count = 0

    if not worker_log_path.exists():
        return (
            {
                "status": "missing",
                "malformed_records": 0,
                "invalid_value_count": 0,
            },
            {
                "ollama": {
                    "counters": ollama,
                    "median_seconds": None,
                    "eval_tokens_per_second": None,
                },
                "antigravity": {
                    "counters": antigravity,
                    "median_seconds": None,
                },
            },
        )

    if not worker_log_path.is_file():
        return (
            {
                "status": "error",
                "malformed_records": 0,
                "invalid_value_count": 0,
            },
            {
                "ollama": {
                    "counters": ollama,
                    "median_seconds": None,
                    "eval_tokens_per_second": None,
                },
                "antigravity": {
                    "counters": antigravity,
                    "median_seconds": None,
                },
            },
        )

    try:
        with worker_log_path.open("rb") as stream:
            for raw_line in stream:
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    event = json.loads(stripped.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    malformed_records += 1
                    continue

                if not isinstance(event, dict):
                    malformed_records += 1
                    continue
                # Records written before the versioned protocol have the same counters.
                if "v" in event and (type(event["v"]) is not int or event["v"] != 1):
                    malformed_records += 1
                    continue

                worker = event.get("worker")
                if worker == "ollama":
                    counters = ollama
                    durations = ollama_durations
                elif worker == "antigravity":
                    counters = antigravity
                    durations = antigravity_durations
                else:
                    malformed_records += 1
                    continue

                counters["attempts"] += 1
                _record_status(counters, event.get("status"))

                if "seconds" in event and event["seconds"] is not None:
                    sec = event["seconds"]
                    if is_valid_nonneg_number(sec):
                        sec_float = float(sec)
                        counters["seconds_count"] += 1
                        counters["seconds_total"] += sec_float
                        durations.append(sec_float)
                    else:
                        invalid_value_count += 1

                if "usage" in event and event["usage"] is not None:
                    usage = event["usage"]
                    if not isinstance(usage, dict):
                        invalid_value_count += 1
                        continue

                    has_valid_usage = False
                    if worker == "ollama":
                        for field in OLLAMA_INT_FIELDS:
                            if field in usage and usage[field] is not None:
                                val = usage[field]
                                if is_valid_nonneg_int(val):
                                    counters[field] += val
                                    has_valid_usage = True
                                else:
                                    invalid_value_count += 1
                        for field in OLLAMA_NS_FIELDS:
                            if field in usage and usage[field] is not None:
                                val = usage[field]
                                if is_valid_nonneg_number(val):
                                    counters[f"{field}_ns"] += val
                                    has_valid_usage = True
                                else:
                                    invalid_value_count += 1
                        eval_count = usage.get("eval_count")
                        eval_duration = usage.get("eval_duration")
                        if (
                            is_valid_nonneg_int(eval_count)
                            and is_valid_nonneg_number(eval_duration)
                            and eval_duration > 0
                        ):
                            counters["eval_rate_tokens"] += eval_count
                            counters["eval_rate_duration_ns"] += eval_duration
                            counters["eval_rate_samples"] += 1
                    else:
                        for field in ANTIGRAVITY_INT_FIELDS:
                            if field in usage and usage[field] is not None:
                                val = usage[field]
                                if is_valid_nonneg_int(val):
                                    counters[field] += val
                                    has_valid_usage = True
                                else:
                                    invalid_value_count += 1

                    if has_valid_usage:
                        counters["attempts_with_usage"] += 1
    except OSError:
        return (
            {
                "status": "error",
                "malformed_records": malformed_records,
                "invalid_value_count": invalid_value_count,
            },
            {
                "ollama": {
                    "counters": ollama,
                    "median_seconds": None,
                    "eval_tokens_per_second": None,
                },
                "antigravity": {
                    "counters": antigravity,
                    "median_seconds": None,
                },
            },
        )

    ollama_rate = None
    if ollama["eval_rate_duration_ns"] > 0:
        ollama_rate = ollama["eval_rate_tokens"] / (ollama["eval_rate_duration_ns"] / 1_000_000_000.0)

    total_attempts = ollama["attempts"] + antigravity["attempts"]
    if total_attempts == 0 and malformed_records == 0 and invalid_value_count == 0:
        log_status = "empty"
    else:
        log_status = "ok"

    return (
        {
            "status": log_status,
            "malformed_records": malformed_records,
            "invalid_value_count": invalid_value_count,
        },
        {
            "ollama": {
                "counters": ollama,
                "median_seconds": statistics.median(ollama_durations) if ollama_durations else None,
                "eval_tokens_per_second": ollama_rate,
            },
            "antigravity": {
                "counters": antigravity,
                "median_seconds": (
                    statistics.median(antigravity_durations) if antigravity_durations else None
                ),
            },
        },
    )


def build_report(codex_home, worker_log_path):
    codex = collect_codex_usage(codex_home)
    worker_log, workers = collect_worker_usage(worker_log_path)
    return {
        "v": REPORT_VERSION,
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "codex": codex,
        "worker_log": worker_log,
        "workers": workers,
    }


def _diff_counters(prefix, current_counters, base_counters, keys, reset_counters):
    deltas = {}
    for key in keys:
        cur = current_counters[key]
        base = base_counters.get(key)
        if not is_valid_nonneg_number(base):
            raise ValueError(f"Invalid baseline counter: {prefix}.{key}")
        delta = cur - base
        if delta < 0:
            reset_counters.append(f"{prefix}.{key}")
        deltas[key] = delta
    return deltas


def compute_baseline_deltas(report, baseline_path):
    with baseline_path.open("r", encoding="utf-8") as stream:
        baseline = json.load(stream)

    if not isinstance(baseline, dict) or type(baseline.get("v")) is not int or baseline["v"] != 1:
        raise ValueError("Invalid baseline schema version")

    base_codex = baseline.get("codex", {}).get("counters") if isinstance(baseline.get("codex"), dict) else None
    base_workers = baseline.get("workers")
    if not isinstance(base_codex, dict) or not isinstance(base_workers, dict):
        raise ValueError("Baseline missing required counter sections")

    base_ollama = (
        base_workers.get("ollama", {}).get("counters")
        if isinstance(base_workers.get("ollama"), dict)
        else None
    )
    base_antigravity = (
        base_workers.get("antigravity", {}).get("counters")
        if isinstance(base_workers.get("antigravity"), dict)
        else None
    )
    if not isinstance(base_ollama, dict) or not isinstance(base_antigravity, dict):
        raise ValueError("Baseline missing required worker counters")

    reset_counters = []
    codex_deltas = _diff_counters(
        "codex", report["codex"]["counters"], base_codex, CODEX_COUNTERS, reset_counters
    )
    ollama_deltas = _diff_counters(
        "ollama",
        report["workers"]["ollama"]["counters"],
        base_ollama,
        OLLAMA_COUNTERS,
        reset_counters,
    )
    antigravity_deltas = _diff_counters(
        "antigravity",
        report["workers"]["antigravity"]["counters"],
        base_antigravity,
        ANTIGRAVITY_COUNTERS,
        reset_counters,
    )

    # Deltas across missing or unreadable observations cannot establish usage.
    unavailable = []
    if (report["codex"]["status"] in ("missing", "error")
            or baseline["codex"].get("status") in ("missing", "error")):
        unavailable.append("codex")
    base_log = baseline.get("worker_log")
    if (report["worker_log"]["status"] in ("missing", "error")
            or not isinstance(base_log, dict)
            or base_log.get("status") in ("missing", "error")):
        unavailable.append("workers")
    return {
        "status": "incomplete" if unavailable else "ok",
        "unavailable_sections": unavailable,
        "has_resets": bool(reset_counters),
        "reset_counters": reset_counters,
        "codex": codex_deltas,
        "workers": {
            "ollama": ollama_deltas,
            "antigravity": antigravity_deltas,
        },
    }


def write_snapshot(path, report):
    if path.exists() or path.is_symlink():
        raise FileExistsError("Snapshot file already exists; refusing to overwrite")
    parent = path.parent
    if not parent.exists() or not parent.is_dir():
        raise FileNotFoundError("Snapshot parent directory does not exist")

    payload = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".ai-usage-snapshot-", suffix=".tmp", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            if hasattr(os, "fchmod"):
                os.fchmod(stream.fileno(), 0o600)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(tmp_path, path)
    finally:
        try:
            tmp_path.unlink()
        except FileNotFoundError:
            pass


def _fmt_num(value):
    if isinstance(value, float):
        return f"{value:,.2f}"
    return f"{value:,}"


def _fmt_opt(value, suffix=""):
    if value is None:
        return "n/a"
    return f"{value:,.2f}{suffix}"


def format_terminal_report(report):
    lines = ["Local AI Usage Summary (lifetime cumulative counters)"]

    codex = report["codex"]
    cc = codex["counters"]
    lines.append(f"\nCodex: {codex['status']}")
    if codex["status"] == "ok":
        lines.append(f"  sessions_with_usage:      {cc['sessions_with_usage']:,}")
        lines.append(f"  input_tokens:             {cc['input_tokens']:,}")
        lines.append(f"  cached_input_tokens:      {cc['cached_input_tokens']:,}")
        lines.append(f"  uncached_input_tokens:    {cc['uncached_input_tokens']:,}")
        if cc["input_tokens"]:
            lines.append(f"  cached input fraction:    {cc['cached_input_tokens'] / cc['input_tokens']:.1%}")
        lines.append(f"  output_tokens:            {cc['output_tokens']:,}")
        lines.append(f"  reasoning_output_tokens:  {cc['reasoning_output_tokens']:,}")
        lines.append(f"  cache_write_input_tokens: {cc['cache_write_input_tokens']:,}")
        lines.append(f"  recorded_tool_calls:      {cc['recorded_tool_calls']:,}")
    elif codex["status"] == "no_usage":
        lines.append("  no recorded Codex usage found")
    elif codex["status"] == "missing":
        lines.append("  Codex sessions directory missing")
    else:
        lines.append("  failed to read Codex usage")

    wl = report["worker_log"]
    lines.append(
        f"\nWorker log: {wl['status']} "
        f"(malformed={wl['malformed_records']}, invalid_values={wl['invalid_value_count']})"
    )

    ollama = report["workers"]["ollama"]
    oc = ollama["counters"]
    lines.append("Ollama:")
    lines.append(
        f"  attempts={oc['attempts']:,} "
        f"(success={oc['status_success']:,}, error={oc['status_error']:,}, other={oc['status_other']:,}, "
        f"with_usage={oc['attempts_with_usage']:,})"
    )
    lines.append(
        f"  duration_s={oc['seconds_total']:,.2f} (n={oc['seconds_count']:,}, "
        f"median={_fmt_opt(ollama['median_seconds'], 's')})"
    )
    lines.append(
        f"  prompt_eval_count={oc['prompt_eval_count']:,}, eval_count={oc['eval_count']:,}"
    )
    lines.append(
        f"  eval_duration_ns={_fmt_num(oc['eval_duration_ns'])}, "
        f"load_duration_ns={_fmt_num(oc['load_duration_ns'])}"
    )
    lines.append(
        f"  eval_tokens_per_sec={_fmt_opt(ollama['eval_tokens_per_second'])} "
        f"(paired_samples={oc['eval_rate_samples']:,})"
    )

    ag = report["workers"]["antigravity"]
    ac = ag["counters"]
    lines.append("Antigravity:")
    lines.append(
        f"  attempts={ac['attempts']:,} "
        f"(success={ac['status_success']:,}, error={ac['status_error']:,}, other={ac['status_other']:,}, "
        f"with_usage={ac['attempts_with_usage']:,})"
    )
    lines.append(
        f"  duration_s={ac['seconds_total']:,.2f} (n={ac['seconds_count']:,}, "
        f"median={_fmt_opt(ag['median_seconds'], 's')})"
    )
    lines.append(
        f"  input_tokens={ac['input_tokens']:,}, output_tokens={ac['output_tokens']:,}, "
        f"thinking_tokens={ac['thinking_tokens']:,}"
    )
    lines.append(
        f"  cache_read_tokens={ac['cache_read_tokens']:,}, total_tokens={ac['total_tokens']:,}"
    )

    baseline = report.get("baseline")
    if baseline:
        lines.append("\nBaseline deltas (cumulative counters only; medians/rates excluded):")
        if baseline["unavailable_sections"]:
            lines.append(f"  WARNING: incomplete observations: {', '.join(baseline['unavailable_sections'])}")
        if baseline["has_resets"]:
            lines.append(
                f"  WARNING: negative/reset counters: {', '.join(baseline['reset_counters'])}"
            )
        cb = baseline["codex"]
        lines.append(
            f"  codex: sessions={cb['sessions_with_usage']:+,}, "
            f"input={cb['input_tokens']:+,}, cached={cb['cached_input_tokens']:+,}, "
            f"uncached={cb['uncached_input_tokens']:+,}, output={cb['output_tokens']:+,}"
        )
        ob = baseline["workers"]["ollama"]
        lines.append(
            f"  ollama: attempts={ob['attempts']:+,}, "
            f"prompt_eval={ob['prompt_eval_count']:+,}, eval={ob['eval_count']:+,}, "
            f"duration_s={ob['seconds_total']:+,.2f}"
        )
        ab = baseline["workers"]["antigravity"]
        lines.append(
            f"  antigravity: attempts={ab['attempts']:+,}, "
            f"input={ab['input_tokens']:+,}, output={ab['output_tokens']:+,}, "
            f"total={ab['total_tokens']:+,}, duration_s={ab['seconds_total']:+,.2f}"
        )

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON report.")
    parser.add_argument("--codex-home", type=Path, default=default_codex_home())
    parser.add_argument("--worker-log", type=Path, default=default_worker_log())
    parser.add_argument("--baseline", type=Path, default=None, help="Compare cumulative counters against a snapshot.")
    parser.add_argument(
        "--snapshot",
        type=Path,
        default=None,
        help="Atomically write a private numeric aggregate snapshot (refuses overwriting).",
    )
    args = parser.parse_args()

    snapshot_report = build_report(args.codex_home, args.worker_log)

    if args.snapshot is not None:
        try:
            write_snapshot(args.snapshot, snapshot_report)
        except (OSError, ValueError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1

    output_report = dict(snapshot_report)
    if args.baseline is not None:
        try:
            output_report["baseline"] = compute_baseline_deltas(snapshot_report, args.baseline)
        except (OSError, json.JSONDecodeError, ValueError) as error:
            print(f"Error: invalid baseline ({error})", file=sys.stderr)
            return 1

    if args.json:
        print(json.dumps(output_report, indent=2, sort_keys=True, allow_nan=False))
    else:
        print(format_terminal_report(output_report))
        if args.snapshot is not None:
            print("\nSnapshot saved (mode 0600, atomic, no-overwrite).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
