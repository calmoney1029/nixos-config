# Workstation optimization, phase two

December 27, 2026. The previously installed baseline is running. The proposed update uses NixOS 26.11 and the existing lock at revision `6aa7b2cef3e53e8098d6f01a7dc8f54b350f4957`. The user requested that the new system remain built for manual activation.

## Desktop and shell

`modules/terminal.nix` configures the XDG default terminal (Kitty) for GNOME and other desktops. Super+T launches Kitty using its single-instance mode, sharing the glyph cache between windows. The current GNOME custom-keybinding list was empty. The desktop binding is an overridable dconf default. The Kitty defaults are in `/etc/xdg/kitty/kitty.conf`, under user configuration precedence. The original Kitty Ctrl+Backspace, Ctrl+Shift+arrow handling and Alt+click behavior are adapted from the cousin's configuration. Opaque compositing, 10,000 lines of scrollback, no disk-backed pager history, 10 ms repaint delay, 3 ms input delay and monitor synchronization balance latency and resource use. The existing GPU path remains in use.

The cousin's public repository HEAD was checked again at `c7de647b7797a8502af9f9f5478e7fd754c212e6`, matching the previous reviewed snapshot. Its Kitty remote-control socket and passwordless sudo for suspend/brightness are unnecessary for the existing GNOME workstation. Nix downloads, builds and agent work succeed as an ordinary user. GNOME handles brightness/suspend and system generation activation stays administrator-authorized. No cousin-specific host settings were imported. [Reference repository](https://github.com/cragone/nixos-config), [Kitty configuration](https://sw.kovidgoyal.net/kitty/conf/), [Kitty performance](https://sw.kovidgoyal.net/kitty/performance/).

`cdx` opens or reattaches the `codex` tmux session. Ctrl-b then `c` opens a new window, `%` splits horizontally, `"` splits vertically, and `d` detaches. Splits inherit the pane's current directory, true color is enabled for Kitty, and scrollback is bounded at 10,000 lines. Use independent repositories/worktrees for parallel changes. tmux survives closing a terminal; after reboot use `codex resume` as appropriate. The tmux server starts only when requested.

| Tool | Configuration and use |
|---|---|
| Zoxide | Interactive Bash `z PROJECT` and `zi` directory jumps; ordinary `cd` still works. |
| Starship | Short prompt with directory, Git branch/status and command duration, bounded scans. |
| Atuin | Local searchable interactive history on Ctrl-R, standard up-arrow, sync and daemon disabled. |
| Yazi, Btop | On-demand file manager and resource monitor. |
| Delta, Difftastic | `gdd` for highlighted Git diffs, `gds` for structural diffs; regular `git diff` remains suitable for scripts. |
| Just, Watchexec, Tokei | On-demand task recipes, filesystem-triggered development commands and source counts. |
| Nixd, Ty, Poppler, PDFgrep | Nix/Python language servers and page-targeted PDF text work. |

All shell hooks are interactive. The login shell is Bash. No persistent agent, index, history-sync service, or new GPU driver is needed.

## Codex autonomy

The live `~/.codex/config.toml` already contained `sandbox_mode = "danger-full-access"` and `approval_policy = "never"`; Codex CLI 0.180.0 confirms both values are officially supported. A real default-config `codex exec` completed ordinary Nix daemon access, HTTPS access to the public Nix binary cache and creation of a disposable marker file (three commands exited 0, no approvals, no sudo). The workstation build fetched pinned dependencies successfully using the ordinary user's Nix daemon access. The user-level authentication, model, profiles, instructions and three existing skills were preserved. The existing installer added the new `code-intelligence` skill without overwriting anything. [Codex configuration reference](https://developers.openai.com/codex/config-reference).

After activation, `codex-engineering` and `codex-efficient` load the existing profiles with explicit full-access/never-ask overrides. For unfamiliar repositories, `codex-restricted` starts with read-only sandbox and on-request approval; it provides the CLI's supported restricted shell mode. Direct `codex --profile engineering` and `codex --profile efficient` keep the installed profiles' original workspace-write/on-request behavior. Full-access launches still run as the local user. System activation is a separate administrator command.

Before activation the built launcher is usable at `./result/sw/bin/codex-restricted`, or run `codex --sandbox read-only --ask-for-approval on-request`. Its native sandbox rejected a disposable file write with a read-only filesystem error (exit 1, no marker created), and a local prompt-input configuration check returned exit 0.

## Code navigation and document processing

Use `rg` and `ast-grep` first for a narrow search, then a temporary Ctags index for repeated lookups. For a trusted repository that benefits from semantic callers, the new pinned opt-in shell is available from its working directory:

```bash
nix develop "path:$HOME/Projects/codex-workstation#code-intelligence"
codegraph init --yes --local-only .
codegraph callers normalize --path .
codegraph sync .
codex-efficient
```

Use the new skill or instruct Codex to use CodeGraph for caller and impact questions. Query and verify relevant source directly. The shell disables CodeGraph telemetry, background daemon, watching and self-update checks. The local index is refreshed explicitly after edits. SCIP, Tree-sitter and Repomix are available for experiments with structural indexing and scoped source packaging. SCIP needs language-specific indexers; whole-repository packs can add irrelevant context. None of these tools registers a global MCP server. [CodeGraph](https://github.com/colbymchenry/codegraph).

Serena's open-source semantic LSP backend was evaluated at upstream commit `fe31475aa5f6c5dc8318417f9073a5dae9080262`. It is available as the opt-in `serena-native` launcher within the same shell. The first attempt with Serena's managed Python 3.13 runtime failed on NixOS (exit 127). A retry using pinned Nix-native Pyright 1.1.415 indexed all 252 Python files in 2.215 s (340 KiB project cache). The corrected launcher independently indexed all 252 files. It uses a dedicated Serena state directory and disables GUI/dashboard logging windows. The initial help-only Serena invocation created an empty default `~/.serena/memories/global` directory before `SERENA_HOME` was set; subsequent index and launcher trials used disposable state. The launcher pins Serena's source Git commit and uses uv to resolve its Python dependencies when invoked. These dependencies are outside the Nix closure and are resolved by uv. The existing Codex MCP setup is untouched. To repeat, run `serena-native project index --language python .` within a trusted project. Serena semantic agent token savings were not measured in this trial. CodeGraph had the stronger end-to-end evidence. [Serena source and tool workflow](https://github.com/oraios/serena), [Serena local CLI setup](https://github.com/oraios/serena/blob/main/docs/02-usage/030_clients.md).

Headroom 0.44.0 was identified in pinned nixpkgs as an experimental tool-output/context compression layer. Its live proxy would add another component to the authenticated Codex request path. Existing `codex-run` and RTK provide deterministic output reduction without modifying that path. Headroom's published claims were not independently reproduced here, so the proxy was left out of the system. [Headroom](https://github.com/headroomlabs-ai/headroom).

`pdfgrep -n 'KEYWORD' file.pdf` identifies pages. Use `pdftotext -f PAGE -l PAGE -layout file.pdf -` to extract the relevant text. A 100-page synthetic PDF yielded 5,898 bytes for the entire document and 65 bytes for the matching page (98.9% fewer bytes). Warm five-run mean extraction time was 17.0 ms for all pages and 10.3 ms for one page; these are byte/time proxies, not measured LLM token counts. Scanned documents require OCR on selected pages if needed.

## Controlled measurements

All trials ran on the Acer Nitro's installed GNOME/NixOS baseline, with the proposed Kitty config and built packages where specified. The original terminal was Kitty 0.51.1; Ghostty 1.4.0 was realized through `#terminal-trial`, without installing it system-wide. Three short GUI sessions per terminal each emitted 10,000 lines in identical paced batches and then exited.

| Median of 3 | Kitty | Ghostty |
|---|---:|---:|
| Elapsed (startup, workload and exit) | 1,110 ms | 1,210 ms |
| Process CPU time | 436 ms | 632 ms |
| Peak RSS (KiB) | 130,340 | 142,936 |
| Successful exits | 3/3 | 3/3 |

Kitty used about 31% less measured CPU time and 9% less peak RSS on this workload. First-run times were 1,250 ms and 2,215 ms, respectively. This measures whole-session process resource use, not display latency, GPU memory or energy. The balanced default timing settings are retained. `scripts/benchmark-terminals.py` repeats the workload in the trial shell after building `result`.

For interactive Bash initialization, explicitly sourced system bashrc with the same shell, temp XDG state and five warm trials. Mean 22.1 ms baseline versus 55.3 ms candidate, with measured peak process RSS 6.6 versus 23.9 MiB. The candidate adds ~33 ms to a new interactive shell. The tradeoff is interactive history, navigation and prompt functionality with zero initialization for noninteractive automation. The candidate's `z`, `cdx`, `gdd`, `gds`, Starship and Atuin hooks were present. The tmux smoke test used a disposable server and confirmed history 10,000, mouse on, 15-second status refresh and 10 ms escape time. XDG selection returned `kitty.desktop` using the built desktop files and config.

CodeGraph 1.6.3, 252-file synthetic Python tree with decoy comments and two true callers, no daemon/watch/telemetry. Cold index 637 ms, 604 KiB after incremental update. Three warm `rg normalize` runs were 6–7 ms and 13,571 output bytes; specific `rg 'normalize\('` was 5–7 ms and 134 bytes; structured CodeGraph caller results took 114–116 ms and 214 bytes, including caller/import distinction. Incremental sync after adding a third caller took 456 ms and the next query included it. Use precise text search first for simple queries. For relationships across files, CodeGraph provides a compact structured result. Run `scripts/benchmark-retrieval.sh` inside the code-intelligence shell to reproduce.

### Real Codex comparisons

CLI 0.180.0, model `gpt-6.2-sol`, medium effort, identical prompt and tests within each pair, separate identical synthetic project copies, same authentication, full access and no approvals. The first pair compared default configuration to the efficient profile. The second optimized variant used the efficient profile plus a prebuilt CodeGraph index and scoped instruction to use it. All runs returned exit 0, passed all three tests, and left test files unchanged. Both retrieval variants reported the correct three direct callers (including `test_normalize`). Final patches were inspected.

| Task and variant | Elapsed | Input tokens | Cached input | Output tokens | Command calls | Tests |
|---|---:|---:|---:|---:|---:|---|
| Ledger standard | 18.412 s | 73,894 | 68,613 | 337 | 3 | 3/3 |
| Ledger efficient | 21.065 s | 77,700 | 71,657 | 356 | 3 | 3/3 |
| Retrieval standard | 21.433 s | 126,007 | 117,888 | 553 | 5 | 3/3 |
| Retrieval efficient + CodeGraph | 15.549 s | 90,233 | 81,644 | 394 | 3 | 3/3 |

The simple patch showed no optimization benefit. The retrieval trial reduced cumulative input tokens by 28.4%, output tokens by 28.8%, command calls from five to three and agent elapsed time by 27.5%. With the 0.635 s index cost included, elapsed time was still ~24.5% lower. Uncached input was 8,119 vs 8,589 for retrieval (optimized 5.8% higher), so total token reduction does not establish lower billed cost. Prompt caching, agent variability and only one trial per arm limit generalization. Each fixture and raw JSON event log is kept in a private temporary directory; summaries are recorded here. Repeat with `scripts/benchmark-codex.sh gpt-6.2-sol medium ledger` and, in the code-intelligence shell, `scripts/benchmark-codex.sh gpt-6.2-sol medium retrieval`. Both consume ordinary Codex quota.

## Activation and rollback

The updated pinned flake was evaluated and built, and the closure diff reviewed before activation. Current generation remains pinned by `/run/current-system`; the original configuration backup remains at `~/Projects/codex-workstation-backups/original-sNrtw1`. The new closure remains rooted by `result`. Final `scripts/validate.sh` returned 0, with both NixOS configurations and all 14 development shells evaluated and the baseline configuration built. ShellCheck, Bash syntax checks, Python syntax parsing, and `git diff --check` passed. Final build log: `/tmp/codex-run.QWZ0Phlh/output.log`. The system closure grew by approximately 400.5 MiB from 9.36 GiB to 9.75 GiB. This includes shell/native-language tooling and dependencies; trial tools are separate shells. Running baseline: `/nix/store/gaiy52lmb80c5rd4d56drgc2ifds2yzf-nixos-system-nixos-26.11.20261227.6aa7b2c`. Built candidate: `/nix/store/1dj5m5wzhln80q0faawqlkja7qq5ps8r-nixos-system-nixos-26.11.20261227.6aa7b2c`.

Run these commands from your normal terminal when ready:

```bash
cd ~/Projects/codex-workstation
nix store diff-closures /run/current-system ./result
sudo nixos-rebuild test --store-path "$(readlink -f result)"
./scripts/verify-workstation.sh --with-codex-profile
```

Try Super+T and `xdg-terminal-exec --print-id`, open a new Bash/Kitty window, attach/detach `cdx`, and check GNOME, Wi-Fi and audio. The temporary activation requires administrator privileges. After successful manual verification, if you want a bootable persistent generation:

```bash
sudo nixos-rebuild switch --store-path "$(readlink -f result)"
```

Reboot into the existing generation if a temporary test is problematic. After a persistent switch, use `sudo nixos-rebuild switch --rollback` or select the previous boot generation. Keep both system generations and the original backup.

### Kitty idle-window closing (2026-12-27)

The installed Kitty 0.51.1 defaults to `confirm_os_window_close -1` and is packaged with `shell_integration enabled no-rc`. Its Bash integration must therefore be sourced by the user's Bash startup file. Added a guarded `source "$KITTY_INSTALLATION_DIR/shell-integration/bash/kitty.bash"` to `~/.bashrc` for interactive Kitty shells. This preserves the default close confirmation for running commands and allows idle prompts to close immediately. Existing shells can load the change with `source ~/.bashrc`; new shells do so automatically. `bash -n ~/.bashrc` passed. An isolated PTY test emitted idle, command-start and return-to-idle OSC 133 markers, and a temporary Kitty window closed successfully using the Hyprland close dispatcher without confirmation.
