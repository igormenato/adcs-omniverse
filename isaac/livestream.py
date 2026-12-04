"""Isaac Sim livestream for a professor laptop (no GPU on the client).

Kit livestream extensions must be on sys.argv *before* SimulationApp starts.
Isaac 4.5 uses omni.services.livestream.nvcf / kit livestream.webrtc; later
builds use omni.kit.livestream.app. We set both carb trees.
"""

from __future__ import annotations

import os
import socket
import sys

SIGNAL_PORT = 49100
STREAM_PORT = 47998
CLIENT_DOCS = (
    "https://docs.isaacsim.omniverse.nvidia.com/latest/installation/manual_livestream_clients.html"
)


def local_ip() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except Exception:
        return "127.0.0.1"


def public_ip(cli_value: str | None = None) -> str | None:
    raw = (
        cli_value or os.environ.get("PUBLIC_IP") or os.environ.get("OMNI_LIVESTREAM_IP") or ""
    ).strip()
    return raw or None


def prepare_kit_argv(*, public: str | None = None) -> None:
    """Inject livestream Kit flags before `SimulationApp` is constructed."""
    extra = [
        f"--/app/livestream/port={SIGNAL_PORT}",
        f"--/exts/omni.kit.livestream.app/primaryStream/signalPort={SIGNAL_PORT}",
        f"--/exts/omni.kit.livestream.app/primaryStream/streamPort={STREAM_PORT}",
    ]
    if public:
        extra = [
            f"--/app/livestream/publicEndpointAddress={public}",
            f"--/exts/omni.kit.livestream.app/primaryStream/publicIp={public}",
            *extra,
        ]
    sys.argv += extra


def enable_extensions() -> str | None:
    """Turn on the first livestream extension that this Isaac build has."""
    names = (
        "omni.services.livestream.nvcf",
        "omni.kit.livestream.app",
        "omni.kit.livestream.webrtc",
        "omni.kit.livestream.native",
        "isaacsim.streaming",
    )
    enable_fns = []
    try:
        from isaacsim.core.utils.extensions import enable_extension

        enable_fns.append(enable_extension)
    except Exception:
        pass
    try:
        from omni.isaac.core.utils.extensions import enable_extension as enable_old

        enable_fns.append(enable_old)
    except Exception:
        pass
    for name in names:
        for enable in enable_fns:
            try:
                enable(name)
                print(f"[adcs] livestream extension: {name}")
                return name
            except Exception:
                continue
    return None


def print_professor_help(*, public: str | None = None) -> None:
    host = public or local_ip()
    print("[adcs] Livestream para o professor (WebRTC, headless)")
    print(f"[adcs]   Host: {host}")
    print(f"[adcs]   Sinal TCP {SIGNAL_PORT}  ·  stream UDP {STREAM_PORT}")
    print("[adcs]   Cliente: Isaac Sim WebRTC Streaming Client")
    print(f"[adcs]   {CLIENT_DOCS}")
    print("[adcs]   GPU com NVENC (não A100). Uma sessão por instância.")
    if public:
        print("[adcs]   Nuvem: abra TCP 49100 e UDP 47998 só para o IP do professor.")
    else:
        print("[adcs]   Nuvem / IP público: PUBLIC_IP=<ip> ./run_demo.sh --livestream")
