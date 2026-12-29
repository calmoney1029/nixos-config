# Engineering defaults
- On this NixOS workstation, declare permanent applications and tools in `~/Projects/codex-workstation/flake.nix` or its NixOS modules. Use pinned development shells for temporary and project-specific dependencies.
- Read the nearest AGENTS.md and git status. Use the project lockfile and documented environment.
- Retrieve narrowly with rg, git diff --stat, targeted line ranges, and ast-grep for syntax-aware searches. Use repo-retrieval for unfamiliar or large repos.
- Keep command output concise. Use codex-run for verbose tests/builds; retain and inspect the full log when needed.
- Preserve user changes. Run focused tests, relevant broader checks and git diff --check. Report actual results and uncertainty.
- Request approval before elevated/network access, destructive actions, hardware flashing, production changes or live orders. Keep secrets out of prompts, logs and commits.
- Record durable decisions, commands and remaining work in project docs; use concise handoffs before compaction.

# Browser automation
- Use `agent-browser` as the default local browser automation CLI. Read `agent-browser skills get core` before use, create a named session per task, use compact `snapshot -i` output and element references, and close the task's session when finished. Use screenshots when visual inspection is needed. Keep AI sessions separate from the user's Chrome profile.

# AI worker routing
- Apply the ai-delegation skill by default across projects. Codex manages tasks, handles critical decisions, independently verifies results and integrates changes.
- Use Ollama for suitable bounded text tasks and Antigravity for substantial engineering tasks when cloud access and the workspace scope are authorized. Use deterministic tools and direct Codex work for small tasks where delegation overhead outweighs its benefit.
- Follow project-specific instructions, quota checks and existing network/approval requirements. Send only authorized, sanitized context to cloud workers. Use separate worktrees for delegated edits and review their results before integration.
- Check Codex quota locally before substantial work and between milestones. At 10% or less in either active quota window, hand off authorized engineering to detached Antigravity jobs using the ai-delegation skill, then resume Codex review after the quota resets.
