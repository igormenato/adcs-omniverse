"""Space environment: sun, magnetic dipole, gravity-gradient, residual dipole."""

from __future__ import annotations

import numpy as np

from adcs_sim.constants import MAG_DIPOLE, MU_EARTH, SUN_ECI0
from adcs_sim.math_so3 import normalize, rotate_n_to_b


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
