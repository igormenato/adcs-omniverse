#!/usr/bin/env bash
# Idempotent Isaac Sim 4.5 + ADCS demo install for a clean Ubuntu RTX box
# (Vast / RunPod / Lambda / local). Does not open a GUI wizard.
#
# Two Pythons on purpose:
#   uv sync            → repo .venv  (fallback / tests / record; .python-version)
#   .venv-isaac + pip  → Isaac Sim 4.5's own CPython 3.10 (isaacsim is not a uv dep)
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

ensure_uv() {
  if command -v uv >/dev/null 2>&1; then
    return 0
  fi
  if [[ -x "${HOME}/.local/bin/uv" ]]; then
    export PATH="${HOME}/.local/bin:${PATH}"
    return 0
  fi
  log "instalando uv (https://astral.sh/uv)"
  need_cmd curl
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="${HOME}/.cargo/bin:${HOME}/.local/bin:${PATH}"
  command -v uv >/dev/null 2>&1 || die "uv não encontrado no PATH após a instalação"
}

log "ADCS CubeSat 2U — Isaac Sim ${ISAAC_SIM_VERSION} (Python 3.10 próprio) + uv (repo)"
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

ensure_uv
log "uv $(uv --version)"

PYVER="$(tr -d '[:space:]' < "$ROOT/.python-version")"
log "uv python install ${PYVER} (necessário se python-downloads=manual)"
uv python install "$PYVER"

log "uv sync — Python ${PYVER} (fallback, testes, record)"
if ! uv sync; then
  warn "uv sync com bsk falhou — tentando sem Basilisk (PD in-repo)."
  uv sync --no-install-package bsk
fi

# Isaac Sim 4.5: its own CPython 3.10. Do not reuse the uv project .venv.
if [[ -x "${VENV}/bin/python" ]]; then
  PY="${VENV}/bin/python"
  log "reusando Python do Isaac $VENV ($("$PY" -c 'import sys; print(sys.version.split()[0])'))"
else
  log "provisionando CPython 3.10 para Isaac em $VENV (uv python, pip seed)"
  if uv python install 3.10 && uv venv --python 3.10 --seed "$VENV"; then
    PY="${VENV}/bin/python"
  else
    warn "uv python 3.10 falhou — tentando python3.10 do sistema / deadsnakes."
    PY_SYS=""
    for cand in python3.10 python3; do
      if command -v "$cand" >/dev/null 2>&1; then
        ver="$("$cand" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
        if [[ "$ver" == "3.10" ]]; then
          PY_SYS="$cand"
          break
        fi
      fi
    done
    if [[ -z "$PY_SYS" ]]; then
      log "Python 3.10 não encontrado — tentando deadsnakes (Ubuntu)."
      if command -v apt-get >/dev/null 2>&1; then
        sudo apt-get update -y
        sudo apt-get install -y software-properties-common curl
        sudo add-apt-repository -y ppa:deadsnakes/ppa || true
        sudo apt-get install -y python3.10 python3.10-venv python3.10-dev
        PY_SYS=python3.10
      else
        die "instale Python 3.10 (Isaac Sim 4.x não roda em 3.11/3.12)."
      fi
    fi
    log "criando venv Isaac $VENV com $PY_SYS"
    "$PY_SYS" -m venv "$VENV"
    PY="${VENV}/bin/python"
  fi
fi

need_cmd "$PY"
isaac_ver="$("$PY" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if [[ "$isaac_ver" != "3.10" ]]; then
  die "Isaac Sim 4.5 precisa de Python 3.10 neste venv; achou $isaac_ver em $PY"
fi

"$PY" -m pip install --upgrade pip wheel setuptools
log "pip install isaacsim[all,extscache]==${ISAAC_SIM_VERSION}  (Python do Isaac, não uv)"
"$PY" -m pip install "isaacsim[all,extscache]==${ISAAC_SIM_VERSION}" --extra-index-url https://pypi.nvidia.com
log "numpy/matplotlib/pillow no Python do Isaac"
"$PY" -m pip install "numpy>=1.26,<2.3" "matplotlib>=3.8" "pillow>=10.0"

if "$PY" -m pip install "bsk==${BSK_VERSION}"; then
  log "Basilisk FSW (bsk==${BSK_VERSION}) OK no Python do Isaac — sunSafePoint + mrpFeedback + rwMotorTorque"
else
  warn "pip install bsk falhou no Python do Isaac (numpy/protobuf vs Isaac é o caso típico)."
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
log "professor (sem DISPLAY): ./run_demo.sh --livestream"
log "vídeo de aula (90 s):    ./run_demo.sh --record"
log "sem GPU:                 ./run_fallback.sh"
log "testes (uv):             uv run python tests/test_controller.py"
