#!/usr/bin/env python3
"""Focused synthetic tests for scripts/ai-usage.py."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
import uuid

SCRIPT_PATH = Path(__file__).resolve().parent / "ai-usage.py"


def run_cli(*args, env=None):
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT_PATH), *args],
        capture_output=True,
        text=True,
        env=merged_env,
        check=False,
    )


def write_fake_codex_session(
    codex_home,
    *,
    session_id=None,
    input_tokens=1000,
    cached_input_tokens=400,
    output_tokens=200,
    reasoning_output_tokens=50,
    cache_write_input_tokens=25,
    prompt_secret="SECRET_CODEX_PROMPT_DO_NOT_LEAK",
    workspace_path="/secret/workspace/path",
):
    sid = session_id or str(uuid.uuid4())
    session_dir = codex_home / "sessions" / "2026" / "12" / "28"
    session_dir.mkdir(parents=True, exist_ok=True)
    session_file = session_dir / f"rollout-2026-12-28T10-00-00-{sid}.jsonl"
    events = [
        {
            "type": "session_meta",
            "payload": {"id": sid, "cwd": workspace_path},
        },
        {
            "type": "turn_context",
            "payload": {"model": "secret-model-name", "effort": "high", "prompt": prompt_secret},
        },
        {
            "type": "response_item",
            "payload": {"type": "function_call", "name": "shell", "arguments": prompt_secret},
        },
        {
            "type": "event_msg",
            "payload": {
                "type": "token_count",
                "info": {
                    "model_context_window": 200000,
                    "total_token_usage": {
                        "input_tokens": input_tokens,
                        "cached_input_tokens": cached_input_tokens,
                        "output_tokens": output_tokens,
                        "reasoning_output_tokens": reasoning_output_tokens,
                        "cache_write_input_tokens": cache_write_input_tokens,
                    },
                },
            },
        },
    ]
    with session_file.open("w", encoding="utf-8") as stream:
        for event in events:
            stream.write(json.dumps(event) + "\n")
    return sid, session_file


def write_jsonl(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as stream:
        for line in lines:
            if isinstance(line, bytes):
                stream.write(line + b"\n")
            elif isinstance(line, str):
                stream.write((line + "\n").encode("utf-8"))
            else:
                stream.write((json.dumps(line) + "\n").encode("utf-8"))


class AiUsageCliTests(unittest.TestCase):
    def test_totals_rates_medians_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            codex_home = root / "codex_secret_home"
            worker_log = root / "worker_secret_dir" / "usage.jsonl"
            sid, _ = write_fake_codex_session(
                codex_home,
                input_tokens=1000,
                cached_input_tokens=300,
                output_tokens=150,
                reasoning_output_tokens=40,
                cache_write_input_tokens=10,
                prompt_secret="TOP_SECRET_PROMPT_123",
                workspace_path="/tmp/TOP_SECRET_WORKSPACE",
            )
            write_jsonl(
                worker_log,
                [
                    {
                        "v": 1,
                        "time": "2026-12-28T10:00:00Z",
                        "task_id": "TASK_ID_SECRET_ALPHA",
                        "worker": "ollama",
                        "status": "success",
                        "seconds": 2.0,
                        "prompt": "OLLAMA_PROMPT_SECRET",
                        "response": "OLLAMA_RESPONSE_SECRET",
                        "usage": {
                            "prompt_eval_count": 50,
                            "eval_count": 100,
                            "eval_duration": 2_000_000_000,
                            "load_duration": 500_000_000,
                        },
                    },
                    {
                        "v": 1,
                        "time": "2026-12-28T10:01:00Z",
                        "task_id": "TASK_ID_SECRET_BETA",
                        "worker": "ollama",
                        "status": "error",
                        "seconds": 6.0,
                        "usage": {
                            "prompt_eval_count": 20,
                            "eval_count": 50,
                            "eval_duration": 0,  # valid duration counter, excluded from rate pair
                            "load_duration": 100_000_000,
                        },
                    },
                    {
                        "v": 1,
                        "time": "2026-12-28T10:02:00Z",
                        "task_id": "TASK_ID_SECRET_GAMMA",
                        "worker": "ollama",
                        "status": "cancelled",
                        "seconds": 4.0,
                        "usage": {
                            "eval_count": 100,
                            "eval_duration": 1_000_000_000,
                        },
                    },
                    {
                        "v": 1,
                        "time": "2026-12-28T10:03:00Z",
                        "task_id": "TASK_ID_SECRET_DELTA",
                        "worker": "antigravity",
                        "status": "success",
                        "seconds": 10.0,
                        "prompt": "AG_PROMPT_SECRET",
                        "usage": {
                            "input_tokens": 500,
                            "output_tokens": 120,
                            "thinking_tokens": 80,
                            "cache_read_tokens": 200,
                            "total_tokens": 999,  # intentionally independent from sum
                        },
                    },
                    {
                        "v": 1,
                        "time": "2026-12-28T10:04:00Z",
                        "task_id": "TASK_ID_SECRET_EPSILON",
                        "worker": "antigravity",
                        "status": "timeout",
                        "seconds": 30.0,
                        "usage": None,
                    },
                ],
            )

            proc = run_cli("--codex-home", str(codex_home), "--worker-log", str(worker_log), "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)

            # Codex checks
            self.assertEqual(report["codex"]["status"], "ok")
            cc = report["codex"]["counters"]
            self.assertEqual(cc["sessions_with_usage"], 1)
            self.assertEqual(cc["input_tokens"], 1000)
            self.assertEqual(cc["cached_input_tokens"], 300)
            self.assertEqual(cc["uncached_input_tokens"], 700)
            self.assertEqual(cc["output_tokens"], 150)
            self.assertEqual(cc["reasoning_output_tokens"], 40)
            self.assertEqual(cc["cache_write_input_tokens"], 10)
            self.assertEqual(cc["recorded_tool_calls"], 1)

            # Worker log status
            self.assertEqual(report["worker_log"]["status"], "ok")
            self.assertEqual(report["worker_log"]["malformed_records"], 0)
            self.assertEqual(report["worker_log"]["invalid_value_count"], 0)

            # Ollama checks
            ollama = report["workers"]["ollama"]
            oc = ollama["counters"]
            self.assertEqual(oc["attempts"], 3)
            self.assertEqual(oc["status_success"], 1)
            self.assertEqual(oc["status_error"], 1)
            self.assertEqual(oc["status_other"], 1)
            self.assertEqual(oc["attempts_with_usage"], 3)
            self.assertAlmostEqual(oc["seconds_total"], 12.0)
            self.assertAlmostEqual(ollama["median_seconds"], 4.0)
            self.assertEqual(oc["prompt_eval_count"], 70)
            self.assertEqual(oc["eval_count"], 250)
            self.assertEqual(oc["eval_duration_ns"], 3_000_000_000)
            self.assertEqual(oc["load_duration_ns"], 600_000_000)
            # Paired rate: (100 + 100) / (2s + 1s) = 200 / 3
            self.assertEqual(oc["eval_rate_samples"], 2)
            self.assertAlmostEqual(ollama["eval_tokens_per_second"], 200.0 / 3.0, places=6)

            # Antigravity checks
            ag = report["workers"]["antigravity"]
            ac = ag["counters"]
            self.assertEqual(ac["attempts"], 2)
            self.assertEqual(ac["status_success"], 1)
            self.assertEqual(ac["status_error"], 0)
            self.assertEqual(ac["status_other"], 1)
            self.assertEqual(ac["attempts_with_usage"], 1)
            self.assertAlmostEqual(ac["seconds_total"], 40.0)
            self.assertAlmostEqual(ag["median_seconds"], 20.0)
            self.assertEqual(ac["input_tokens"], 500)
            self.assertEqual(ac["output_tokens"], 120)
            self.assertEqual(ac["thinking_tokens"], 80)
            self.assertEqual(ac["cache_read_tokens"], 200)
            self.assertEqual(ac["total_tokens"], 999)

            # Privacy checks across JSON and terminal output
            term = run_cli("--codex-home", str(codex_home), "--worker-log", str(worker_log))
            self.assertEqual(term.returncode, 0, term.stderr)
            for forbidden in (
                sid,
                "TOP_SECRET_PROMPT_123",
                "TOP_SECRET_WORKSPACE",
                "TASK_ID_SECRET_ALPHA",
                "OLLAMA_PROMPT_SECRET",
                "OLLAMA_RESPONSE_SECRET",
                "AG_PROMPT_SECRET",
                "codex_secret_home",
                "worker_secret_dir",
                "secret-model-name",
            ):
                self.assertNotIn(forbidden, proc.stdout)
                self.assertNotIn(forbidden, term.stdout)

    def test_malformed_and_invalid_values_are_rejected_gracefully(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            codex_home = root / "codex"
            (codex_home / "sessions").mkdir(parents=True)
            worker_log = root / "usage.jsonl"
            write_jsonl(
                worker_log,
                [
                    "",
                    "{not valid json",
                    b'{"v":1,"worker":"ollama","bad":"\xff"}',
                    [1, 2, 3],
                    {"v": 2, "worker": "ollama", "status": "success"},
                    {"v": True, "worker": "ollama", "status": "success"},
                    {"v": 1, "worker": "unknown", "status": "success"},
                    # Partial record with rejected bool/negative/nonfinite/float fields
                    '{"v":1,"worker":"ollama","status":"success","seconds":NaN,'
                    '"usage":{"prompt_eval_count":true,"eval_count":-5,'
                    '"eval_duration":Infinity,"load_duration":100}}',
                    # Valid partial record mixed with float token count (rejected)
                    '{"v":1,"worker":"antigravity","status":"error","seconds":-1.5,'
                    '"usage":{"input_tokens":12.5,"output_tokens":30,"total_tokens":false}}',
                ],
            )

            proc = run_cli("--codex-home", str(codex_home), "--worker-log", str(worker_log), "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)

            self.assertEqual(report["codex"]["status"], "no_usage")
            self.assertEqual(report["worker_log"]["status"], "ok")
            self.assertEqual(report["worker_log"]["malformed_records"], 6)
            # Rejected: NaN seconds, bool prompt_eval_count, neg eval_count, Inf eval_duration,
            # neg seconds, float input_tokens, bool total_tokens = 7
            self.assertEqual(report["worker_log"]["invalid_value_count"], 7)

            oc = report["workers"]["ollama"]["counters"]
            self.assertEqual(oc["attempts"], 1)
            self.assertEqual(oc["seconds_count"], 0)
            self.assertEqual(oc["prompt_eval_count"], 0)
            self.assertEqual(oc["eval_count"], 0)
            self.assertEqual(oc["eval_duration_ns"], 0)
            self.assertEqual(oc["load_duration_ns"], 100)
            self.assertEqual(oc["attempts_with_usage"], 1)
            self.assertIsNone(report["workers"]["ollama"]["median_seconds"])
            self.assertIsNone(report["workers"]["ollama"]["eval_tokens_per_second"])

            ac = report["workers"]["antigravity"]["counters"]
            self.assertEqual(ac["attempts"], 1)
            self.assertEqual(ac["status_error"], 1)
            self.assertEqual(ac["seconds_count"], 0)
            self.assertEqual(ac["input_tokens"], 0)
            self.assertEqual(ac["output_tokens"], 30)
            self.assertEqual(ac["total_tokens"], 0)
            self.assertEqual(ac["attempts_with_usage"], 1)

    def test_legacy_unversioned_worker_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worker_log = root / "usage.jsonl"
            write_jsonl(worker_log, [
                {"worker": "ollama", "status": "success", "seconds": 1.0,
                 "usage": {"eval_count": 20, "eval_duration": 1000000000}},
                {"worker": "antigravity", "status": "error", "seconds": 2.0,
                 "usage": {}},
            ])
            proc = run_cli("--codex-home", str(root / "codex"),
                           "--worker-log", str(worker_log), "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual(report["worker_log"]["malformed_records"], 0)
            self.assertEqual(report["workers"]["ollama"]["counters"]["eval_count"], 20)
            self.assertEqual(report["workers"]["antigravity"]["counters"]["status_error"], 1)

    def test_missing_vs_empty_logs_and_xdg_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing_codex = root / "no_codex"
            xdg_state = root / "xdg_state"

            proc = run_cli(
                "--codex-home",
                str(missing_codex),
                "--json",
                env={"XDG_STATE_HOME": str(xdg_state)},
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual(report["codex"]["status"], "missing")
            self.assertEqual(report["worker_log"]["status"], "missing")

            # Create empty worker log at XDG_STATE_HOME/ai-task/usage.jsonl and empty sessions dir
            (missing_codex / "sessions").mkdir(parents=True)
            default_log = xdg_state / "ai-task" / "usage.jsonl"
            default_log.parent.mkdir(parents=True)
            default_log.write_text("", encoding="utf-8")

            proc2 = run_cli(
                "--codex-home",
                str(missing_codex),
                "--json",
                env={"XDG_STATE_HOME": str(xdg_state)},
            )
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            report2 = json.loads(proc2.stdout)
            self.assertEqual(report2["codex"]["status"], "no_usage")
            self.assertEqual(report2["worker_log"]["status"], "empty")

    def test_snapshot_privacy_atomic_no_overwrite_and_baseline_deltas(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            codex_home = root / "codex"
            worker_log = root / "usage.jsonl"
            snapshot = root / "baseline.json"
            sid, _ = write_fake_codex_session(
                codex_home,
                input_tokens=100,
                cached_input_tokens=20,
                output_tokens=10,
                prompt_secret="SNAP_SECRET_PROMPT",
            )
            write_jsonl(
                worker_log,
                [
                    {
                        "v": 1,
                        "time": "2026-12-28T10:00:00Z",
                        "task_id": "SNAP_TASK_ID",
                        "worker": "ollama",
                        "status": "success",
                        "seconds": 2.0,
                        "usage": {
                            "prompt_eval_count": 40,
                            "eval_count": 80,
                            "eval_duration": 2_000_000_000,
                        },
                    }
                ],
            )

            # Write snapshot
            proc = run_cli(
                "--codex-home",
                str(codex_home),
                "--worker-log",
                str(worker_log),
                "--snapshot",
                str(snapshot),
                "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(snapshot.is_file())
            mode = stat.S_IMODE(snapshot.stat().st_mode)
            self.assertEqual(mode, 0o600)
            # Ensure no leftover temp files
            self.assertEqual([p.name for p in root.glob(".ai-usage-snapshot-*")], [])
            snap_text = snapshot.read_text(encoding="utf-8")
            self.assertNotIn(sid, snap_text)
            self.assertNotIn("SNAP_SECRET_PROMPT", snap_text)
            self.assertNotIn("SNAP_TASK_ID", snap_text)
            self.assertNotIn(str(root), snap_text)

            # Refuse overwrite of existing snapshot
            overwrite = run_cli(
                "--codex-home",
                str(codex_home),
                "--worker-log",
                str(worker_log),
                "--snapshot",
                str(snapshot),
            )
            self.assertNotEqual(overwrite.returncode, 0)
            self.assertEqual(snapshot.read_text(encoding="utf-8"), snap_text)

            # Append another ollama event and check positive delta
            with worker_log.open("a", encoding="utf-8") as stream:
                stream.write(
                    json.dumps(
                        {
                            "v": 1,
                            "time": "2026-12-28T10:05:00Z",
                            "task_id": "SNAP_TASK_2",
                            "worker": "ollama",
                            "status": "success",
                            "seconds": 4.0,
                            "usage": {
                                "prompt_eval_count": 10,
                                "eval_count": 20,
                                "eval_duration": 1_000_000_000,
                            },
                        }
                    )
                    + "\n"
                )
            delta_proc = run_cli(
                "--codex-home",
                str(codex_home),
                "--worker-log",
                str(worker_log),
                "--baseline",
                str(snapshot),
                "--json",
            )
            self.assertEqual(delta_proc.returncode, 0, delta_proc.stderr)
            delta_report = json.loads(delta_proc.stdout)
            baseline = delta_report["baseline"]
            self.assertFalse(baseline["has_resets"])
            self.assertEqual(baseline["reset_counters"], [])
            self.assertEqual(baseline["workers"]["ollama"]["attempts"], 1)
            self.assertEqual(baseline["workers"]["ollama"]["eval_count"], 20)
            self.assertNotIn("median_seconds", baseline["workers"]["ollama"])
            self.assertNotIn("eval_tokens_per_second", baseline["workers"]["ollama"])

            # Simulate reset (empty worker log) and confirm negative deltas are flagged
            worker_log.write_text("", encoding="utf-8")
            reset_proc = run_cli(
                "--codex-home",
                str(codex_home),
                "--worker-log",
                str(worker_log),
                "--baseline",
                str(snapshot),
                "--json",
            )
            self.assertEqual(reset_proc.returncode, 0, reset_proc.stderr)
            reset_report = json.loads(reset_proc.stdout)
            reset_base = reset_report["baseline"]
            self.assertTrue(reset_base["has_resets"])
            self.assertIn("ollama.eval_count", reset_base["reset_counters"])
            self.assertEqual(reset_base["workers"]["ollama"]["eval_count"], -80)

            term_reset = run_cli(
                "--codex-home",
                str(codex_home),
                "--worker-log",
                str(worker_log),
                "--baseline",
                str(snapshot),
            )
            self.assertEqual(term_reset.returncode, 0, term_reset.stderr)
            self.assertIn("WARNING: negative/reset counters", term_reset.stdout)

    def test_invalid_baseline_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = root / "bad_baseline.json"
            bad.write_text('{"v": 1, "codex": {"counters": {}}}', encoding="utf-8")
            proc = run_cli(
                "--codex-home",
                str(root / "no_codex"),
                "--worker-log",
                str(root / "no_log.jsonl"),
                "--baseline",
                str(bad),
            )
            self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
