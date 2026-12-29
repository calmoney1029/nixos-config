"""Offline quota handoff and callback regression tests."""
import datetime
import argparse
import contextlib
import io
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ai_capacity as capacity

spec = importlib.util.spec_from_file_location('ai_wake', Path(__file__).with_name('ai-wake.py'))
wake = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wake)


def observation(*windows):
    now = datetime.datetime.now(datetime.timezone.utc)
    return {'status': 'observed', 'windows': [
        {'remaining_percent': remaining, 'resets_at': (now + datetime.timedelta(seconds=seconds)).isoformat()}
        for remaining, seconds in windows
    ]}


class HandoffTests(unittest.TestCase):
    def test_threshold_and_expired_windows(self):
        self.assertFalse(capacity.codex_handoff(observation((11, 60), (10, -1))))
        self.assertTrue(capacity.codex_handoff(observation((10, 60), (80, 120))))
        self.assertTrue(capacity.codex_handoff(observation((80, 60), (0, 120))))
        self.assertFalse(capacity.codex_handoff({'status': 'unknown'}))
        self.assertFalse(capacity.codex_exhausted(observation((10, 60))))
        self.assertGreater(capacity.codex_reset_delay(observation((10, 60), (5, 120)), reserve_percent=10), 119)

    def test_submit_automatically_enables_handoff(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / 'manifest.json'
            manifest.write_text('{}')
            args = argparse.Namespace(session='test', manifest=manifest, handoff=False,
                                      quota_wait=None, parallel=1, job_timeout=60,
                                      idle_timeout=60, wake_timeout=60, wake_effort=None)
            with patch.object(wake, 'session_file', return_value=('test', root / 'session.jsonl', root)), \
                 patch.object(wake, 'validated_jobs', return_value=[]), \
                 patch.object(capacity, 'codex_capacity', return_value=observation((10, 60))), \
                 patch.object(wake, 'state_root', return_value=root), \
                 patch.object(wake.shutil, 'which', return_value='mock-codex'), \
                 patch.object(wake, 'launch') as launch, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(wake.submit(args), 0)
            config = launch.call_args.args[1]
            self.assertTrue(config['handoff'])
            self.assertEqual(config['quota_wait'], 7 * 24 * 3600)

    def test_handoff_blocks_review_without_claim(self):
        with tempfile.TemporaryDirectory() as directory:
            batch = Path(directory)
            config = {'session_id': 'test', 'handoff': True, 'quota_wait': 0}
            with patch.object(capacity, 'codex_capacity', return_value=observation((10, 60))), \
                 patch.object(wake, 'execute') as execute:
                result = wake.wake(batch, config, [])
            self.assertEqual(result['status'], 'wake_quota_blocked')
            self.assertFalse((batch / 'wake.claim').exists())
            execute.assert_not_called()

    def test_handoff_waits_then_runs_one_callback(self):
        with tempfile.TemporaryDirectory() as directory:
            batch = Path(directory) / 'batches' / 'test'
            batch.mkdir(parents=True)
            config = {'session_id': 'test', 'handoff': True, 'quota_wait': 180,
                      'batch_id': 'test', 'unit': 'test.service', 'idle_timeout': 10,
                      'session_file': str(batch / 'session.jsonl'), 'cwd': directory,
                      'codex': 'mock-codex', 'wake_timeout': 10}
            low = observation((5, 120))
            ready = observation((100, 120))

            def execute(command, prompt, cwd, stdout, stderr, timeout):
                stdout.write_text(json.dumps({'type': 'thread.started', 'thread_id': 'test'}) + '\n' +
                                  json.dumps({'type': 'turn.completed', 'usage': {}}) + '\n')
                return 0

            with patch.object(capacity, 'codex_capacity', side_effect=[low, ready, ready]), \
                 patch.object(wake.STOP, 'wait', return_value=False) as wait, \
                 patch.object(wake, 'wait_idle', return_value=True), \
                 patch.object(wake, 'execute', side_effect=execute) as callback:
                self.assertEqual(wake.wake(batch, config, [])['status'], 'woke')
                self.assertEqual(wake.wake(batch, config, [])['status'], 'wake_uncertain')
            wait.assert_called_once_with(60)
            callback.assert_called_once()


if __name__ == '__main__':
    unittest.main()
