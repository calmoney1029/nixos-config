#!/usr/bin/env bash
set -euo pipefail
umask 077
state="${XDG_STATE_HOME:-$HOME/.local/state}/ai-usage"
mkdir -p "$state/daily"
snapshot="$state/daily/$(date +%F).json"
if [[ ! -e "$snapshot" ]]; then
    "$HOME/.local/bin/ai-usage" --snapshot "$snapshot" --json >/dev/null
fi
