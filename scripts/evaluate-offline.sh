#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
nix-instantiate --parse flake.nix >/dev/null
while IFS= read -r -d '' file; do
  nix-instantiate --parse "$file" >/dev/null
done < <(find modules host shells -name '*.nix' -print0)
nix-instantiate --eval --strict -E '
  let
    source = /nix/var/nix/profiles/per-user/root/channels/nixos;
    pkgs = import source { config.allowUnfree = true; config.cudaCapabilities = [ "7.5" ]; };
    modules = [
      ./host/configuration.nix ./modules/desktop.nix ./modules/hyprland.nix ./modules/terminal.nix ./modules/development.nix
      ./modules/engineering.nix ./modules/ai.nix ./modules/performance.nix
    ];
    host = extra: (import (source + "/nixos/lib/eval-config.nix") {
      system = "x86_64-linux"; modules = modules ++ extra;
    }).config;
    check = c: {
      stateVersion = c.system.stateVersion;
      gnome = c.services.desktopManager.gnome.enable;
      hyprland = c.programs.hyprland.enable;
      networkManager = c.networking.networkmanager.enable;
      failedAssertions = map (a: a.message) (builtins.filter (a: !a.assertion) c.assertions);
      warnings = c.warnings;
      packageCount = builtins.length (map (p: p.name) c.environment.systemPackages);
    };
  in {
    release = pkgs.lib.version;
    pythonPackages = builtins.map (name: { inherit name; version = pkgs.python3Packages.${name}.version; broken = pkgs.python3Packages.${name}.meta.broken or false; }) [ "numpy" "scipy" "sympy" "pandas" "matplotlib" "pytest" "scikit-learn" "statsmodels" "yfinance" "trimesh" "pyserial" "backtesting" ];
    base = check (host []);
    nvidia = check (host [ ./modules/nvidia-optional.nix ]);
    driver = (host [ ./modules/nvidia-optional.nix ]).hardware.nvidia.package.version;
    shells = builtins.mapAttrs (_: shell: map (p: p.name) shell.nativeBuildInputs) (import ./shells { inherit pkgs; });
  }'
