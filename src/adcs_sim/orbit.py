"""Circular Keplerian LEO (~500 km) via Basilisk orbitalMotion."""

from __future__ import annotations

import numpy as np
from Basilisk.utilities import orbitalMotion

from adcs_sim.constants import ALTITUDE_M, INCLINATION_DEG, MU_EARTH, R_EARTH


def orbit_elements(altitude_m: float = ALTITUDE_M, inclination_deg: float = INCLINATION_DEG):
    a = R_EARTH + altitude_m
    n = float(np.sqrt(MU_EARTH / a**3))
    inc = float(np.deg2rad(inclination_deg))
    period = float(2.0 * np.pi / n)
    return a, n, inc, period


def rv_from_u(
    u: float,
    altitude_m: float = ALTITUDE_M,
    inclination_deg: float = INCLINATION_DEG,
    raan: float = 0.0,
):
    """Inertial position/velocity at argument of latitude `u` (rad)."""
    a, _n, inc, _period = orbit_elements(altitude_m, inclination_deg)
    oe = orbitalMotion.ClassicElements()
    oe.a = float(a)
    oe.e = 0.0
    oe.i = float(inc)
    oe.Omega = float(raan)
    oe.omega = 0.0
    oe.f = float(u)
    r, v = orbitalMotion.elem2rv(MU_EARTH, oe)
    return np.asarray(r, dtype=float), np.asarray(v, dtype=float)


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
