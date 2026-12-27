# Engineering defaults
- Read the nearest AGENTS.md and git status. Use the project lockfile and documented environment.
- Retrieve narrowly with rg, git diff --stat, targeted line ranges, and ast-grep for syntax-aware searches. Use repo-retrieval for unfamiliar or large repos.
- Keep command output concise. Use codex-run for verbose tests/builds; retain and inspect the full log when needed.
- Preserve user changes. Run focused tests, relevant broader checks and git diff --check. Report actual results and uncertainty.
- Request approval before elevated/network access, destructive actions, hardware flashing, production changes or live orders. Keep secrets out of prompts, logs and commits.
- Record durable decisions, commands and remaining work in project docs; use concise handoffs before compaction.
