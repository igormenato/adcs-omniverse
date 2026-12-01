"""Space environment: sun, eclipse, magnetic dipole, gravity-gradient, residual dipole."""

from __future__ import annotations

import numpy as np

from adcs_sim.constants import MAG_DIPOLE, MU_EARTH, R_EARTH, SUN_ECI0
from adcs_sim.math_so3 import normalize, rotate_n_to_b
from adcs_sim.orbit import rv_from_u

# Penumbra soft edge in the cylindrical umbra model (meters).
_ECLIPSE_EDGE_M = 50.0e3


def sun_eci(t: float) -> np.ndarray:
    """Slowly drifting inertial sun (demo: ~1 deg/hour is invisible; add a tiny rate)."""
    ang = 1.1e-4 * t  # ~0.4 deg over 60 s, readable in the HUD
    c, s = np.cos(ang), np.sin(ang)
    s0 = normalize(SUN_ECI0)
    return normalize(np.array([c * s0[0] - s * s0[1], s * s0[0] + c * s0[1], s0[2]]))


def mag_dipole_eci(r_eci: np.ndarray) -> np.ndarray:
    """Centered dipole, moment along Earth +Z."""
    r = np.linalg.norm(r_eci)
    rhat = r_eci / r
    m = np.array([0.0, 0.0, MAG_DIPOLE])
    b = (1.0 / r**3) * (3.0 * np.dot(m, rhat) * rhat - m)
    return b


def gravity_gradient_torque(inertia_b: np.ndarray, r_eci: np.ndarray, q: np.ndarray) -> np.ndarray:
    r = float(np.linalg.norm(r_eci))
    r_b = rotate_n_to_b(q, r_eci)
    r_b = r_b / r
    return (3.0 * MU_EARTH / r**3) * np.cross(r_b, inertia_b @ r_b)


def residual_dipole_torque(m_res_b: np.ndarray, b_b: np.ndarray) -> np.ndarray:
    return np.cross(m_res_b, b_b)


def eclipse_fraction(r_eci: np.ndarray, sun_eci: np.ndarray, r_earth: float = R_EARTH) -> float:
    """Cylindrical umbra/penumbra. 0 = full sun, 1 = umbra.

    Feeds CSS illumination and the viewport dimming. Same geometry as the
    original visualizer helper.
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


def find_anomaly_for_eclipse(
    sun_eci: np.ndarray,
    want_umbra: bool,
    altitude_m: float,
    inclination_deg: float,
) -> float:
    """Argument of latitude (rad) that is umbra or dayside for this sun vector."""
    sun = normalize(np.asarray(sun_eci, dtype=float).reshape(3))
    best_u = 0.0
    best_score = -1.0
    for i in range(360):
        u = np.deg2rad(float(i))
        r, _v = rv_from_u(u, altitude_m, inclination_deg)
        frac = eclipse_fraction(r, sun)
        if want_umbra:
            if frac >= 0.99:
                return u
            if frac > best_score:
                best_u, best_score = u, frac
        else:
            dayside = 1.0 - frac
            if float(np.dot(r, sun)) <= 0.0:
                dayside *= 0.25
            if dayside > best_score:
                best_u, best_score = u, dayside
    return best_u
