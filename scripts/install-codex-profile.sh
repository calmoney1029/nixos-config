#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
codex_dir="${CODEX_HOME:-$HOME/.codex}"
mkdir -p "$codex_dir"
for name in AGENTS.md engineering.config.toml; do
  if [[ -e "$codex_dir/$name" || -L "$codex_dir/$name" ]]; then
    if cmp -s "codex/$name" "$codex_dir/$name"; then
      echo "Already installed: $name"
    else
      echo "Existing $name differs; review and merge manually." >&2
      exit 1
    fi
  fi
done
for name in AGENTS.md engineering.config.toml; do
  if [[ ! -e "$codex_dir/$name" ]]; then
    (umask 077; set -o noclobber; cat "codex/$name" > "$codex_dir/$name")
  fi
done
