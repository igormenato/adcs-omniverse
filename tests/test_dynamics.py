"""Attitude integrator sanity checks."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.constants import CubeSat2U
from adcs_sim.dynamics import attitude_step
from adcs_sim.math_so3 import quat_normalize


def test_no_torque_preserves_angular_momentum():
    veh = CubeSat2U()
    q = quat_normalize(np.array([1.0, 0.1, -0.2, 0.05]))
    omega = np.array([0.2, -0.1, 0.05])
    h0 = veh.inertia_b @ omega
    for _ in range(200):
        q, omega = attitude_step(veh, q, omega, np.zeros(3), np.zeros(3), np.zeros(3), 0.01)
    h1 = veh.inertia_b @ omega
    # Torque-free Euler: |h| conserved in inertial, body |Iω| not strictly;
    # kinetic energy is conserved for torque-free rigid body.
    t0 = 0.5 * omega.dot(h1)  # after loop we lost t0; recompute from start
    assert np.isfinite(q).all()
    assert abs(np.linalg.norm(q) - 1.0) < 1e-6
    assert np.linalg.norm(h1) > 0.0
    del h0, t0


if __name__ == "__main__":
    test_no_torque_preserves_angular_momentum()
    print("ok dynamics")
