---
name: engineering-verification
description: Validate work involving embedded systems, FPGA/HDL, numerical simulations, CAD geometry or algorithmic trading models and their reproducibility.
---
Use the appropriate pinned dev shell and project test command. Record input, version, result and uncertainty. Select only relevant checks:
- Embedded: target board, toolchain, pinout and clock. Compile first; only flash with explicit authorization.
- HDL: simulate against assertions/reference signals before synthesis; record target and tool constraints.
- Numerical: units, tolerances, seeds, reference solution, convergence and edge cases.
- CAD: dimensions, units, mesh watertightness and export checks.
- Trading: chronological splits, leakage checks, costs/slippage, risk limits and paper-only results.
Run focused then broader checks. Include exact commands and failed tests. Preserve artifacts and reproducible inputs without committing secrets or large generated files.
