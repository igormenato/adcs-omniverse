"""3-axis reaction wheels (body-aligned). Visual RPM from integrated wheel speed."""

from __future__ import annotations

import numpy as np

from adcs_sim.constants import CubeSat2U, RW_RPM_MAX, RW_U_MAX


class ReactionWheels:
    def __init__(self, vehicle: CubeSat2U):
        self.vehicle = vehicle
        self.omega = np.zeros(3)  # rad/s about each spin axis
        self.u = np.zeros(3)

    def apply(self, u_cmd: np.ndarray, dt: float) -> tuple[np.ndarray, np.ndarray]:
        """Integrate wheel speeds. Returns (u_applied, h_w_body)."""
        umax = self.vehicle.rw_u_max
        wmax = self.vehicle.rw_rpm_max * 2.0 * np.pi / 60.0
        u = np.clip(np.asarray(u_cmd, dtype=float).reshape(3), -umax, umax)
        # saturate at max speed (can't torque further in that direction)
        for i in range(3):
            if self.omega[i] >= wmax and u[i] > 0.0:
                u[i] = 0.0
            if self.omega[i] <= -wmax and u[i] < 0.0:
                u[i] = 0.0
        js = self.vehicle.rw_inertia
        self.omega = np.clip(self.omega + (u / js) * dt, -wmax, wmax)
        self.u = u
        gs = self.vehicle.rw_gs
        h = gs @ (js * self.omega)
        tau_on_body = -gs @ u
        return tau_on_body, h

    def rpm(self) -> np.ndarray:
        return self.omega * 60.0 / (2.0 * np.pi)


def clip_rw_torque(u: np.ndarray, umax: float = RW_U_MAX) -> np.ndarray:
    return np.clip(np.asarray(u, dtype=float).reshape(3), -umax, umax)


def rpm_max() -> float:
    return RW_RPM_MAX
