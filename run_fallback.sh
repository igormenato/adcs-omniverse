#!/usr/bin/env bash
# Numpy + WebGL fallback (no NVIDIA GPU / no Isaac). Opens the class HUD in a browser.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT/src:${PYTHONPATH:-}"
PORT="${PORT:-8060}"
HOST="${HOST:-127.0.0.1}"

PY="${FALLBACK_PYTHON:-python3}"
if ! "$PY" -c "import numpy" >/dev/null 2>&1; then
  "$PY" -m pip install --user -r "$ROOT/requirements.txt"
fi

echo "[fallback] FSW: tenta Basilisk (pip install bsk), senão PD in-repo"
echo "[fallback] http://${HOST}:${PORT}/"
echo "[fallback] teclas 1–6 e T = distúrbio; o ADCS rejeita em malha fechada"
exec "$PY" "$ROOT/fallback/serve.py" --host "$HOST" --port "$PORT" "$@"
