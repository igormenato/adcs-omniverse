"""Drop-in texture discovery: higher-resolution Earth replaces the default.

Earth candidates are checked in priority order; the shipped 2048px file is the
fallback so the no-GPU WebGL path stays light. Lens-flare PNGs are vendored in
the same folder (see ``ATTRIBUTION.txt``) so the HUD works offline.
"""

from __future__ import annotations

from pathlib import Path

EARTH_CANDIDATES = ("earth_atmos_4096.jpg", "earth_atmos_8192.jpg", "earth_atmos_2048.jpg")
FLARE_FILES = ("lensflare0.png", "lensflare2.png")


def textures_dir(repo_root: Path | None = None) -> Path:
    if repo_root is None:
        repo_root = Path(__file__).resolve().parents[2]
    return repo_root / "assets" / "textures"


def find_earth_texture(repo_root: Path | None = None) -> Path | None:
    """Highest-priority Earth texture present in the assets folder."""
    folder = textures_dir(repo_root)
    for name in EARTH_CANDIDATES:
        candidate = folder / name
        if candidate.is_file():
            return candidate
    return None


def find_flare_texture(name: str, repo_root: Path | None = None) -> Path | None:
    """Path to a vendored lens-flare PNG, if present."""
    if name not in FLARE_FILES:
        return None
    candidate = textures_dir(repo_root) / name
    return candidate if candidate.is_file() else None
