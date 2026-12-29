#!/usr/bin/env python3
"""Small offline data and linker benchmark. Requires duckdb, gcc and mold."""
import csv
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

def measure(command, cwd, expected=None):
    start = time.monotonic()
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, cwd=cwd, stdout=output, stderr=errors)
        _, status, usage = os.wait4(process.pid, 0)
        process.returncode = os.waitstatus_to_exitcode(status)
        elapsed = time.monotonic() - start
        errors.seek(0)
        error = errors.read()
        if process.returncode:
            raise RuntimeError(error.decode())
        output.seek(0)
        result = output.read().decode().strip()
    if expected is not None and result != expected:
        raise ValueError(f"{command[0]}: {result!r} != {expected!r}")
    return elapsed * 1000, usage.ru_maxrss

def report(name, command, cwd, expected=None):
    results = [measure(command, cwd, expected) for _ in range(3)]
    print(json.dumps({"task": name, "median_ms": round(statistics.median(r[0] for r in results), 2),
                      "median_peak_rss_kib": int(statistics.median(r[1] for r in results)),
                      "accuracy": "verified" if expected is not None else "exit 0"}), flush=True)

with tempfile.TemporaryDirectory(prefix="codex-phase3-") as directory:
    work = Path(directory)
    rows = 300_000
    with (work / "trades.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["id", "bucket", "cents"])
        writer.writerows((i, i % 10, i % 201 - 100) for i in range(rows))
    expected = str(sum(i % 201 - 100 for i in range(rows) if i % 10 == 3))
    py = "import csv; print(sum(int(r['cents']) for r in csv.DictReader(open('trades.csv')) if r['bucket']=='3'))"
    sql = "SELECT sum(cents) FROM read_csv_auto('trades.csv') WHERE bucket=3"
    report("Python CSV aggregate", [sys.executable, "-c", py], work, expected)
    report("DuckDB CSV aggregate", ["duckdb", "-csv", "-noheader", "-c", "SET threads=2; " + sql], work, expected)
    measure(["duckdb", "-c", "SET threads=2; COPY (SELECT * FROM read_csv_auto('trades.csv')) TO 'trades.parquet' (FORMAT PARQUET)"], work)
    report("DuckDB Parquet aggregate", ["duckdb", "-csv", "-noheader", "-c",
           "SET threads=2; SELECT sum(cents) FROM 'trades.parquet' WHERE bucket=3"], work, expected)
    sqlite_create = """import csv, sqlite3
with sqlite3.connect('trades.sqlite') as db:
    db.execute('CREATE TABLE trades (id INTEGER, bucket INTEGER, cents INTEGER)')
    with open('trades.csv') as f:
        rows = csv.reader(f)
        next(rows)
        db.executemany('INSERT INTO trades VALUES (?, ?, ?)', (tuple(map(int, r)) for r in rows))
    db.execute('CREATE INDEX bucket_index ON trades(bucket)')
"""
    measure([sys.executable, "-c", sqlite_create], work)
    sqlite_query = "import sqlite3; print(sqlite3.connect('trades.sqlite').execute('SELECT sum(cents) FROM trades WHERE bucket=3').fetchone()[0])"
    report("SQLite indexed aggregate", [sys.executable, "-c", sqlite_query], work, expected)
    print(json.dumps({"sqlite_bytes": (work / "trades.sqlite").stat().st_size, "csv_bytes": (work / "trades.csv").stat().st_size,
                      "parquet_bytes": (work / "trades.parquet").stat().st_size}))
    # Objects are identical for each linker; compilation is outside the timing.
    objects = []
    for i in range(120):
        source = work / f"fn{i}.c"
        source.write_text(f"int fn{i}(void) {{ return {i}; }}\n")
        obj = source.with_suffix(".o")
        subprocess.run(["gcc", "-O2", "-c", source, "-o", obj], check=True)
        objects.append(str(obj))
    (work / "main.c").write_text("int fn119(void); int main(void) { return fn119() != 119; }\n")
    subprocess.run(["gcc", "-c", "main.c", "-o", "main.o"], cwd=work, check=True)
    for name, options in [("GNU default linker", []), ("mold linker", ["-fuse-ld=mold"])]:
        report(name, ["gcc", *options, "main.o", *objects, "-o", "app"], work)
        subprocess.run([str(work / "app")], check=True)
    # Measure a clean, no-op, and one-file incremental make build on the same sources.
    makefile = "app: main.o " + " ".join(Path(obj).name for obj in objects) + "\n\tgcc $^ -o $@\n"
    (work / "Makefile").write_text(makefile)
    for obj in [*objects, str(work / "main.o"), str(work / "app")]:
        Path(obj).unlink()
    for variant in ("clean", "no-op", "one-file edit"):
        if variant == "one-file edit":
            with (work / "fn119.c").open("a") as stream:
                stream.write("/* incremental edit */\n")
        elapsed, rss = measure(["make", "-j2", "app"], work)
        subprocess.run([str(work / "app")], check=True)
        print(json.dumps({"task": f"Make {variant}", "ms": round(elapsed, 2),
                          "peak_rss_kib": rss, "accuracy": "executable exit 0"}), flush=True)
