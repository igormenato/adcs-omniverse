#!/usr/bin/env bash
# Launch the Isaac Sim ADCS viewport demo (happy path on a rented RTX box).
# Uses Isaac's own Python in .venv-isaac (pip isaacsim). Not `uv run`.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
VENV="${ISAAC_VENV:-$ROOT/.venv-isaac}"
export OMNI_KIT_ACCEPT_EULA="${OMNI_KIT_ACCEPT_EULA:-YES}"
export NVIDIA_DRIVER_CAPABILITIES="${NVIDIA_DRIVER_CAPABILITIES:-all}"
export PYTHONPATH="$ROOT/src:$ROOT:${PYTHONPATH:-}"

if [[ ! -x "$VENV/bin/python" ]]; then
  echo "[run_demo] venv Isaac não encontrado. Rode: ./install.sh" >&2
  exit 1
fi

if command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi -L || true
fi

if [[ -z "${DISPLAY:-}" && "$*" != *"--livestream"* && "$*" != *"--headless"* && "$*" != *"--record"* ]]; then
  echo "[run_demo] DISPLAY vazio — para o professor use:" >&2
  echo "    ./run_demo.sh --livestream              # WebRTC no laptop (TCP 49100 / UDP 47998)" >&2
  echo "    PUBLIC_IP=<ip> ./run_demo.sh --livestream" >&2
  echo "    ./run_demo.sh --record                  # vídeo 90 s em output/adcs_class.mp4" >&2
  echo "  ou suba um desktop/VNC e exporte DISPLAY=:1" >&2
fi

# EGL vendor: prefer NVIDIA if the ICD exists (cloud images sometimes default to Mesa).
if [[ -f /usr/share/glvnd/egl_vendor.d/10_nvidia.json ]]; then
  export __EGL_VENDOR_LIBRARY_FILENAMES="${__EGL_VENDOR_LIBRARY_FILENAMES:-/usr/share/glvnd/egl_vendor.d/10_nvidia.json}"
fi

echo "[run_demo] aula: D S A · 1–3 T · C 7–0 câmera · Esc reset · M mais"
echo "[run_demo] professor: ./run_demo.sh --livestream   ou   ./run_demo.sh --record"
echo "[run_demo] sequência auto: ~30 s detumble → apontamento solar (A retoma)"
exec "$VENV/bin/python" "$ROOT/isaac/run_adcs_demo.py" "$@"
