"""In-repo RW PD: detumble, sun-point, sun hold, rate hold, nadir lite.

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
    owns_mtq = False

    def __init__(self, vehicle: CubeSat2U):
        self.vehicle = vehicle
        # Tuned for I ~ 0.01 kg m^2, u_max = 3 mN·m.
        self.kd_detumble = 0.018
        self.kp_sun = 0.012
        self.kd_sun = 0.022
        self.kp_hold = 0.016
        self.kd_hold = 0.026
        self.kd_rate = 0.020
        self.kp_nadir = 0.012
        self.kd_nadir = 0.022

    def reset(self) -> None:
        return

    def compute(
        self,
        mode: Mode,
        sensors: SensorSample,
        rw_omega: np.ndarray,
        ref: object | None = None,
    ) -> np.ndarray:
        del rw_omega  # PD does not need wheel speeds (no gyroscopic compensation)
        omega = sensors.omega_b
        umax = self.vehicle.rw_u_max
        cmd = getattr(ref, "omega_cmd", None)
        omega_cmd = np.zeros(3) if cmd is None else np.asarray(cmd, dtype=float).reshape(3)

        if mode is Mode.DETUMBLE:
            tau_body = -self.kd_detumble * omega
        elif mode is Mode.RATE_HOLD:
            tau_body = -self.kd_rate * (omega - omega_cmd)
        elif mode is Mode.NADIR:
            n_hat = normalize(sensors.nadir_b)
            n_cmd = self.vehicle.nadir_body_cmd
            # s_dot = -ω × s; ω along cmd × measured rotates measured toward cmd.
            err = np.cross(n_cmd, n_hat)
            tau_body = self.kp_nadir * err - self.kd_nadir * omega
        elif mode is Mode.SUN_HOLD:
            if not sensors.sun_valid:
                tau_body = -self.kd_hold * omega
            else:
                s_cmd = self.vehicle.sun_body_cmd
                s_hat = normalize(sensors.sun_b)
                err = np.cross(s_cmd, s_hat)
                tau_body = self.kp_hold * err - self.kd_hold * omega
        elif mode is Mode.SUN_POINT:
            if not sensors.sun_valid:
                tau_body = -self.kd_sun * omega
            else:
                s_cmd = self.vehicle.sun_body_cmd
                s_hat = normalize(sensors.sun_b)
                err = np.cross(s_cmd, s_hat)
                tau_body = self.kp_sun * err - self.kd_sun * omega
        else:
            raise ValueError(f"unhandled mode {mode}")

        tau_body = np.clip(tau_body, -umax, umax)
        gs = self.vehicle.rw_gs
        u = np.linalg.pinv(gs) @ (-tau_body)
        return np.clip(u, -umax, umax)
