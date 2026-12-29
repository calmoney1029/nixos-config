# Workstation improvements inspired by your NixOS config

Hey @cragone,

Thanks for sharing your [NixOS configuration](https://github.com/cragone/nixos-config). I used it as the foundation for my Acer Nitro laptop and adapted it into an engineering workstation focused on getting more work done with the hardware and AI tools I already have.

## The biggest improvements

- **Multi-AI orchestration.** Codex manages tasks, makes critical decisions and independently verifies results. Google Antigravity handles substantial engineering work in isolated Git worktrees, while Ollama handles smaller tasks locally. I've automated task routing, quota checks, background execution, completion notifications and daily usage tracking.
- **AI context and token efficiency.** Targeted code searches, compact project memory, reusable skills and concise test output reduce unnecessary context. In one controlled retrieval trial, cumulative input tokens fell by 28% and agent runtime fell by 27%.
- **GPU-accelerated local AI.** I got Ollama running on the GTX 1650 through Vulkan. Initial trials measured 22.6 tokens per second on the GPU compared with 12.0 on the CPU. This makes delegating small tasks locally more practical.
- **Reproducible engineering environments.** Pinned Nix development shells cover embedded systems, FPGA development, circuit simulation, CAD, scientific computing, trading and systems programming. Each project can use the tools it needs with reproducible dependencies.
- **Faster development and data processing.** Compiler caching, incremental builds, the Mold linker and DuckDB help speed up repetitive work. On a controlled synthetic dataset, DuckDB scanned CSV data 6.7 times faster than Python's CSV reader, and DuckDB scanning Parquet was 31.8 times faster than that same baseline.
- **Desktop productivity.** Hyprland, Kitty and tmux make it easy to switch between projects and keep coding sessions running. I've added keyboard shortcuts, browser automation, screen OCR, and live CPU, memory, temperature and power monitoring.
- **Reliable system changes.** Automated configuration evaluation, builds, closure comparisons and smoke checks help catch problems before activation. The configuration is pinned, and previous bootable generations provide a recovery path.

The benchmark figures come from individual controlled trials on my laptop. Results will vary with the workload and hardware.

## Where to look

- [AI delegation, quota management and measurements](docs/ai-delegation.md)
- [Codex workflow and engineering tools](docs/codex-optimization.md)
- [Workstation performance and GPU measurements](docs/workstation-phase4.md)
- [Data-processing and build benchmarks](docs/workstation-phase3.md)
- [Desktop setup and shortcuts](docs/hyprland.md)
- [Main workstation README](README.md)

The overall goal was to spend less time waiting on tools or managing AI usage and more time getting actual engineering work done. I thought some of these additions might be useful for your own setup.

Thanks for giving me a solid foundation to build on!

Calvin
