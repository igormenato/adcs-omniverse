"""Viewport-only Sun / Earth scale and eclipse lighting.

Does **not** feed sensors, FSW, or the 6DOF. Keep numbers in sync with
`fallback/web/app.js` (SUN_D, SUN_R, EARTH_R, EARTH_D).
"""

from __future__ import annotations

import numpy as np

from adcs_sim.constants import R_EARTH
from adcs_sim.math_so3 import normalize

# CubeSat stays true-scale at the origin. Earth angular size ≈ LEO 500 km.
EARTH_RADIUS_VIS = 16.0
EARTH_DISTANCE_VIS = 20.5

# Cinematic disk (~3°) so a classroom projector can see it. Real solar angular
# diameter is 0.53° — a pinprick at this chase distance.
SUN_DISTANCE_VIS = 42.0
SUN_RADIUS_VIS = 1.35

# Penumbra soft edge in the cylindrical umbra model (meters).
_ECLIPSE_EDGE_M = 50.0e3


def eclipse_fraction(r_eci: np.ndarray, sun_eci: np.ndarray, r_earth: float = R_EARTH) -> float:
    """Cylindrical umbra/penumbra. 0 = full sun, 1 = umbra.

    Used to dim the viewport light when Earth sits between the CubeSat and the
    Sun. CSS / FSW still see the true `sun_eci`.
    """
    r = np.asarray(r_eci, dtype=float).reshape(3)
    s = normalize(np.asarray(sun_eci, dtype=float).reshape(3))
    along = float(np.dot(r, s))
    if along >= 0.0:
        return 0.0
    perp = r - along * s
    d = float(np.linalg.norm(perp))
    if d >= r_earth:
        return 0.0
    edge = _ECLIPSE_EDGE_M
    if d <= r_earth - edge:
        return 1.0
    return float(np.clip((r_earth - d) / edge, 0.0, 1.0))


def sun_visual_pos(sun_eci: np.ndarray) -> np.ndarray:
    return normalize(np.asarray(sun_eci, dtype=float)) * SUN_DISTANCE_VIS
