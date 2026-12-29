# Workstation optimization, phase four

December 27, 2026. The Acer Nitro is running Hyprland on the video-enabled NixOS generation. The user asked to continue software and desktop optimization, excluding thermal-paste replacement. All realization and browser experiments below used local resources.

## CPU, power and boot

At the beginning of the inspection, the system reported 1.3 GiB used of 15 GiB RAM, 0 of 3.9 GiB zram used, 7% root filesystem utilization, a configured 80% Intel P-state maximum and the balanced power profile. The NVIDIA device was runtime suspended. Current and booted generations matched. The package-throttle counter was 118; it is cumulative since boot, so it does not identify a particular workload. Battery full-charge capacity was 2,785,000 of 3,815,000 design units (~73%). The panel offered one 1920x1080 mode at 60.01 Hz.

Run the bounded CPU sweep with `scripts/benchmark-cpu.py 1 2 4 8`. It measures PBKDF2 operations per second, using 100,000 SHA-256 iterations per operation and four-second trials. The controller samples the Intel package thermal sensor every 100 ms and stops on a reading of at least 85 C. It rejects a starting reading of at least 80 C. The sampled temperature can exceed the cutoff between polls. No elevated access is used.

| Workers | Throughput | Start / peak | Elapsed |
|---|---:|---:|---:|
| 1 | 20.4 ops/s | 50 / 62 C | 4.01 s |
| 2 | 40.1 ops/s | 45 / 90 C | 0.35 s (aborted) |

The sweep stopped before four- and eight-worker trials, with exit 1 as expected. This short synthetic test does not establish sustained build capacity. Retain the current CPU cap and avoid increasing parallelism without further measurements. Full log: `/tmp/codex-run.FruQNjAB/output.log`. Changes to the root-owned P-state limit require separate approval. A later single-worker trial held power-saver via `powerprofilesctl launch`. With the same 80% cap, EPP changed from balance_performance to power, throughput was 19.2 ops/s and readings were 57 to 63 C in 4.05 s. Balanced and its original EPP returned automatically after the trial. Different starting temperatures and a single short sample prevent a meaningful thermal comparison. The power-profiles daemon exposes balanced, performance and power-saver profiles. The candidate adds a Waybar profile selector for existing daemon settings, so the user can choose a profile without editing configuration each time.

`systemd-analyze time` reported 16.570 seconds total, including 5.743 seconds in the loader. The candidate sets the systemd-boot timeout to two seconds. Previous generation entries remain selectable. Actual boot time needs measurement after reboot.

## Desktop shortcuts and power saving

| Shortcut | Action |
|---|---|
| Right Alt + C | Open or attach the Codex tmux session in Kitty |
| Right Alt + U | Open Btop system monitor |
| Right Alt + I | Recall the most recent expired notification |
| Ctrl + Alt + Shift + S | Select a screen region, OCR English text, copy it to the clipboard |

The original screenshot-to-image shortcut remains Ctrl + Alt + S. The new helper uses the already realized English-only Tesseract package. It exits on selection cancellation, copies recognized text only when nonempty and displays a short notification. Nothing is written to an image file. OCR results should be checked against the original. The five-second Waybar CPU, RAM and Intel package temperature modules provide measurements with minimal visual clutter. Temperature warning and critical colors begin at 75 and 85 C. Clicking a resource indicator opens Btop. The power-profile icon cycles the daemon's available profiles. The existing idle lock remains at five minutes; the display powers off after ten minutes and wakes on activity or resume. The Hyprland Lua API constructors used for display power management were checked against the running compositor.

## Browser and GPU

The existing Intel iHD driver initialized successfully through `vainfo --display drm --device /dev/dri/by-path/pci-0000:00:02.0-render` and exposed H.264, HEVC, and other decode profiles. In two separate headless Chrome trials with isolated agent-browser sessions and disabled background networking, MediaCapabilities reported both 1080p60 H.264 and VP9 supported and smooth, but `powerEfficient=false`. Enabling GPU and Wayland launch flags in the second headless trial did not change those results. The internal chrome://gpu page was not exposed by agent-browser. This is evidence for the headless test only; real desktop playback and hardware decoding need a separate playback measurement. No speculative browser flag or driver change was made. The NVIDIA GPU remains opt-in, and no model weights were downloaded.

## Validation and activation

- Pinned `nix --offline flake check path:$PWD --no-build --no-update-lock-file` passed, including optional NVIDIA evaluation and development shells (`/tmp/codex-run.ZlK4ZAGF/output.log`).
- `nix --offline build path:$PWD#nixosConfigurations.nixos.config.system.build.toplevel --no-update-lock-file --max-jobs 1 --cores 2 --out-link result-phase4` passed (`/tmp/codex-run.ymTl411l/output.log`). Candidate: `/nix/store/mpimvv8j3yw0lw92xbxp5pkb291p7nmz-nixos-system-nixos-26.11.20261227.6aa7b2c`.
- The closure increased from approximately 9.3 to 9.4 GiB, with the English OCR package, data, Leptonica, and screenshot helper accounting for the listed additions. No network fetch was needed.
- Hyprland config verification, Waybar JSON parsing, built OCR helper Bash syntax, unchanged hardware file comparison, and `git diff --check` passed.
- A temporary non-exclusive overlay Waybar using the candidate modules and CSS ran for four seconds without warnings or errors, configured at 1920x30 and timed out as intended (exit 124).
- User explicitly approved boot-only registration. `pkexec /run/current-system/sw/bin/nixos-rebuild boot --store-path "$(readlink -f result-phase4)"` completed with exit 0. The system profile resolves to the candidate and the running generation remains the previous video-enabled generation. For boot-only activation, register the verified `result-phase4` closure and reboot when convenient. Verify both existing and new keybindings, idle locking and wake, Waybar display, OCR against a non-sensitive fixture, and boot time. Keep the previous generation for rollback.

The existing `codex-task`, `codex-usage`, `codex-pdf`, project skills, incremental builds, DuckDB, and compiler caches already cover earlier Codex and data workflow recommendations. Project-specific optimization should be driven by a representative retrospective simulation or local build. No live trading, research result changes, or additional quota-consuming Codex calls were made.

## Whole-workstation reassessment, 2026-12-28

Read-only audit after AI delegation rollout. No system activation, package upgrade, filesystem tuning, permission elevation or disk cleanup was performed.

| Area | Observed state | Assessment |
| --- | --- | --- |
| Root filesystem | ext4, `rw,relatime`; 35 GiB used, 409 GiB available, 8% used, 3% inodes used | Healthy capacity; retain current filesystem and mount policy absent a measured workload reason to change |
| SSD | Kingston 477 GiB NVMe, discard supported, `none` scheduler, weekly TRIM succeeded (433.4 GiB root discard reported, 33.4 s) | Three one-second idle-ish I/O samples 0–0.3% device utilization; no storage bottleneck evident. NVMe SMART read denied without elevation. |
| RAM/swap | 15 GiB RAM, 12 GiB available, 3.9 GiB zstd zram with zero swap used, swappiness 60 | No memory pressure observed; leave settings alone initially |
| CPU and cooling | Balanced mode, Intel P-state max 80%, package throttle counter 1056 since boot, unchanged over the inspection, temperatures 46–58 C | Previous two-worker synthetic trial reached 90 C; cooling/sustained workload performance remains the leading hardware constraint. Avoid increased turbo or build concurrency until measured. |
| GPU | GTX 1650 Mobile nouveau, runtime PM auto and suspended in later idle sample, Mesa `nouveau_icd` present | Investigate pinned `ollama-vulkan` in an isolated user-level trial before considering NVIDIA driver/CUDA boot configuration. ICD presence alone does not establish successful compute or performance. |
| Desktop and background usage | Chrome 20 processes, ~1,726 MiB proportional RSS; Codex ~485 MiB; Hyprland ~94 MiB; Ollama idle ~34 MiB; no failed system/user units | Browser is largest measured user process group, but available memory is ample. Consider Chrome inactive-tab memory saving only if real memory pressure appears. |
| Boot | 14.475 s reported including firmware, graphical target 4.251 s into userspace | Boot is already fast; running system and system profile point to different store generations. Review the pending generation before next reboot. Full profile listing denied by permissions. |
| Developer tooling | Nix one build job/four cores, automatic store optimization, pinned shells with compiler caches and bounded tooling | Retain existing incremental builds and caches. No cleanup required at current capacity. |

Antigravity CLI is pinned at 1.5.13. Google's 1.5.31 release notes describe fixes for long-running background task output rewriting and newer release notes describe reduced local database write amplification. This is worth an isolated user-profile update candidate (with a pinned version, verified package hash, retained rollback, sandbox/runtime rules, structured output and quota tests), subject to download approval. This audit did not measure the older client's isolated SSD write amplification under a long task. Current local Antigravity state was about 14 MiB; Codex 1.2 GiB, Ollama model data 1.8 GiB. Total NVMe writes since boot were about 5 GiB across all processes. The short pidstat sample showed approximately 161 KiB/s Codex writes and 170 KiB/s Chrome writes, with no attributed Antigravity writes while idle. Avoid deleting Codex history because detached wake-ups depend on persisted sessions.

Recommended order: (1) isolated Antigravity update to incorporate upstream write-efficiency fixes, then live compatibility smoke tests; (2) evaluate the pinned `ollama-vulkan` package and a bounded GPU/CPU identical-model comparison after approved downloads, measuring tokens/s, package/GPU temperature and memory, with a rollback CPU worker; (3) collect NVMe SMART health with explicit approval for the read-only elevated command; (4) measure thermal behavior during a normal representative build or AI task and tune only if the throttle counter increases. Retain ext4, weekly TRIM, current zram and build limits. No evidence supports a destructive reformat, an aggressive `noatime` change or more frequent garbage collection.

Reference: [Google Antigravity CLI release notes](https://antigravity.google/docs/changelog/?tab=cli).

## Recovery after unexpected shutdown, 2026-12-28

The previous session was interrupted after building the updated Antigravity package and enabling the Vulkan worker. The system has rebooted successfully into the registered generation (running and system profiles match). The optimization scope excludes CPU tuning.

- SSD SMART report recovered from `/tmp/workstation-nvme-smart.PRdqyL4o`: critical warning 0, available spare 100% (threshold 10%), percentage used 8%, media errors 0, temperature 29 C, 12,752 power-on hours, 56 unsafe shutdowns and 6,589 error-log entries. The cumulative error-log count alone does not identify failed media. The filesystem and TRIM configuration were retained. No further elevated read was performed.
- GPU trial recovered from `/tmp/ollama-vulkan-bench-z3vc7iq0/report.json`: CPU 12.04 tokens/s, 2.31 s model load; NVK Vulkan 22.60 tokens/s, 7.66 s model load. End-of-trial package temperatures were 85 and 54 C respectively. Output lengths differed (50 and 56 tokens), so these are indicative samples. The Vulkan user service started on reboot, discovered the GTX 1650 and served the existing `qwen2.5-coder:3b` model. Two fresh requests generated 18 tokens each at 32.65 and 33.82 tokens/s, taking 6.37 and approximately 0 s to load. The resident model reported 2,163,558,317 bytes, all in VRAM. The CPU comparison used a different prompt. The CPU worker remains available via the previous profile and the service's base unit; the Vulkan drop-in is `systemd/user/ollama-local.service.d/50-vulkan.conf`.
- Antigravity 1.6.5 was already built and verified with its pinned package hash. Resumed using `nix --offline profile upgrade antigravity-cli --no-update-lock-file`, exit 0. The installed CLI reports 1.6.5. User profile generation 2 retains 1.5.13; generation 3 contains 1.6.5. The existing Nix sandbox read rules passed their check. The package upgrade required no network fetch or system activation during recovery.
- Development cache: pinned ccache 4.14.3 compiled a temporary C fixture twice with identical object bytes, one miss and one direct hit, approximately 0.367 s and 0.011 s respectively. Its default cap is 5 GiB. The cache test used isolated temporary storage. Existing systems and embedded shells already provide ccache; the systems shell also provides sccache. There is no representative native C/C++ or Rust build in the current TradingBot workload, so automatic global compiler wrapping and extra cache services are deferred. TradingBot's copied environment has Windows layout (`Scripts` and `Lib`); native Python dependency installation is a separate project task. Its existing requirements files and research data were preserved.
- Offline flake evaluation passed with `nix --offline flake check path:/home/calmoney/Projects/codex-workstation --no-build --no-update-lock-file` (log `/tmp/workstation-resume-flake.log`).
- User approved the online Antigravity compatibility check. `ai-task antigravity --cloud --tier bounded` in an empty temporary directory returned status complete and the exact requested `CLOUD_OK` response with Helium Medium; the existing quota preflight observed two windows with zero model tokens. The saved result is plain text at `/tmp/agy-resume-check.M6pL5t/result.json` despite its filename. An initial JSON read of that result failed, then the plain-text comparison passed. This confirms basic authentication, quota reporting and worker dispatch on 1.6.5. No additional cloud request was needed. Actual long-task disk-write reduction remains unmeasured.
