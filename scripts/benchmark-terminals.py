#!/usr/bin/env python3
"""Run short, visible GUI workloads from an existing desktop session."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

config = Path(__file__).resolve().parents[1] / 'result/etc/xdg/kitty/kitty.conf'
if not config.is_file():
    raise SystemExit('Build the workstation first so the proposed Kitty configuration exists.')
work = Path(tempfile.mkdtemp(prefix='codex-terminal-'))
workload = """import sys, time
for batch in range(20):
    sys.stdout.write(('0123456789 abcdefghijklmnopqrstuvwxyz ' * 2 + '\\n') * 500)
    sys.stdout.flush()
    time.sleep(0.025)
time.sleep(0.25)
"""
child = [shutil.which('python3'), '-c', workload]
commands = {
    'kitty': ['kitty', '--config', str(config), '--', *child],
    'ghostty': ['ghostty', '--gtk-single-instance=false', '--scrollback-limit-lines=10000',
                '--font-family=JetBrainsMono Nerd Font Mono', '--font-size=12', '-e', *child],
}
print(f'Private logs: {work}', flush=True)
for run in range(3):
    for name, command in commands.items():
        start = time.monotonic()
        with (work / f'{name}-{run}.log').open('wb') as log:
            process = subprocess.Popen(command, stdout=log, stderr=log, start_new_session=True)
            while True:
                pid, status, usage = os.wait4(process.pid, os.WNOHANG)
                if pid:
                    process.returncode = os.waitstatus_to_exitcode(status)
                    break
                if time.monotonic() - start > 20:
                    process.terminate()
                    process.wait(timeout=5)
                    raise SystemExit(f'{name} did not close within 20 seconds; inspect {log.name}')
                time.sleep(0.02)
        print(f'{name} run={run+1} elapsed_ms={round((time.monotonic()-start)*1000)} '
              f'cpu_ms={round((usage.ru_utime+usage.ru_stime)*1000)} '
              f'peak_rss_kib={usage.ru_maxrss} exit={process.returncode}', flush=True)
        if process.returncode:
            raise SystemExit(f'{name} failed; inspect {work}')
