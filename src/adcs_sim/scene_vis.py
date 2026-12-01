"""Viewport-only Sun / Earth scale.

Keep numbers in sync with `fallback/web/app.js` (SUN_D, SUN_R, EARTH_R, EARTH_D).
Eclipse geometry lives in `adcs_sim.environment` (CSS + lighting).
"""

from __future__ import annotations

import numpy as np

from adcs_sim.environment import eclipse_fraction
from adcs_sim.math_so3 import normalize

# CubeSat stays true-scale at the origin. Earth angular size ≈ LEO 500 km.
EARTH_RADIUS_VIS = 16.0
EARTH_DISTANCE_VIS = 20.5

# Cinematic disk (~3°) so a classroom projector can see it. Real solar angular
# diameter is 0.53° — a pinprick at this chase distance.
SUN_DISTANCE_VIS = 42.0
SUN_RADIUS_VIS = 1.35

__all__ = [
    "EARTH_DISTANCE_VIS",
    "EARTH_RADIUS_VIS",
    "SUN_DISTANCE_VIS",
    "SUN_RADIUS_VIS",
    "eclipse_fraction",
    "sun_visual_pos",
]


def sun_visual_pos(sun_eci: np.ndarray) -> np.ndarray:
    return normalize(np.asarray(sun_eci, dtype=float)) * SUN_DISTANCE_VIS
