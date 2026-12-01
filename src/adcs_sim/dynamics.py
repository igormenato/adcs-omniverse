"""Rigid-body 6DOF attitude + RW gyroscopics. Orbit is Keplerian (see orbit.py)."""

from __future__ import annotations

import numpy as np

from adcs_sim.constants import CubeSat2U
from adcs_sim.math_so3 import quat_from_omega_dt, quat_normalize


def attitude_step(
    vehicle: CubeSat2U,
    q: np.ndarray,
    omega: np.ndarray,
    h_wheels: np.ndarray,
    tau_ext: np.ndarray,
    tau_rw_body: np.ndarray,
    dt: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Semi-implicit Euler on Euler's equation.

    I ω̇ + ω × (Iω + h_w) = τ_rw_body + τ_ext
    """
    inertia = vehicle.inertia_b
    h_total = inertia @ omega + h_wheels
    tau = tau_rw_body + tau_ext
    omega_dot = np.linalg.solve(inertia, tau - np.cross(omega, h_total))
    omega_n = omega + omega_dot * dt
    q_n = quat_from_omega_dt(quat_normalize(q), omega_n, dt)
    return q_n, omega_n
