---
name: task-efficiency
description: Offload repetitive deterministic data analysis, document extraction, benchmark reporting, and expensive batch operations to local tools.
---
- For repeated operations, write or reuse a small local script with explicit inputs and an executable acceptance check. Return aggregates and failures; keep full intermediate outputs in local files. Prefer Python standard library, jq, SQLite, or established project dependencies.
- For larger CSV/Parquet aggregates, use DuckDB with the workstation flake package `#duckdb` via nix shell and verify results against a reference. Use bounded threads and integer units or explicit tolerances.
- For a specific PDF page, use `codex-pdf FILE PAGE`. If a scan has no text layer, enter `nix shell "path:$HOME/Projects/codex-workstation#tesseract-eng"` first; use `--ocr` on mixed-content pages when needed. Verify OCR measurements against the page.
- For independent deterministic tasks, batch commands or use bounded local parallelism after measuring resource contention. Reuse existing incremental builds, locks, indexes and project tests. Keep dependent edits and checks sequential.
- For repetitive simple agent tasks, use `codex-task routine`; choose standard/complex on judgment and verification requirements. Use explicit model overrides only for validated workloads. Inspect `codex-usage --latest` for measured cache/input/output counters.
- Keep instructions stable, resume related work, and keep durable project knowledge in a concise project note containing decisions, exact checks, pending steps and source locations. Use /compact only when necessary, and confirm the summary against actual state.
