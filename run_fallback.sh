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

echo "[fallback] uv sync (repo Python; Isaac não entra aqui)"
if ! uv sync; then
  echo "[fallback] uv sync com bsk falhou — tentando sem Basilisk (PD in-repo)" >&2
  uv sync --no-install-package bsk
fi

echo "[fallback] FSW: tenta Basilisk (bsk no uv.lock), senão PD in-repo"
echo "[fallback] http://${HOST}:${PORT}/"
echo "[fallback] teclas: D S H R N A modos · arraste órbita · Shift-arraste / 1–6 T torque · E eclipse · L aula · I ruído · C 7–0 câmera · P pausa"
exec uv run python "$ROOT/fallback/serve.py" --host "$HOST" --port "$PORT" "$@"
