---
name: long-running-builds
description: Run and monitor verbose builds, full test suites, simulations or benchmarks that may take several minutes or contend with the laptop's memory and CPU.
---
Use `codex-run <command> [args...]` for bounded output and a private complete log. Preserve the command's actual exit status; inspect failure sections using rg or sed on the log. If live output is needed, monitor the printed log path with bounded tail.

Use tmux for interactive survivability. Limit compile and simulation parallelism to the laptop's measured memory/temperature budget. Prefer a low-priority scope or `nice -n 5` for batch work if responsiveness suffers. Use an explicit temporary sleep inhibitor only when a task must continue without suspend. Avoid additional worktrees or agents unless their tasks can run independently. During long waits, check progress and avoid repeatedly reading entire logs. Report command status, timing and any remaining work.
