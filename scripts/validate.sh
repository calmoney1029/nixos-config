#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
target="${1:-nixos}"
case "$target" in nixos|nixos-nvidia) ;; *) exit 2 ;; esac
flake="path:$PWD"
nix --extra-experimental-features 'nix-command flakes' flake check "$flake" --no-build --no-update-lock-file
nix --extra-experimental-features 'nix-command flakes' build "$flake#nixosConfigurations.$target.config.system.build.toplevel" --no-update-lock-file --max-jobs 2 --cores 4
nix --extra-experimental-features 'nix-command flakes' store diff-closures /run/current-system ./result
