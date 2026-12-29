#!/usr/bin/env bash
# Select effort from task complexity. The existing configured model remains the default.
set -euo pipefail
case "${1:-}" in
  routine) effort=low; selected_model=${CODEX_ROUTINE_MODEL:-} ;;
  standard) effort=medium; selected_model=${CODEX_STANDARD_MODEL:-} ;;
  complex) effort=high; selected_model=${CODEX_COMPLEX_MODEL:-} ;;
  *) printf 'Usage: codex-task {routine|standard|complex} [Codex options] [prompt]\n' >&2; exit 2 ;;
esac
shift
model_args=()
if [[ -n $selected_model ]]; then
  model_args=(--model "$selected_model")
fi
exec codex "${model_args[@]}" -c "model_reasoning_effort=\"$effort\"" "$@"
