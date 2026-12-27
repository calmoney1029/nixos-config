# Codex-first optimization

This extends the original [system assessment](assessment.md). The workstation is prepared for local Codex use with a small set of deterministic tools, project-specific environments, and explicit opt-in features. Nothing has been activated on the OS.

## Prioritized changes

| Priority | Implemented in staged configuration | Reason |
|---|---|---|
| 1 | Concise global AGENTS.md, scoped skills, engineering and efficient profiles | Minimize context loaded for every task while retaining reusable workflows. |
| 1 | ripgrep, fd, ast-grep, Universal Ctags, Git | Cheap file discovery and precise structural and symbol retrieval without an always-running index. |
| 1 | codex-run, RTK (explicit use), profile-level tool-output budgets | Keep large compiler and test output outside the active transcript, retain error evidence and actual exit status. |
| 2 | Local ccache and sccache in specific shells, Nix binary cache and nix-direnv | Avoid repeated compilations and dependency resolution. |
| 2 | 4 GiB-class compressed zram, 2 Nix jobs × 4 cores, weekly trim, store deduplication | Provide memory headroom and reduce SSD writes while retaining the working OS configuration. |
| 2 | Workload monitoring script, sysstat and DNS utilities | Observe pressure, power, temperatures, I/O and latency before further tuning. |
| 3 | On-demand Playwright Chromium shell | Isolated browser automation with version-matched browser and library, no persistent automation process. |
| 3 | Optional NVIDIA target, CPU/CUDA llama.cpp shells | Local summarization or experiments when a small model is useful and its quality can be checked. |

## Context and token use

Use `codex-engineering` for complex engineering. Use `codex-efficient` or `codex -p efficient` for routine changes, targeted questions and focused tests. The latter requests medium reasoning effort without changing the existing model, and uses a 4,000-token stored-output limit compared with 6,000 in engineering. The selected model must support medium effort. The profile does not alter account subscriptions or authentication. If a profile is rejected by your installed CLI or managed policy, use the existing profile and inspect the error. The limits are intended to bound individual stored tool results, not cap overall session cost.

Use `/status` to inspect context, `/compact` when a long thread approaches its context limit, and `/new` when beginning unrelated work. Preserve the default model-specific automatic compaction threshold: premature compaction can add latency and lose details. Before compaction, retain the goal, constraints, modified files, test outcomes and next unresolved issue in a short project note. A compacted summary is evidence to verify against actual files, not a substitute for them. Reuse a stable instruction prefix and resume an ongoing task instead of repeating entire repository dumps. Use project docs and small scoped skills for durable context. See [Codex configuration reference](https://developers.openai.com/codex/config-reference), [developer commands](https://developers.openai.com/codex/cli/slash-commands), and [OpenAI guidance on concise skills](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra).

The installed skills (once the user runs the installer) target repository retrieval, engineering verification and long-running builds. They have narrow descriptions and load on demand. They live under ~/.agents/skills according to the official [skill discovery documentation](https://developers.openai.com/codex/skills). For project-specific conventions, place AGENTS.md near the relevant code. Avoid large global API manuals, copied vendor docs, repeated lists of basic instructions, and globally enabled overlapping MCP tools.

For usage comparisons, use the same input commit, task, model and acceptance criteria. Run in separate worktrees or fresh test copies, compare test success, elapsed time, number of tool calls and token usage. If you have authorized a paid or quota-consuming session, collect JSON events with:

```bash
umask 077
codex exec --json --sandbox workspace-write "A small, controlled test task" > /tmp/codex-baseline.jsonl
jq -c 'select(.type == "turn.completed") | .usage' /tmp/codex-baseline.jsonl
```

Repeat under the efficient profile for an equivalent task. Inspect usage fields, including cached input if present. Avoid printing the complete raw JSON event stream: it may contain source, prompts or commands. Token counts depend on tokenizer, internal caching and the sequence of calls. Output byte reduction is only a proxy; no cloud token benchmark was run in this session. [OpenAI skill evaluation guide](https://developers.openai.com/blog/eval-skills).

## Retrieval, indexing and tool choice

A normal task starts with `git status --short`, `git diff --stat`, `rg --files` with a narrow glob, and a search for likely identifiers. Use `rg -n --max-count 10 'symbol' src` for the first pass and refine if needed. Read line-numbered excerpts and the existing test. `ast-grep --lang python -p '$FUNC($$$ARGS)' src` is an example of structural search, useful when text matches would return unrelated expressions. Confirm supported patterns with the installed CLI. The [ast-grep project](https://github.com/ast-grep/ast-grep) provides syntax tree matching without an embedding service.

For repeated symbol lookups on large projects, generate an ephemeral index inside a private temporary directory. Only run it at a known project root, on reviewed source file types:

```bash
index_dir=$(mktemp -d)
git ls-files -z -- '*.c' '*.h' '*.cpp' '*.rs' '*.py' |
  xargs -0 -r ctags --output-format=json -a -f "$index_dir/tags.json"
rg -n '"name":\s*"my_symbol"' "$index_dir/tags.json"
```

Universal Ctags is a small local index; no embedding database or continuous filesystem scan. Refresh it when the project changes and avoid including generated code, datasets, keys, credentials, and vendor files. For symbol-level cross-file editing in large codebases, [Serena](https://github.com/oraios/serena) offers language-server-backed retrieval. Its MCP schemas, indexing time and language servers add overhead and it is absent from the pinned Nixpkgs set under that name, so trial it only per large project after pinning a reviewed release. Avoid globally loading an MCP server when direct CLI retrieval works.

[RTK](https://github.com/rtk-ai/rtk/) is available in the pinned channel at 1.2.1. It compresses many routine CLI outputs; upstream reports substantial savings but those are not measured here. Start with `rtk git status`, `rtk git diff` and `rtk gain`. Treat its savings reports as estimates. Use the real command when reviewing critical errors or exact diffs. RTK's automatic Codex hook changes command handling; review its proposed changes via the version's help and dry-run before enabling. The configuration intentionally requires explicit invocation during the trial.

The installed Codex CLI already supports efficient native search and background terminals. Prefer one narrowly scoped command or parallel independent reads over many repetitive calls. `codex-run` is useful for verbose commands when streaming full output is unnecessary:

```bash
codex-run cmake --build build --parallel 4
codex-run pytest -q
```

It retains a complete private log in a temporary directory, prints a small tail, and propagates the original command status. Inspect the relevant error with `rg -n 'error|FAILED' /tmp/codex-run.EXACT/output.log` only for the exact log path for the current task. Do not invoke commands that print secrets. Use `scripts/benchmark-output.sh` to repeat the synthetic output test.

## Builds and dependency caches

Use a build directory, incremental builds, Ninja where appropriate, and the Nix binary cache with the committed lock. Rebuild individual dev shells only when their inputs change. Avoid globally enabling CUDA, mixing unstable packages, or enabling Nix's ccache overlay: system-level cache overrides can alter build reproducibility.

In the systems or embedded shell, opt into C/C++ cache per project.

```bash
ccache --max-size=5G
ccache --show-stats
cmake -S . -B build -G Ninja \
  -DCMAKE_C_COMPILER_LAUNCHER=ccache \
  -DCMAKE_CXX_COMPILER_LAUNCHER=ccache
cmake --build build --parallel 4
ccache --show-stats
```

Use the project-specific generator if it is already configured. Benchmark two identical builds in fresh temporary build directories with shared cache and compare hits and time; do not delete existing build outputs. [ccache reference](https://ccache.dev/manual/latest.html).

For repeated nonincremental Rust builds or isolated worktrees, evaluate `SCCACHE_CACHE_SIZE=5G CARGO_INCREMENTAL=0 RUSTC_WRAPPER=sccache cargo build -j 4 --locked`, then `sccache --show-stats`. Ordinary incremental Rust builds often perform well without this wrapper. No sccache service is started globally. [sccache Rust documentation](https://github.com/mozilla/sccache/blob/main/docs/Rust.md).

Keep uv's default user-local cache and a checked-in uv.lock; use `uv sync --locked` or the Nix scientific shell. Use npm/pnpm lockfiles and existing package caches. No shared remote caches or plaintext credentials. Keep Nix store, project sources, browser cache and build artifacts on the NVMe with adequate free space.

## CPU, memory, storage, background tasks and heat

The i5-9300H has four physical cores and eight logical CPUs, with intel_pstate active. The observed powersave governor uses balance_performance EPP on AC; a powersave label under intel_pstate does not imply fixed low frequency. Leave GNOME's power management available. The two-job/four-core Nix limit is a reasonable initial cap; try two/four versus one/four on a representative build, comparing total time, memory pressure and temperature. Do not install a custom scheduler, disable SMT or CPU security mitigations, force a fixed clock, or disable thermal throttling.

Use `nice -n 5` for long background jobs if responsiveness degrades. On the real GNOME host, a user systemd scope with CPUWeight can isolate a batch task. Prefer a single tmux session and independent worktrees only where tasks do not contend for the same files or resources. Start with one agent foreground and one batch job. Use `systemd-inhibit --what=sleep --who=engineering --why="active simulation" --mode=block COMMAND` on AC only for specifically authorized uninterrupted work. It is tied to the command lifetime, and leaves session locking in place. [systemd inhibit reference](https://www.freedesktop.org/software/systemd/man/261/systemd-inhibit.html).

Zram is configured at 25% of usable RAM, with the NixOS default zstd algorithm, around 4 GiB logical compressed swap capacity. It consumes physical memory dynamically; it is not an extra 4 GiB of RAM. Keep vm.swappiness=60 initially and compare zramctl and memory PSI during a real build before adjusting. Linux permits higher values for in-memory swap but optimal settings depend on workload. A disk swap file could be considered only if pressure still causes OOM and after storage/hibernation review. [Linux zram](https://docs.kernel.org/admin-guide/blockdev/zram.html), [Linux VM controls](https://docs.kernel.org/admin-guide/sysctl/vm.html).

Keep this ext4 filesystem and current NVMe none scheduler. Periodic TRIM and Nix store deduplication are configured; no partitioning, disabling barriers, tmpfs conversion, forced writeback, drop-caches or readahead experiments. The kernel uses available memory as page cache and reclaims it when necessary. A currently 128 KiB read-ahead on an NVMe is adequate for small-file repository reads unless testing proves otherwise.

CPU package temperature was 79°C at initial inspection, later 65°C and again 79°C when gathering measurements. These are transient readings. Avoid synthetic stress until cooling is confirmed. On AC, compare a representative compile using `scripts/measure-workstation.sh` before and after and sample sensors during the run. If the laptop sustains thermal throttling, reduce concurrency and inspect vents/fans before changing power policy. Use powertop only for diagnosis when needed, no automatic tuning. The NVIDIA GPU was runtime suspended; retain that idle behavior with any optional driver change.

The session cannot query systemd or the full host process namespace, so no background service was disabled. On the real system use `systemctl --type=service --state=running`, `systemctl --user --type=service --state=running`, `systemd-analyze blame`, and `ps -eo comm,rss --sort=-rss`. Investigate high-cost services first; retain GNOME/GDM, NetworkManager, PipeWire, power management, security and updates. sysstat is installed for manual iostat/pidstat diagnostics without enabling scheduled collection.

## Browser and connectivity

Keep Firefox as the normal browser. Use a separate clean Firefox profile for nonauthenticated research if extensions or many tabs cause pressure. Avoid duplicating large browser profiles or globally disabling browser sandbox, site isolation, TLS checks, tracker protections or auto-updates. Close automation browser contexts promptly and use exact DOM/text evidence before taking full-page screenshots.

The browser dev shell provides Python Playwright and the Nix-pinned Chromium browser bundle. Run `nix develop "path:$HOME/Projects/codex-workstation#browser"`, then `python scripts/browser-smoke.py` from the configuration repository. The smoke test is offline and requests the Chromium sandbox explicitly. Launch from the normal user terminal if nested sandbox restrictions prevent browser setup; no debugging port or persistent session is configured. Use isolated browser contexts and do not attach to personal browser profiles or expose their cookies. [Playwright browser contexts](https://playwright.dev/python/docs/api/class-browsercontext).

NetworkManager and iwlwifi are already working. No measured DNS evidence warrants switching resolvers or enabling a second local DNS cache. Direct DNS and Nix daemon access are blocked by this agent's sandbox, so that is not evidence of slow host DNS. On the host use `scripts/measure-workstation.sh --network` to measure public HTTPS DNS, connect and TLS timings, and `nmcli device status` and `ip -s link` for connectivity. Repeat on AC and Wi-Fi. If DNS dominates, compare the current resolver to candidate secure resolvers with dig using public names only before changing anything. Do not weaken TLS, expose proxy services, or globally modify Wi-Fi power settings without comparing latency and battery impact.

## Local AI

Use deterministic filters and retrieval first, because they require no inference. The existing llama.cpp CPU shell permits small, offline GGUF models to summarize public logs or documentation or classify files if that is genuinely faster than reading the material. Verify the original source, and do not feed model output directly to a shell. Use the optional CUDA target only after driver verification. A 1–3B Q4 model and short context is the first practical experiment; the GTX 1650's 4 GB VRAM and 16 GB system RAM constrain larger models. No model download or server was started. Codex remains the primary coding agent.

## Measured results and validation

| Measurement | Result | Scope |
|---|---|---|
| rg vs grep, fixed NixOS module tree, 3 warm runs | rg 16/11/13 ms, grep 24/21/21 ms, 16 results each. Medians 13 and 21 ms (~1.6× speedup) | Actual local commands; small scan and noisy timing |
| codex-run successful synthetic build | 450,000 bytes / 10,000 lines → 994 bytes / 23 lines (~99.78% terminal byte reduction); full original log kept | Actual script benchmark; not actual model tokens |
| codex-run failure | Exit status 37 preserved, error printed | Actual test |
| RAM/CPU/I/O pressure at sample | 13 GiB available, no swap, near-zero pressure | Read-only snapshot; not a representative build |
| Local profile installation | All three skills and two profiles installed into test directories; rerun idempotent; previous conflict test refused overwrite | Actual temporary fixture, no live Codex config changed |
| Base and NVIDIA NixOS configs | No failed assertions; evaluated through toplevel derivation paths | Installed channel, no Nix build |
| Eleven dev shells | All evaluated through derivation paths, including browser, CPU and CUDA | No package realization |
| GPU, browser, ccache, RTK and agent A/B usage | Pending actual package build and user-approved trials | Sandbox cannot access daemon or host DNS; no cloud quota consumed |

The official skill validator could not run because Python execution is blocked by the current sandbox; file names and frontmatter were checked with awk. Skills were deliberately kept instruction-only, with no hidden scripts. Bash scripts passed syntax validation. No thermal stress, destructive storage benchmark or network-wide setting change was performed.
