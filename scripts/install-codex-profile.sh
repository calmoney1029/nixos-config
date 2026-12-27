#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
codex_dir="${CODEX_HOME:-$HOME/.codex}"
skills_dir="${CODEX_SKILLS_DIR:-$HOME/.agents/skills}"
mkdir -p "$codex_dir" "$skills_dir"
check_file() {
  local source=$1 destination=$2
  if [[ -e "$destination" || -L "$destination" ]]; then
    if cmp -s "$source" "$destination"; then
      echo "Already installed: $destination"
    else
      echo "Existing file differs; review and merge manually: $destination" >&2
      return 1
    fi
  fi
}
install_file() {
  local source=$1 destination=$2
  if [[ ! -e "$destination" ]]; then
    mkdir -p "$(dirname "$destination")"
    (umask 077; set -o noclobber; cat "$source" > "$destination")
  fi
}
for name in AGENTS.md engineering.config.toml efficient.config.toml; do
  check_file "codex/$name" "$codex_dir/$name"
done
for skill in codex/skills/*; do
  check_file "$skill/SKILL.md" "$skills_dir/${skill##*/}/SKILL.md"
done
for name in AGENTS.md engineering.config.toml efficient.config.toml; do
  install_file "codex/$name" "$codex_dir/$name"
done
for skill in codex/skills/*; do
  install_file "$skill/SKILL.md" "$skills_dir/${skill##*/}/SKILL.md"
done
