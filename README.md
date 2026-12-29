# NixOS engineering workstation

Personal NixOS configuration for an Acer Nitro AN517-51 laptop. The system uses
a pinned NixOS 26.11 flake, Hyprland as the daily desktop, GNOME as a fallback,
Kitty and tmux, engineering development shells, and a three-AI workflow.

The current system configuration is installed and has survived a reboot.
The repository contains the host configuration, reusable modules, user-service
definitions, Codex workflow instructions, wallpaper, and reproducible tooling.
The historical setup and measurements are documented below.

![Planetfall wallpaper](assets/wallpapers/planetfall.png)

## Configuration layout

| Path | Purpose |
| --- | --- |
| `flake.nix`, `flake.lock` | Pinned system, tools, and development environments |
| `host/` | Laptop-specific configuration and hardware |
| `modules/` | Desktop, performance, engineering, and AI configuration |
| `shells/` | Reproducible project development environments |
| `codex/` | Global engineering instructions, profiles, and skills |
| `scripts/` | Verification, AI routing, usage monitoring, and benchmarks |
| `systemd/user/` | Ollama, daily AI usage snapshots, and wallpaper |
| `assets/` | Personal desktop artwork |
| `docs/` | Setup, decisions, measurements, and rollback instructions |

## Current setup

- [Hyprland desktop, shortcuts and wallpaper](docs/hyprland.md)
- [Workstation optimization and recovery](docs/workstation-phase4.md)
- [Three-AI routing, benchmarks and usage monitoring](docs/ai-delegation.md)
- [Chrome and agent-browser setup](docs/browser.md)
- [Development tools and Codex workflow](docs/codex-optimization.md)
- [Phase two measurements](docs/workstation-phase2.md) and [phase three measurements](docs/workstation-phase3.md)

The original configuration was informed by [cragone/nixos-config](https://github.com/cragone/nixos-config).
See [my note to cragone about the workstation improvements](README-for-cragone.md).
This repository is tailored to this laptop's specific hardware and workflow.

## Package management

Declare permanent applications and workstation tools in the NixOS configuration.
Use a pinned development shell (for example `nix develop .#systems`) for
project-specific or temporary tools. Avoid adding persistent user-profile
packages for everyday applications. The laptop flake declares Chrome,
agent-browser, Antigravity CLI, and both installed Ollama backends. The current
standalone Codex installation is retained until its installed version can be
reproduced without downgrading it.

When migrating the existing user profiles, build and review the system closure
first. After approved activation, verify the system binaries for Chrome,
agent-browser, `agy`, `ollama` and `ollama-vulkan`. Update the existing Ollama
user service and Vulkan drop-in to use `/run/current-system/sw/bin/ollama` and
`/run/current-system/sw/bin/ollama-vulkan` respectively, reload the user daemon
and verify the inference service. Only then remove the duplicate packages from
the default Nix profile and the separate Ollama Vulkan profile. Preserve the
existing user data, credentials and rollback generations.

Migration validation on 2026-12-28 passed offline `nix flake check --no-build`
with the existing lock and an offline build of
`nixosConfigurations.nixos.config.system.build.toplevel`. The closure diff
confirmed the intended application versions and their dependencies. The test
activation and persistent switch passed with administrator approval. Chrome and
agent-browser passed a named-session browser smoke test, all five commands
resolved to the new system profile, and Ollama returned `OK` using 100% GPU
inference after its user service was updated. The default and Vulkan user
profiles are now empty; previous NixOS and user-profile generations were kept.
For rollback to a system generation before this migration, first restore the
previous default and Vulkan user-profile generations using `nix profile rollback`
and `nix profile rollback --profile ~/.local/state/nix/profiles/ollama-vulkan`,
then restore the former Ollama service paths from Git before reloading the user
daemon.

## Build and restore

The checked-in lock pins the Nixpkgs revision. Clone this repository into
`~/Projects/codex-workstation` to retain the documented local paths. On another
machine, review `host/hardware-configuration.nix` before building. The public
repository includes laptop-specific hardware configuration.

```bash
cd ~/Projects/codex-workstation
nix flake check "path:$PWD" --no-build --no-update-lock-file
./scripts/validate.sh nixos
```

The build does not activate the configuration. Review closure differences and
retain earlier generations before approving boot or switch. The current
system has been independently checked using the commands in
[workstation phase four](docs/workstation-phase4.md).

## Historical baseline activation and rollback

These are the original baseline setup steps and rollback instructions. The flake lock is now committed, Git is installed, and the system is already active. The original configuration backup remains outside this repository. Keep it private and verify its SHA256SUMS before recovery.

From your normal terminal with network and Nix daemon access:

```bash
cd ~/Projects/codex-workstation
nix --extra-experimental-features 'nix-command flakes' flake lock "path:$PWD"
```

Use Git via `nix --extra-experimental-features 'nix-command flakes' shell github:NixOS/nixpkgs/6aa7b2cef3e53e8098d6f01a7dc8f54b350f4957#git -c git --version` if Git is unavailable. The project already has a local main branch and an initial commit, created using the installed libgit2 library because the Git executable is absent. After the flake lock is generated, commit it in the Git shell:

```bash
nix --extra-experimental-features 'nix-command flakes' shell github:NixOS/nixpkgs/6aa7b2cef3e53e8098d6f01a7dc8f54b350f4957#git
git status --short
git add flake.lock
git commit -m "Lock workstation nixpkgs input"
exit
```

Review changes before committing. Use a local Git identity or your chosen GitHub identity. Do not publish the host configuration without checking identifiers and personal details.

```bash
./scripts/evaluate-offline.sh
./scripts/validate.sh nixos
```

The validation script checks the flake, builds the selected configuration without activation, and shows the closure diff. Inspect errors and package changes. Once you approve system-level changes, run in sequence, stopping after the test to verify GNOME, Wi-Fi, audio, browser, storage and Codex.

```bash
sudo nixos-rebuild test --store-path "$(readlink -f result)"
./scripts/verify-workstation.sh
# Verify GNOME, Wi-Fi, browser, sound and suspend/resume before persisting.
sudo nixos-rebuild switch --store-path "$(readlink -f result)"
sudo nix-env --list-generations --profile /nix/var/nix/profiles/system
```

If activation causes problems, reboot into the earlier generation from systemd-boot. To revert the persistent system after a switch:

```bash
sudo nixos-rebuild switch --rollback
```

If only a test was activated, reboot to the existing boot generation. Avoid deleting old generations or running destructive GC until the new system has been stable. Review `nix store diff-closures /run/current-system ./result` again after each configuration change. For updates, update the pinned input revision deliberately, regenerate the lock, build, review and commit both files.

## Codex

```bash
./scripts/install-codex-profile.sh
codex --profile engineering
# After the phase two system is activated:
codex-engineering
# Restore Superpowers and Context7 for the signed-in user (requires network access):
codex-install-plugins
# For routine small tasks after installation:
codex-efficient
# For an unfamiliar repository:
codex-restricted
```

The installer only adds files if absent and refuses conflicting existing content. It keeps the base config and existing login intact. The engineering profile is workspace-write, on-request approval, network disabled for shell commands. Existing organization policy may restrict it further. Global AGENTS.md supplies workflow and safety expectations. Four narrowly scoped skills and two profiles support selective context, tool-output budgeting, and routine-task reasoning effort. The phase two wrappers explicitly request full access and never-ask approval for the engineering and efficient profiles, while codex-restricted requests read-only and on-request approval. Plain Codex uses the existing full-access default configuration. See the optimization document for retrieval, logs, compaction and caching. For a new project, adapt codex/project-AGENTS.md into its root AGENTS.md with exact commands and constraints. Use `codex resume --last` to continue in the same project and `codex review` to review a patch. Use `codex --worktree` for isolated work after establishing Git history. Keep task summaries and permanent decisions in project docs. Use `tmux new -s engineering` for persistent terminal sessions; detach with Ctrl-b d and reattach with `tmux attach -t engineering`.

Example focused prompt: “Read AGENTS.md, locate the failing test using rg, make the smallest fix, run the focused suite and report the diff and remaining issues.” For independent validation use `git diff --check`, project test commands and a code review. Never paste secrets or authentication files.

## Development shells

Run from this repository using `nix develop "path:$PWD#simulation"`. From any other project, run `nix develop "path:$HOME/Projects/codex-workstation#simulation"` (it keeps the current working directory).

| Shell | Tools and typical validation |
|---|---|
| default | Git, rg, Python, uv, GCC, Make, CMake |
| systems | GCC, Clang, GDB, CMake/Ninja, Rust/Cargo/rustfmt/clippy, Node.js. Use ctest, cargo test, npm test |
| embedded | PlatformIO, ESPFlash, OpenOCD, host C/C++, pyserial. Pin ESP32 board, platform and framework in platformio.ini; use pio run before any flashing |
| fpga | Icarus Verilog, Verilator, GHDL, Yosys, nextpnr, GTKWave. Compile, simulate and synthesize against the specific FPGA device; vendor-specific flows may require separate tools |
| circuits | ngspice and KiCad. Batch simulate with ngspice -b circuit.cir, verify against known reference values |
| simulation | NumPy, SciPy, SymPy, pandas, matplotlib, pytest. Record seed, units, tolerance and fixtures |
| cad | OpenSCAD, FreeCAD, trimesh, NumPy, pytest. Use openscad -o part.stl part.scad and validate mesh watertightness and dimensions |
| trading | Scientific stack, scikit-learn, statsmodels, backtesting, yfinance. Use historical fixtures, walk-forward validation, fees, slippage and paper trading only |
| local-ai | CPU llama.cpp, run as a CLI with a user-selected GGUF model |
| local-ai-cuda | CUDA llama.cpp targeted at compute capability 7.5; requires compatible NVIDIA driver and potentially large build |
| containers | Rootless Podman CLI; host rootless user namespaces/storage/networking must be validated before real use |
| browser | Python Playwright and pinned Chromium, isolated headless automation smoke test |

For reproducible project environments, copy shells/default.nix to the project and use a small project flake with the same exact nixpkgs input, exposing the needed shell. Commit that project's flake.lock. Enable direnv per project only after reading .envrc; use `use flake` in the project .envrc and `direnv allow`. Cache results via nix-direnv. For Python dependencies unavailable in Nix, use a project-local uv environment and commit uv.lock. Nix-provided compiled Python packages should be used directly from their shell; keep separately resolved virtual environments separate. ESP32 libraries and toolchains may be fetched by PlatformIO and need project version pins.

## GPU and local inference

Baseline retains Nouveau and Intel graphics. GTX 1650 is Turing, compute capability 7.5, with 4 GB VRAM specified. A 1–3B quantized GGUF with short context is a reasonable first test; a 7B Q4 model can exhaust 4 GB when KV cache/buffers are included. CPU RAM can support modest larger quantized models with slower generation; avoid long contexts, concurrent models and large training runs. GTX 1650 lacks RTX tensor cores. Codex stays the primary agent.

The optional target nixos-nvidia has the actual verified Intel and NVIDIA PCI addresses, proprietary kernel module, PRIME render offload, and kernel-matched NVIDIA driver. This target has been evaluated only. Validate it independently with `./scripts/validate.sh nixos-nvidia`, review the closure, and obtain explicit approval. A driver change deserves a reboot rather than an in-session test. After approval use `sudo nixos-rebuild boot --flake "path:$PWD#nixos-nvidia"` and reboot from a known-good boot menu. Verify `nvidia-smi`, GNOME, suspend/resume, Wi-Fi, external displays, and GPU runtime status. The base target remains the recovery configuration. Later evaluate dynamic GPU power management if the GPU fails to suspend at idle.

CPU baseline with a locally provided GGUF:
```bash
nix develop "path:$PWD#local-ai"
llama-bench -m /path/to/model.gguf -t 4 -p 128 -n 64 -ngl 0
```

After confirming the optional driver and the CUDA shell:
```bash
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used,temperature.gpu,power.draw --format=csv
nix develop "path:$PWD#local-ai-cuda"
llama-bench -m /path/to/model.gguf -t 4 -p 128 -n 64 -ngl 99
```

Use identical model, prompt/generation sizes and repeat counts. If GPU allocation fails, use fewer offloaded layers and a smaller model. Measure temperature, power, VRAM and tokens/sec. CUDA toolkit support and driver versions must match the built package; nvidia-smi reports the driver's supported CUDA API version. The optional CUDA experiment is distinct from the installed Ollama Vulkan user worker, which is documented in phase four. Stop if sustained temperatures or instability warrant investigation.

## Performance checks and optional improvements

- Compare memory availability, zram utilization and rebuild duration before/after. The package build cap is one concurrent job, four cores per job. Adjust based on RAM and thermals.
- Record `free -h`, `swapon --show`, `sensors`, `df -h`, and `systemctl status fstrim.timer`. Compare search timings with `hyperfine 'rg --files' 'find . -type f'` on a fixed representative repo, respecting differing ignore behavior.
- Nix store optimization deduplicates identical files; binary cache defaults remain. Preserve boot generations. Keep GNOME power profiles and default scheduler.
- Optional: rootless Podman after validating subuid/subgid and networking; serial port dialout group only when needed; Zed if Vulkan rendering is stable; Home Manager when dotfile management grows; JupyterLab per simulation project; hardware-specific ESP-IDF and FPGA vendor tools; scheduled backups to a separate drive.
- Build and validate any future configuration change before activation.

## Post-install verification

Following a successful build and closure review, use the exact built store path for both test and switch. The test activation leaves the original boot default available. Run `./scripts/verify-workstation.sh` from your normal GNOME terminal after test activation and manually verify browser connectivity, sound output, suspend/resume, and any external display. Resolve any failures before a persistent switch. The optional NVIDIA configuration requires separate validation.

After the baseline smoke checks pass, install the additive Codex profile and skills with `./scripts/install-codex-profile.sh`, then run `./scripts/verify-workstation.sh --with-codex-profile`. The verifier checks installed programs, GPU driver bindings, Wi-Fi association, GNOME/audio services, swap and Codex profile discovery/login status. It reports failed checks and exits nonzero. Finally run `./scripts/measure-workstation.sh --network` and `./scripts/benchmark-output.sh` to collect post-install measurements. Compare to docs/benchmarks.txt and the system assessment. Keep both system generations and the original backup. The manual checks are important for real hardware; the verifier cannot establish actual audio output or graphical responsiveness on its own.
