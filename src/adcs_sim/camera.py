"""Shared camera presets for Isaac viewport and the WebGL fallback."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CameraPreset:
    id: str
    eye: tuple[float, float, float]
    target: tuple[float, float, float]
    label_pt: str
    label_en: str


# CubeSat at the origin; Earth is a backdrop ~20 m (visual) along −r.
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
