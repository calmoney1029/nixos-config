#!/usr/bin/env bash
# Read-only baseline; --network adds requests to three public endpoints.
set -euo pipefail
date -Is
uname -r
free -h
swapon --show
for metric in cpu memory io; do
  printf '\n%s pressure\n' "$metric"
  cat "/proc/pressure/$metric"
done
for metric in scaling_governor energy_performance_preference; do
  path="/sys/devices/system/cpu/cpu0/cpufreq/$metric"
  [[ ! -r "$path" ]] || cat "$path"
done
for zone in /sys/class/thermal/thermal_zone*; do
  [[ -r "$zone/temp" ]] || continue
  printf '%s %s m°C\n' "$(cat "$zone/type")" "$(cat "$zone/temp")"
done
for drive in /sys/block/nvme*; do
  [[ -r "$drive/queue/scheduler" ]] || continue
  printf '%s scheduler: %s\n' "${drive##*/}" "$(cat "$drive/queue/scheduler")"
done
df -h / /boot
if command -v powerprofilesctl >/dev/null; then powerprofilesctl get || true; fi
if command -v zramctl >/dev/null; then zramctl || true; fi
if command -v nvidia-smi >/dev/null; then
  nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used,temperature.gpu,power.draw --format=csv || true
fi
if [[ "${1:-}" == "--network" ]]; then
  for site in github.com cache.nixos.org api.openai.com; do
    printf '%s ' "$site"
    curl -sS -o /dev/null --connect-timeout 5 --max-time 15 \
      -w 'dns=%{time_namelookup}s connect=%{time_connect}s TLS=%{time_appconnect}s total=%{time_total}s status=%{http_code}\n' \
      "https://$site/" || true
  done
fi
