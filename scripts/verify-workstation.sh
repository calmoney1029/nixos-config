#!/usr/bin/env bash
# Run in the normal GNOME terminal after test activation or a persistent switch.
set -u
export LC_ALL=C
system_path=/run/current-system/sw/bin
failed=0

check() {
  if ! "$@"; then
    printf 'FAILED: %s\n' "$*" >&2
    failed=1
  fi
}

printf 'Running system %s\n' "$(readlink -f /run/current-system)"
for service in display-manager.service NetworkManager.service fstrim.timer; do
  check systemctl is-active "$service"
done
for service in pipewire.service wireplumber.service; do
  check systemctl --user is-active "$service"
done
case "${XDG_CURRENT_DESKTOP:-}" in
  *GNOME*|*gnome*) printf 'Desktop %s (%s)\n' "$XDG_CURRENT_DESKTOP" "${XDG_SESSION_TYPE:-unknown}" ;;
  *) printf 'Run from a GNOME terminal to verify the desktop session.\n' >&2; failed=1 ;;
esac

if net=$(nmcli -t -f DEVICE,TYPE,STATE device status); then
  printf '%s\n' "$net"
  check grep -Eq '^[^:]+:wifi:connected$' <<<"$net"
else
  failed=1
fi

for slot in 0000:00:02.0 0000:01:00.0; do
  driver=$(readlink "/sys/bus/pci/devices/$slot/driver") || driver=unbound
  printf 'GPU %s driver %s\n' "$slot" "${driver##*/}"
  case "$slot:${driver##*/}" in
    0000:00:02.0:i915|0000:01:00.0:nouveau) ;;
    *) failed=1; printf 'Unexpected baseline graphics driver.\n' >&2 ;;
  esac
done

if swap=$(swapon --show=NAME --noheadings --raw); then
  check grep -Eq '^/dev/zram[0-9]+$' <<<"$swap"
else
  failed=1
fi

for tool in git gh kitty tmux rg fd fzf jq bat micro nvim codium wl-copy \
  python3 uv gcc cmake make nixfmt nil shellcheck hyperfine direnv \
  curl wget unzip tree htop lspci lsusb sensors nvme iostat dig \
  rtk ast-grep ctags codex-engineering codex-efficient codex-restricted codex-run codex-install-plugins \
  zoxide starship atuin yazi btop delta difft just watchexec tokei \
  nixd ty pdftotext pdfgrep xdg-terminal-exec; do
  if [[ ! -x "$system_path/$tool" ]]; then
    printf 'Missing installed tool: %s\n' "$tool" >&2
    failed=1
  fi
done

check "$system_path/git" --version
check "$system_path/rtk" --version
check "$system_path/ast-grep" --version
check "$system_path/ctags" --version
check "$system_path/python3" --version
check "$system_path/gcc" --version
check codex --version
check test "$(xdg-terminal-exec --print-id)" = kitty.desktop
check test -r /etc/xdg/kitty/kitty.conf
check test -r /etc/tmux.conf
status=0
"$system_path/codex-run" bash -c 'exit 37' || status=$?
check test "$status" -eq 37

if [[ "${1:-}" == --with-codex-profile ]]; then
  codex_dir="${CODEX_HOME:-$HOME/.codex}"
  skills_dir="${CODEX_SKILLS_DIR:-$HOME/.agents/skills}"
  for file in AGENTS.md engineering.config.toml efficient.config.toml; do
    check test -r "$codex_dir/$file"
  done
  for name in repo-retrieval engineering-verification long-running-builds code-intelligence; do
    check test -r "$skills_dir/$name/SKILL.md"
  done
  for profile in engineering efficient; do
    check codex --profile "$profile" debug prompt-input 'Profile validation' >/dev/null
  done
  check codex login status
fi

if [[ $failed -eq 0 ]]; then
  printf 'Host smoke checks passed. Verify Wi-Fi browsing, audio, suspend/resume, and external displays in GNOME.\n'
fi
exit "$failed"
