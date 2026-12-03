#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
rm -f -- port
"${OCR_PYTHON_BIN:-python3}" -B -u bridge.py &
bridge_pid=$!
trap 'kill "$bridge_pid" 2>/dev/null || true; wait "$bridge_pid" 2>/dev/null || true' EXIT
for i in {1..100}; do
  if [ -s port ]; then
    break
  fi
  if ! kill -0 "$bridge_pid" 2>/dev/null; then
    wait "$bridge_pid"
    exit 1
  fi
  sleep 0.05
done
test -s port || { echo "The OCR bridge did not start" >&2; exit 1; }
"${OCR_GODOT_BIN:-godot}" --headless --path . --max-fps 120 -- "$(cat port)"
