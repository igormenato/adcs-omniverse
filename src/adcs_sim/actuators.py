"""3-axis reaction wheels (body-aligned). Visual RPM from integrated wheel speed."""

from __future__ import annotations

import numpy as np

from adcs_sim.constants import CubeSat2U, RW_RPM_MAX, RW_SAT_FRAC, RW_U_MAX


class ReactionWheels:
    def __init__(self, vehicle: CubeSat2U):
        self.vehicle = vehicle
        self.omega = np.zeros(3)  # rad/s about each spin axis
        self.u = np.zeros(3)
        self.sat_speed = np.zeros(3, dtype=bool)
        self.sat_torque = np.zeros(3, dtype=bool)

    def apply(self, u_cmd: np.ndarray, dt: float) -> tuple[np.ndarray, np.ndarray]:
        """Integrate wheel speeds. Returns (u_applied on body, h_w_body)."""
        umax = self.vehicle.rw_u_max
        wmax = self.vehicle.rw_rpm_max * 2.0 * np.pi / 60.0
        raw = np.asarray(u_cmd, dtype=float).reshape(3)
        self.sat_torque = np.abs(raw) > umax * 0.999
        u = np.clip(raw, -umax, umax)
        self.sat_speed[:] = False
        for i in range(3):
            if self.omega[i] >= wmax * RW_SAT_FRAC and u[i] > 0.0:
                self.sat_speed[i] = True
            if self.omega[i] <= -wmax * RW_SAT_FRAC and u[i] < 0.0:
                self.sat_speed[i] = True
            if self.omega[i] >= wmax and u[i] > 0.0:
                u[i] = 0.0
                self.sat_speed[i] = True
            if self.omega[i] <= -wmax and u[i] < 0.0:
                u[i] = 0.0
                self.sat_speed[i] = True
        js = self.vehicle.rw_inertia
        self.omega = np.clip(self.omega + (u / js) * dt, -wmax, wmax)
        self.u = u
        gs = self.vehicle.rw_gs
        h = gs @ (js * self.omega)
        tau_on_body = -gs @ u
        return tau_on_body, h

    def rpm(self) -> np.ndarray:
        return self.omega * 60.0 / (2.0 * np.pi)

    def frac(self) -> np.ndarray:
        mx = max(self.vehicle.rw_rpm_max, 1.0)
        return np.abs(self.rpm()) / mx

    def saturated(self) -> np.ndarray:
        return self.sat_speed | (self.frac() >= RW_SAT_FRAC) | self.sat_torque

    def reset(self) -> None:
        """Demo-only dump. Flight hardware would need magnetorquers."""
        self.omega[:] = 0.0
        self.u[:] = 0.0
        self.sat_speed[:] = False
        self.sat_torque[:] = False


def clip_rw_torque(u: np.ndarray, umax: float = RW_U_MAX) -> np.ndarray:
    return np.clip(np.asarray(u, dtype=float).reshape(3), -umax, umax)


def rpm_max() -> float:
    return RW_RPM_MAX
