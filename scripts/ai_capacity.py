"""Provider capacity observations and deterministic routing for the AI workers."""
import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import urllib.request
import uuid

CODEX_RESERVE_PERCENT = 10

MODELS = {"bounded": "gemini-helium-medium", "complex": "gemini-helium-high"}


def state_dir():
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "ai-task"


def parse_google(response):
    windows = []
    for row in response.splitlines():
        columns = row.split("\t")
        if len(columns) != 4 or not re.fullmatch(r"\d+(?:\.\d+)?%", columns[2]):
            continue
        try:
            reset = datetime.datetime.fromisoformat(columns[3].replace("Z", "+00:00"))
            if reset.tzinfo is None:
                continue
        except ValueError:
            continue
        windows.append({"group": columns[0], "window": columns[1], "remaining_percent": float(columns[2][:-1]),
                        "resets_at": reset.isoformat()})
    return windows


def google_exhausted(observation, now=None):
    if observation.get("status") != "observed":
        return False
    now = now or datetime.datetime.now(datetime.timezone.utc)
    try:
        return any(window["group"].lower().startswith("gemini") and window["remaining_percent"] <= 0
                   and datetime.datetime.fromisoformat(window["resets_at"]) > now for window in observation["windows"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def query_google():
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    unknown = {"status": "unknown", "observed_at": started, "source": "agy /usage"}
    try:
        with tempfile.TemporaryDirectory(prefix="ai-quota-") as cwd:
            process = subprocess.run(["agy", "--settings", '{"useG1Credits":false}', "--output-format", "json", "-p", "/usage"],
                                     cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
        result = json.loads(process.stdout)
        if process.returncode or result.get("status") != "SUCCESS" or result.get("usage", {}).get("total_tokens") != 0:
            return unknown
        windows = parse_google(result.get("response", ""))
        if windows:
            return {"status": "observed", "source": "agy /usage", "observed_at": started, "windows": windows, "model_tokens": 0}
    except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError):
        pass
    return unknown


def google_capacity(refresh=False, max_age=60):
    state = state_dir()
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    cache = state / "google-quota.json"
    fd = os.open(state / "google-quota.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(fd, "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not refresh and cache.exists() and time.time() - cache.stat().st_mtime < max_age:
            try:
                saved = json.loads(cache.read_text())
                if isinstance(saved, dict) and saved.get("status") in {"observed", "unknown"}:
                    return saved
            except (OSError, ValueError):
                pass
        result = query_google()
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=state, delete=False) as stream:
            path = Path(stream.name)
            json.dump(result, stream)
        try:
            os.replace(path, cache)
        finally:
            path.unlink(missing_ok=True)
        return result


def codex_capacity(session_id=None):
    root = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "sessions"
    session_id = session_id or os.environ.get("CODEX_THREAD_ID")
    try:
        session_id = str(uuid.UUID(session_id))
    except (ValueError, TypeError, AttributeError):
        return {"status": "unknown", "reason": "Explicit local session UUID required"}
    paths = list(root.rglob(f"*-{session_id.lower()}.jsonl"))
    if len(paths) != 1:
        return {"status": "unknown", "reason": "Session unavailable"}
    observed = None
    try:
        with paths[0].open(encoding="utf-8") as stream:
            meta = json.loads(stream.readline())
            if not isinstance(meta, dict) or meta.get("type") != "session_meta" or not isinstance(meta.get("payload"), dict) or meta["payload"].get("id") != session_id:
                return {"status": "unknown", "reason": "Session metadata mismatch"}
            for line in stream:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(event, dict) or not isinstance(event.get("payload"), dict):
                    continue
                limits = event["payload"].get("rate_limits")
                if not isinstance(limits, dict) or limits.get("limit_id", "codex") != "codex":
                    continue
                windows = []
                for name in ("primary", "secondary"):
                    item = limits.get(name)
                    if not isinstance(item, dict):
                        continue
                    percent = item.get("used_percent")
                    reset = item.get("resets_at")
                    if type(percent) not in (int, float) or type(reset) not in (int, float):
                        continue
                    windows.append({"window": name, "remaining_percent": 100-percent, "window_minutes": item.get("window_minutes"),
                                    "resets_at": datetime.datetime.fromtimestamp(reset, datetime.timezone.utc).isoformat()})
                if windows:
                    observed = {"status": "observed", "source": "local session rate-limit event", "session_id": session_id,
                                "observed_at": event.get("timestamp"), "windows": windows}
    except (OSError, OverflowError, ValueError):
        return {"status": "unknown", "reason": "Session rate-limit data unavailable"}
    return observed or {"status": "unknown", "reason": "No rate-limit observation in session"}


def codex_exhausted(observation, now=None):
    return codex_reset_delay(observation, now) > 0


def codex_reset_delay(observation, now=None, *, reserve_percent=0):
    if observation.get("status") != "observed":
        return 0
    now = now or datetime.datetime.now(datetime.timezone.utc)
    try:
        return max([0, *((datetime.datetime.fromisoformat(window["resets_at"])-now).total_seconds()
                        for window in observation["windows"] if window["remaining_percent"] <= reserve_percent)])
    except (KeyError, TypeError, ValueError):
        return 0


def codex_handoff(observation, now=None):
    return codex_reset_delay(observation, now, reserve_percent=CODEX_RESERVE_PERCENT) > 0


def ollama_capacity():
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as reply:
            models = json.load(reply).get("models", [])
        names = [model.get("name") for model in models if isinstance(model, dict)]
        return {"status": "ready" if "qwen2.5-coder:3b" in names else "model_unavailable", "models": names}
    except (OSError, ValueError, TypeError, AttributeError):
        return {"status": "unavailable"}


def recommend(kind, google, codex, local):
    if kind == "text":
        return {"worker": "ollama", "status": "ready"} if local["status"] == "ready" else {"worker": "codex", "status": "defer" if codex_exhausted(codex) else "review_locally"}
    if kind == "critical":
        return {"worker": "codex", "status": "defer" if codex_exhausted(codex) else "review"}
    if google_exhausted(google):
        return {"worker": "antigravity", "status": "defer", "reason": "Observed Gemini allowance exhausted", "codex_available": not codex_exhausted(codex)}
    return {"worker": "antigravity", "model": MODELS[kind], "status": "ready" if google.get("status") == "observed" else "quota_unknown"}
