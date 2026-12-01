"""In-repo RW PD (~80 lines): rate-damp detumble, then sun-axis reduced attitude.

Used when `pip install bsk` fails inside Isaac's Python (numpy/protobuf clash).
"""

from __future__ import annotations

import numpy as np

from adcs_sim.constants import CubeSat2U, Mode
from adcs_sim.math_so3 import normalize
from adcs_sim.sensors import SensorSample


class RwPdController:
    """3-axis reaction-wheel PD. Returns motor torques u (N·m) on the wheels."""

    name = "pd"

    def __init__(self, vehicle: CubeSat2U):
        self.vehicle = vehicle
        # Tuned for I ~ 0.01 kg m^2, u_max = 3 mN·m.
        self.kd_detumble = 0.018
        self.kp_sun = 0.012
        self.kd_sun = 0.010

    def reset(self) -> None:
        return

    def compute(self, mode: Mode, sensors: SensorSample, rw_omega: np.ndarray) -> np.ndarray:
        del rw_omega  # PD does not need wheel speeds (no gyroscopic compensation)
        omega = sensors.omega_b
        umax = self.vehicle.rw_u_max
        if mode is Mode.DETUMBLE:
            tau_body = -self.kd_detumble * omega
        else:
            s_cmd = self.vehicle.sun_body_cmd
            s_hat = normalize(sensors.sun_b)
            # Align measured sun in body with +Z: tau = K (s × s_cmd) - D ω
            err = np.cross(s_hat, s_cmd)
            tau_body = self.kp_sun * err - self.kd_sun * omega
        tau_body = np.clip(tau_body, -umax, umax)
        # Identity RW mapping: motor torque on wheels is opposite the body torque.
        gs = self.vehicle.rw_gs
        u = np.linalg.pinv(gs) @ (-tau_body)
        return np.clip(u, -umax, umax)
