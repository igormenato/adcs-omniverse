#!/usr/bin/env bash
# Numpy + WebGL fallback (no NVIDIA GPU / no Isaac). Opens the class HUD in a browser.
# Uses the uv project env (.python-version), not Isaac's .venv-isaac.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT/src:${PYTHONPATH:-}"
PORT="${PORT:-8060}"
HOST="${HOST:-127.0.0.1}"

if ! command -v uv >/dev/null 2>&1; then
  if [[ -x "${HOME}/.local/bin/uv" ]]; then
    export PATH="${HOME}/.local/bin:${PATH}"
  elif [[ -x "${HOME}/.cargo/bin/uv" ]]; then
    export PATH="${HOME}/.cargo/bin:${PATH}"
  else
    echo "[fallback] uv não encontrado. Rode ./install.sh" >&2
    echo "  ou: curl -LsSf https://astral.sh/uv/install.sh | sh" >&2
    exit 1
  fi
fi

PYVER="$(tr -d '[:space:]' < "$ROOT/.python-version")"
echo "[fallback] uv python install ${PYVER} (se downloads=manual)"
uv python install "$PYVER"

echo "[fallback] uv sync (repo Python; Isaac não entra aqui; bsk obrigatório)"
uv sync

echo "[fallback] FSW: Basilisk (bsk no uv.lock)"
echo "[fallback] http://${HOST}:${PORT}/"
echo "[fallback] aula: D S A · 1–3 T · C 7–0 câmera · Esc reset · M mais"
exec uv run python "$ROOT/fallback/serve.py" --host "$HOST" --port "$PORT" "$@"
