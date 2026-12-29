#!/usr/bin/env python3
"""Short, repeatable CPU worker sweep at the active power settings."""
import argparse
import concurrent.futures
import hashlib
from pathlib import Path
import threading
import time


def temperature_sensor():
    for zone in Path('/sys/class/thermal').glob('thermal_zone*'):
        if (zone / 'type').read_text().strip() == 'x86_pkg_temp':
            return zone / 'temp'
    raise RuntimeError('CPU package temperature sensor unavailable')


def benchmark(workers, duration, sensor):
    def temperature():
        return int(sensor.read_text()) / 1000

    stop = threading.Event()
    start_temp = temperature()
    if start_temp >= 80:
        raise RuntimeError(f'CPU too warm to start trial ({start_temp:.1f} C)')
    peak = start_temp

    def worker():
        count = 0
        while not stop.is_set():
            hashlib.pbkdf2_hmac('sha256', b'fixture', b'benchmark', 100_000)
            count += 1
        return count

    start = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(worker) for _ in range(workers)]
        try:
            while time.monotonic() - start < duration:
                time.sleep(0.1)
                peak = max(peak, temperature())
                if peak >= 85:
                    break
        finally:
            stop.set()
        total = sum(future.result() for future in futures)
    elapsed = time.monotonic() - start
    print(f'{workers} workers: {total / elapsed:.1f} ops/s, '
          f'{start_temp:.1f}->{peak:.1f} C, {elapsed:.2f}s'
          + (' (thermal cutoff)' if peak >= 85 else ''), flush=True)
    return peak < 85


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workers', type=int, nargs='+')
    parser.add_argument('--seconds', type=int, default=4, choices=range(1, 11))
    args = parser.parse_args()
    if any(worker < 1 or worker > 8 for worker in args.workers):
        parser.error('workers must be between 1 and 8')
    sensor = temperature_sensor()
    for workers in args.workers:
        if not benchmark(workers, args.seconds, sensor):
            return 1
        time.sleep(3)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
