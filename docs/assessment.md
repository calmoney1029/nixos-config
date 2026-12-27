# System inspection and reference assessment

Inspected 2026-12-27. Current OS is NixOS 26.11 (Zokor), build 26.11.3765.6aa7b2cef3e5, Linux 6.18.71, Nix 2.35.6. Codex CLI 0.180.0 is installed in ~/.local/bin.

| Component | Acer workstation | Reference configurations |
|---|---|---|
| Platform | Acer Nitro AN517-51, i5-9300H, 4 cores/8 threads, AVX2, 0.8–4.1 GHz | Multiple Intel desktop/laptop hosts and AMD WRX host, exact models and RAM absent from inspected hardware files |
| Memory | 15 GiB usable (16 GB class), 10 GiB available at inspection, no swap | Reference desktop/laptop declare a disk swap partition; WRX declares no swap |
| Graphics | Intel UHD-class 8086:3e9b via i915; NVIDIA 10de:1f91 via nouveau, GTX 1650 4 GB per user specification | WRX module targets two AMD GPUs, ROCm/Vulkan, multi-instance llama.cpp |
| Storage | KINGSTON RBUSNS8154P3512GJ1 476.9 GiB; ext4 root, 1 GiB EFI, ~434 GiB free | Separate host-specific UUIDs and partitions |
| Networking | Intel 8086:a370 Wi-Fi via iwlwifi, Realtek 10ec:8168 Ethernet via r8169; NetworkManager; Wi-Fi interface up, Ethernet down | NetworkManager plus MQTT, Cloudflare, VPN and SSH modules |
| Desktop | GNOME/GDM, PipeWire, Firefox | Hyprland/greetd, Stylix, Kitty, Waybar |
| Power | On AC, 100% battery, GPU runtime suspended; CPU package 79°C at sampled instant, PCH 49°C, wireless 43°C | Reference explicit idle/suspend helpers; server-focused GPU monitoring |

PCI IDs and driver links were read from sysfs because pciutils and nvidia-smi are absent. GPU VRAM capacity is user-provided, not independently measured. No NVIDIA proprietary driver is active, so CUDA runtime compatibility, GPU temperature, power draw and token throughput are unmeasured. Current NVMe scheduler is none. Keep the defaults.

## Reference architecture

Reference [repository](https://github.com/cragone/nixos-config), main branch, latest commit observed c7de647b7797a8502af9f9f5478e7fd754c212e6. Git and outbound DNS are unavailable in the shell, so cloning was attempted and failed. The GitHub connector retrieved the requested files directly; a partial reference snapshot is stored in /tmp/calmoney-nixos-reference. No reference scripts were executed.

| File | Findings and adopted approach |
|---|---|
| flake.nix and flake.lock | Multi-host composition, stable + unstable channels, Home Manager, Stylix, several custom inputs. Adopt modular composition and a single exact revision matching the installed OS. Avoid multiple package sets and unrelated custom inputs. |
| common.nix | CLI tools, Nix flakes, closure preview/diff, garbage collection helpers, account and host settings. Adopt CLI tools, preview and diff. Retain original system state version and rollback generations, avoid broad environment overrides and automatic cleanup. |
| modules/desktop.nix | Kitty, Zed, VSCodium, custom shell tools, language servers, Hyprland, several agents, cloud tools, open ports, passwordless limited sudo, Kitty remote-control socket. Adopt Kitty, VSCodium, Neovim and independent engineering shells. Keep GNOME, normal sudo and ordinary terminal behavior. |
| modules/work.nix | Slack, Wine, Ansible. Leave optional per project. |
| modules/dir.nix | Predictable user directories and changes ownership of /etc/nixos. Use user-owned Projects directory; retain system-config ownership. |
| modules/micro.nix | Micro syntax and linting. Include micro; avoid overwriting user editor bindings. |
| modules/claude-code-router.nix | Packages Claude Code Router. It routes Claude workflows; no need for the existing Codex login. |
| modules/antigravity-cli.nix | Fetches versioned binary archive with hash and autoPatchelf. Useful only for specific Google agent workflows; defer. |
| modules/wrx80-local-ai.nix | llama.cpp ROCm/Vulkan, on-demand servers, VRAM headroom, temperature/power monitoring, parallel and multi-GPU routing, HTTP endpoints, model downloads and auth. Adopt on-demand CPU/CUDA CLI and benchmark principles; omit daemon, proxy, firewall ports and unrelated services. |
| hardware-configuration-{laptop,desktop,wrx}.nix | Machine-specific filesystem UUIDs, Intel NPU/microcode or AMD microcode and KVM. Preserve Acer hardware file byte-for-byte. |
| scripts/mouseconnect.sh | Repairs a particular Bluetooth mouse by scanning/pairing/removing old bonds. No indication this is relevant to the Acer. |
| modules/cb-cli.nix | Versioned ClearBlade CLI, useful for specific work only. Defer. |

Reference agent alternatives include Claude Code (useful independent review if already subscribed), OpenCode (provider flexibility), Goose and Pi Coding Agent (alternative extensible workflows), and Antigravity (Google tooling). None has an established advantage for this user's existing Codex workflow at present. The reference uses remote model endpoints and optional tokens. No such credentials or endpoints were brought into this configuration.

## Prioritized implementation plan

1. Back up /etc/nixos files, record generation, preserve existing boot entry and current hardware.
2. Base flake using the installed 26.11 commit; global CLI and editor essentials; limited build concurrency, zram and periodic trim.
3. Lock flake, initialize/commit Git, build without activation, inspect closure difference and confirm user approval.
4. Apply baseline with nixos-rebuild test, check GNOME, Wi-Fi, sound, suspend, then switch only after successful checks and separate confirmation.
5. Install the isolated Codex profile and global AGENTS.md, retaining existing login/model settings. Use project instructions and dev shells.
6. Build engineering shells as needed, verify with project tests and fixture simulations.
7. Evaluate optional NVIDIA PRIME offload boot target and small local inference, after baseline stability. Test suspend/resume/external display and power behavior. Benchmark before making permanent.
8. Optional hardware access, rootless containers, editor extensions, language servers and Home Manager when projects justify them.

## Validation and limitations

- The original hardware file was compared byte-for-byte against /etc/nixos; the backup has SHA-256 checksums.
- The installed 26.11 channel evaluation succeeded for both base and optional NVIDIA configurations, with no failed assertions or warnings. The optional evaluated driver package version is 620.73.04.
- All development shell package lists evaluated, and scientific Python package names, versions and broken metadata were checked separately. The Codex profile installer passed a temporary-directory installation, idempotency and conflict-protection check. Actual derivation builds and launching applications require Nix daemon access.
- Nix daemon socket is unavailable inside this session. Flake lock and build attempts returned Operation not permitted. The flake input is an exact revision, but flake.lock still needs to be generated on the host.
- Git main was initialized locally with libgit2. Initial commit author is calmoney <calmoney@localhost> because no Git identity was supplied.
- The installed system has generation 1. No system activation, driver replacement, privilege change, network service or generation cleanup was performed.
- Baseline temperatures are a single sample only. No load test was conducted; compare temperatures and power at matched ambient temperature, AC mode and workload.

Sources: [reference repo](https://github.com/cragone/nixos-config), [NixOS NVIDIA PRIME](https://wiki.nixos.org/wiki/NVIDIA), [NVIDIA CUDA compute capability](https://developer.nvidia.com/cuda/gpus), [Codex prompting guide](https://developers.openai.com/cookbook/examples/codex/codex_prompting_guide).

The expanded Codex optimization scope is documented in [Codex-first optimization](codex-optimization.md), including measured retrieval and terminal-output reductions, scoped skills/profiles, compiler caches, browser automation, networking diagnostics, and thermal considerations. The base and optional NVIDIA toplevel derivation paths and every dev shell derivation path also evaluate using the installed channel. Actual realization is still blocked.
