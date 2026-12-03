#!/usr/bin/env bash
set -euo pipefail

skill_root="$(cd -- "$(dirname -- "$0")/.." && pwd)"
ocr_python="${OCR_PYTHON_BIN:-python3}"
ocr_godot="${OCR_GODOT_BIN:-godot}"
ocr_tesseract="${OCR_TESSERACT_BIN:-tesseract}"
results="${1:?Usage: run-ab.sh /absolute/path/to/new-results [repeat-count]}"
runs="${2:-3}"
if [[ "$results" != /* || ! "$runs" =~ ^[1-9][0-9]*$ ]]; then
  echo "Provide an absolute results path and a positive repeat count." >&2
  exit 2
fi
for binary in "$ocr_python" "$ocr_godot" "$ocr_tesseract" timeout; do
  command -v "$binary" >/dev/null || { echo "Missing dependency: $binary" >&2; exit 2; }
done
PYTHONPATH="$skill_root/assets/harness${PYTHONPATH:+:$PYTHONPATH}" "$ocr_python" -B - <<'PY'
from pathlib import Path
from bridge import PATHS

missing = [f"{key}: {path}" for key, path in PATHS.items()
           if not Path(path).is_absolute() or not Path(path).is_file()]
if missing:
    raise SystemExit("Reference PDFs require existing absolute paths:\n" + "\n".join(missing))
PY
mkdir -p -- "$results"
if compgen -G "$results/tile-*.log" >/dev/null; then
  echo "The results path already contains benchmark logs. Use a fresh directory." >&2
  exit 2
fi
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
cp -R -- "$skill_root/assets/harness/." "$scratch/"
for mode in 0 1; do
  for ((run = 1; run <= runs; run++)); do
    printf '\nTILE_GATE=%s RUN=%s\n' "$mode" "$run"
    DOCUMENT_OCR_TILE_GATE="$mode" timeout 25 bash "$scratch/run.sh" 2>&1 \
      | tee "$results/tile-$mode-$run.log"
  done
done
"$ocr_python" -B "$skill_root/scripts/compare-logs.py" "$results" "$runs"
