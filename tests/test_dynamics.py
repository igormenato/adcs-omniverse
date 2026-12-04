"""Basilisk 6DOF rigid-body dynamics sanity checks."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.constants import CubeSat2U, DemoConfig
from adcs_sim.math_so3 import dcm_nb, quat_normalize
from adcs_sim.plant_bsk import BasiliskPlant


def test_no_torque_preserves_angular_momentum():
    veh = CubeSat2U()
    cfg = DemoConfig(sensor_noise=False, scripted_tumble_s=None, seed=1)
    q0 = quat_normalize(np.array([1.0, 0.1, -0.2, 0.05]))
    w0 = np.array([0.2, -0.1, 0.05])
    plant = BasiliskPlant(veh, cfg, q0=q0, omega0=w0, with_fsw=False, with_env_torques=False)

    h_n0 = dcm_nb(q0) @ (veh.inertia_b @ w0)
    ke0 = float(0.5 * w0 @ (veh.inertia_b @ w0))

    sun = np.array([1.0, 0.0, 0.0])
    for _ in range(200):
        plant.step(tau_user=np.zeros(3), sun_eci=sun)

    st = plant.read()
    h_w = veh.rw_gs @ (veh.rw_inertia * st.rw_speed)
    h_n1 = dcm_nb(st.q) @ (veh.inertia_b @ st.omega + h_w)
    ke1 = float(
        0.5 * st.omega @ (veh.inertia_b @ st.omega)
        + 0.5 * veh.rw_inertia * np.dot(st.rw_speed, st.rw_speed)
    )

    assert np.isfinite(st.q).all()
    assert abs(float(np.linalg.norm(st.q)) - 1.0) < 1e-9
    assert float(np.linalg.norm(h_n1 - h_n0)) / float(np.linalg.norm(h_n0)) < 1e-8
    # RK4 conserves |h| to round-off; wheel friction dissipates a little energy.
    assert abs(ke1 - ke0) / ke0 < 1e-4


if __name__ == "__main__":
    test_no_torque_preserves_angular_momentum()
    print("ok dynamics")
