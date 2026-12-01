"""Circular Keplerian LEO (~500 km)."""

from __future__ import annotations

import numpy as np

from adcs_sim.constants import INCLINATION_DEG, MU_EARTH, R_EARTH, ALTITUDE_M


def orbit_elements(altitude_m: float = ALTITUDE_M, inclination_deg: float = INCLINATION_DEG):
    a = R_EARTH + altitude_m
    n = np.sqrt(MU_EARTH / a**3)
    inc = np.deg2rad(inclination_deg)
    period = 2.0 * np.pi / n
    return a, n, inc, period


def rv_from_u(
    u: float,
    altitude_m: float = ALTITUDE_M,
    inclination_deg: float = INCLINATION_DEG,
    raan: float = 0.0,
):
    """Inertial position/velocity at argument of latitude `u` (rad)."""
    a, n, inc, _ = orbit_elements(altitude_m, inclination_deg)
    cu, su = np.cos(u), np.sin(u)
    ci, si = np.cos(inc), np.sin(inc)
    cr, sr = np.cos(raan), np.sin(raan)
    r_pqw = np.array([a * cu, a * su, 0.0])
    v_pqw = np.array([-a * n * su, a * n * cu, 0.0])
    r3_om = np.array([[cr, sr, 0.0], [-sr, cr, 0.0], [0.0, 0.0, 1.0]]).T
    r1_i = np.array([[1.0, 0.0, 0.0], [0.0, ci, si], [0.0, -si, ci]]).T
    rot = r3_om @ r1_i
    return rot @ r_pqw, rot @ v_pqw


def rv_eci(
    t: float,
    altitude_m: float = ALTITUDE_M,
    inclination_deg: float = INCLINATION_DEG,
    raan: float = 0.0,
    nu0: float = 0.0,
):
    """Circular LEO. Argument of latitude = n t + nu0."""
    _a, n, _inc, _period = orbit_elements(altitude_m, inclination_deg)
    return rv_from_u(n * t + nu0, altitude_m, inclination_deg, raan)
