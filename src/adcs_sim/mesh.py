"""Drop-in flight-model mesh: assets/cubesat.{usd,usda,usdc,gltf,glb,obj,fbx}."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

# Visual 2U envelope (metres). Long axis is body +Z.
TARGET_2U_M = np.array([0.10, 0.10, 0.20], dtype=float)
TARGET_LONG_M = 0.20

MESH_PRIORITY = (".usd", ".usda", ".usdc", ".gltf", ".glb", ".obj", ".fbx")
WEB_FORMATS = {".gltf", ".glb", ".obj", ".fbx"}
ISAAC_NATIVE = {".usd", ".usda", ".usdc"}


def assets_dir(repo_root: Path | None = None) -> Path:
    if repo_root is None:
        repo_root = Path(__file__).resolve().parents[2]
    return repo_root / "assets"


def find_cubesat_mesh(repo_root: Path | None = None) -> Path | None:
    """First existing assets/cubesat.* in USD → glTF → OBJ → FBX order."""
    folder = assets_dir(repo_root)
    found: dict[str, Path] = {}
    if folder.is_dir():
        for p in folder.iterdir():
            if p.is_file() and p.stem.lower() == "cubesat":
                found[p.suffix.lower()] = p
    for ext in MESH_PRIORITY:
        if ext in found:
            return found[ext]
    return None


def unit_scale_from_longest(longest: float) -> float:
    """Guess CAD units from the AABB longest side, then convert to metres.

    - ≤ 2     → already metres (a 2U is ~0.2 m)
    - 5–40    → centimetres (10×10×20)
    - > 40    → millimetres (100×100×200)
    """
    L = float(abs(longest))
    if L <= 2.0:
        return 1.0
    if L <= 40.0:
        return 0.01
    return 0.001


def scale_to_2u(bbox_min, bbox_max) -> float:
    """Metres-per-mesh-unit so the longest edge becomes ~20 cm.

    Always applies the mm/cm heuristic. Only *downscales* to the 2U envelope
    if the model is still huge after unit conversion (do not inflate a 1U).
    """
    size = np.asarray(bbox_max, dtype=float) - np.asarray(bbox_min, dtype=float)
    longest = float(np.max(np.abs(size)))
    if longest < 1e-12:
        return 1.0
    scale = unit_scale_from_longest(longest)
    longest_m = longest * scale
    if longest_m > TARGET_LONG_M * 1.35:
        scale *= TARGET_LONG_M / longest_m
    return float(scale)


def center_offset(bbox_min, bbox_max) -> np.ndarray:
    return 0.5 * (np.asarray(bbox_min, dtype=float) + np.asarray(bbox_max, dtype=float))


@dataclass
class MeshInfo:
    path: Path
    suffix: str
    web_ok: bool
    isaac_native: bool

    @property
    def url(self) -> str:
        return f"/assets/{self.path.name}"


def mesh_info(repo_root: Path | None = None) -> MeshInfo | None:
    path = find_cubesat_mesh(repo_root)
    if path is None:
        return None
    suf = path.suffix.lower()
    return MeshInfo(
        path=path,
        suffix=suf,
        web_ok=suf in WEB_FORMATS,
        isaac_native=suf in ISAAC_NATIVE,
    )
