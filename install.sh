#!/usr/bin/env bash
# Idempotent Isaac Sim 4.5 + ADCS demo install for a clean Ubuntu RTX box
# (Vast / RunPod / Lambda / local). Does not open a GUI wizard.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

ISAAC_SIM_VERSION="${ISAAC_SIM_VERSION:-4.5.0}"
BSK_VERSION="${BSK_VERSION:-2.12.2}"
VENV="${ISAAC_VENV:-$ROOT/.venv-isaac}"
export OMNI_KIT_ACCEPT_EULA="${OMNI_KIT_ACCEPT_EULA:-YES}"
export NVIDIA_DRIVER_CAPABILITIES="${NVIDIA_DRIVER_CAPABILITIES:-all}"

log() { printf '\033[1;36m[install]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[install]\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m[install]\033[0m %s\n' "$*" >&2; exit 1; }

need_cmd() { command -v "$1" >/dev/null 2>&1 || die "comando não encontrado: $1"; }

log "ADCS CubeSat 2U — Isaac Sim ${ISAAC_SIM_VERSION} (Python 3.10)"
log "pasta: $ROOT"

if command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi -L || true
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader || true
else
  warn "nvidia-smi não encontrado. Isaac Sim precisa de GPU NVIDIA + driver."
  warn "O fallback numpy/WebGL (./run_fallback.sh) não precisa de GPU."
fi

if command -v ldd >/dev/null 2>&1; then
  glibc="$(ldd --version 2>&1 | head -n1 || true)"
  log "GLIBC: $glibc  (Isaac pip exige GLIBC ≥ 2.35 / Ubuntu 22.04+)"
fi

avail_gb="$(df -BG --output=avail "$ROOT" | tail -n1 | tr -dc 0-9)"
if [[ -n "${avail_gb}" && "${avail_gb}" -lt 35 ]]; then
  warn "disco livre ~${avail_gb} GB — Isaac Sim + cache quer ~40 GB. Continuando mesmo assim."
fi

PY=""
if [[ -x "${VENV}/bin/python" ]]; then
  PY="${VENV}/bin/python"
  log "reusando venv $VENV ($("$PY" -c 'import sys; print(sys.version.split()[0])'))"
else
  for cand in python3.10 python3; do
    if command -v "$cand" >/dev/null 2>&1; then
      ver="$("$cand" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
      if [[ "$ver" == "3.10" ]]; then
        PY="$cand"
        break
      fi
    fi
  done
  if [[ -z "$PY" ]]; then
    log "Python 3.10 não encontrado — tentando deadsnakes (Ubuntu)."
    if command -v apt-get >/dev/null 2>&1; then
      sudo apt-get update -y
      sudo apt-get install -y software-properties-common curl
      sudo add-apt-repository -y ppa:deadsnakes/ppa || true
      sudo apt-get install -y python3.10 python3.10-venv python3.10-dev
      PY=python3.10
    else
      die "instale Python 3.10 (Isaac Sim 4.x não roda em 3.11/3.12)."
    fi
  fi
  log "criando venv $VENV com $PY"
  "$PY" -m venv "$VENV"
  PY="${VENV}/bin/python"
fi

need_cmd "$PY"
"$PY" -m pip install --upgrade pip wheel setuptools
log "pip install isaacsim[all,extscache]==${ISAAC_SIM_VERSION}"
"$PY" -m pip install "isaacsim[all,extscache]==${ISAAC_SIM_VERSION}" --extra-index-url https://pypi.nvidia.com
log "dependências do demo (numpy/matplotlib/pillow)"
"$PY" -m pip install "numpy>=1.26,<2.3" "matplotlib>=3.8" "pillow>=10.0"

if "$PY" -m pip install "bsk==${BSK_VERSION}"; then
  log "Basilisk FSW (bsk==${BSK_VERSION}) OK — sunSafePoint + mrpFeedback + rwMotorTorque"
else
  warn "pip install bsk falhou (numpy/protobuf vs Isaac é o caso típico)."
  warn "O demo usa o PD in-repo (~80 linhas) automaticamente."
fi

# Sanity: isaacsim importable?
if "$PY" -c "import isaacsim; print('isaacsim', getattr(isaacsim, '__file__', 'ok'))"; then
  log "import isaacsim: OK"
else
  die "isaacsim não importa neste venv. Veja a seção 'Problemas comuns' no README."
fi

log "pronto. Próximo passo:"
log "  ./run_demo.sh"
log "sem DISPLAY (nuvem):  ./run_demo.sh --livestream"
log "sem GPU:              ./run_fallback.sh"
