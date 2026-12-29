# Browser setup

Use Google Chrome for the user's desktop browser and `agent-browser` for AI automation. The agent CLI uses the same pinned Chrome executable in its own headless browser session. Accessibility snapshots and element references help agents interact with pages using compact text output.

## User installation

After approval for network downloads, run from the repository:

```bash
nix profile add "path:$PWD#chrome" "path:$PWD#agent-browser"
xdg-settings set default-web-browser google-chrome.desktop
xdg-mime default google-chrome.desktop x-scheme-handler/http x-scheme-handler/https text/html
xdg-settings get default-web-browser
agent-browser --version
```

The user profile installation requires no NixOS activation. The existing `browser` development shell remains available for reproducible Python Playwright tests.

## AI browsing

```bash
export AGENT_BROWSER_SESSION="$(agent-browser session id --scope worktree --prefix task)"
agent-browser open https://example.com
agent-browser snapshot -i
agent-browser close
```

Use snapshots and element references for routine interaction, screenshots when visual layout matters, and named sessions when tasks need independent browser state. The automation tool should use its own session by default.

## Installed and verified

The user profile installation completed successfully on 2026-12-27 with Google Chrome 159.0.8154.112 and agent-browser 0.41.1. The full installation log is `/tmp/codex-run.HsLKMxAE/output.log`.

`xdg-settings get default-web-browser` and `xdg-mime query default` for HTTP, HTTPS and HTML all return `google-chrome.desktop`. The local agent-browser test launched Chrome in a named headless session, extracted an accessibility snapshot, filled a text field, clicked a button and verified the resulting heading. The test session was closed. Both the installed and repository Codex `AGENTS.md` now specify agent-browser as the default local browser automation CLI.
