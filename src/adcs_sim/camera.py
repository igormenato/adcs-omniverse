"""Shared camera presets for Isaac viewport and the WebGL fallback."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from adcs_sim.math_so3 import normalize


@dataclass(frozen=True)
class CameraPreset:
    id: str
    eye: tuple[float, float, float]
    target: tuple[float, float, float]
    label_pt: str
    label_en: str


# CubeSat at the origin; Earth is a backdrop ~20 m (visual) along −r.
# The "sun" preset eye/target below is a fallback; live framing uses
# `sun_disk_frame(sun_eci)` so the visible disk stays in shot.
PRESETS: tuple[CameraPreset, ...] = (
    CameraPreset("chase", (1.15, 0.72, 0.55), (0.0, 0.0, 0.0), "Perseguição", "Chase"),
    CameraPreset("profile", (0.05, 1.55, 0.18), (0.0, 0.0, 0.0), "Perfil", "Profile"),
    CameraPreset("limb", (1.55, -2.15, 1.05), (0.0, -3.2, 0.0), "Limbo", "Limb"),
    CameraPreset("sun", (-1.40, 0.42, 0.48), (0.0, 0.0, 0.0), "Sol", "Sun"),
    CameraPreset("wide", (2.55, 1.85, 1.45), (0.0, 0.0, 0.0), "Aberta", "Wide"),
)

PRESET_IDS: tuple[str, ...] = tuple(p.id for p in PRESETS)
DEFAULT_PRESET = "chase"

# Keyboard 7–0 plus C to cycle (0 = wide).
PRESET_KEYS = {
    "7": "chase",
    "8": "profile",
    "9": "limb",
    "0": "wide",
}


def preset_by_id(preset_id: str) -> CameraPreset:
    for p in PRESETS:
        if p.id == preset_id:
            return p
    return PRESETS[0]


def next_preset(current: str) -> str:
    ids = list(PRESET_IDS)
    if current not in ids:
        return ids[0]
    return ids[(ids.index(current) + 1) % len(ids)]


def sun_disk_frame(
    sun_eci: np.ndarray,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Chase the CubeSat with the visible Sun disk in frame.

    Keep the offsets in sync with `sunDiskFrame` in `fallback/web/app.js`.
    """
    s = normalize(np.asarray(sun_eci, dtype=float).reshape(3))
    side = np.cross(s, np.array([0.0, 0.0, 1.0]))
    if float(np.linalg.norm(side)) < 0.05:
        side = np.cross(s, np.array([0.0, 1.0, 0.0]))
    side = normalize(side)
    up = normalize(np.cross(side, s))
    # Sit just behind the CubeSat, slightly off the sun axis, looking past it
    # at the disk so both stay in a 48° FOV.
    eye = -1.15 * s + 0.32 * side + 0.18 * up
    target = 2.5 * s
    return (float(eye[0]), float(eye[1]), float(eye[2])), (
        float(target[0]),
        float(target[1]),
        float(target[2]),
    )


def frame_for_preset(
    preset_id: str, sun_eci: np.ndarray | None = None
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    if preset_id == "sun" and sun_eci is not None:
        return sun_disk_frame(sun_eci)
    p = preset_by_id(preset_id)
    return p.eye, p.target
