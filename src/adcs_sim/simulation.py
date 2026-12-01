"""Closed-loop ADCS simulation: Keplerian orbit + 6DOF + FSW + user torque."""

from __future__ import annotations

import logging

import numpy as np

from adcs_sim.actuators import ReactionWheels
from adcs_sim.constants import CubeSat2U, DemoConfig, Mode
from adcs_sim.controller import engine_banner, make_controller
from adcs_sim.disturbance import UserDisturbance
from adcs_sim.dynamics import attitude_step
from adcs_sim.environment import (
    gravity_gradient_torque,
    mag_dipole_eci,
    residual_dipole_torque,
    sun_eci,
)
from adcs_sim.math_so3 import quat_normalize, rotate_n_to_b
from adcs_sim.orbit import rv_eci
from adcs_sim.sensors import SensorSuite
from adcs_sim.telemetry import Frame, make_frame

log = logging.getLogger("adcs")


def _initial_tumble(rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    q = quat_normalize(rng.normal(size=4))
    omega = np.deg2rad(rng.uniform(-22.0, 22.0, size=3))
    omega[2] += np.deg2rad(8.0)
    return q, omega


class AdcsSimulation:
    def __init__(self, config: DemoConfig | None = None, vehicle: CubeSat2U | None = None):
        self.config = config or DemoConfig()
        self.vehicle = vehicle or CubeSat2U()
        self.rng = np.random.default_rng(self.config.seed)
        self.dt = 1.0 / self.config.physics_hz
        self.ctrl_every = max(1, int(round(self.config.physics_hz / self.config.control_hz)))
        self.controller = make_controller(
            self.vehicle,
            engine=self.config.engine,
            dt_s=1.0 / self.config.control_hz,
        )
        self.engine_name = getattr(self.controller, "name", "pd")
        self.engine_label = engine_banner(self.controller)
        self.wheels = ReactionWheels(self.vehicle)
        self.sensors = SensorSuite(self.rng, enabled=self.config.sensor_noise)
        self.user = UserDisturbance()
        self.t = 0.0
        self.step_i = 0
        self.q, self.omega = _initial_tumble(self.rng)
        self.u_cmd = np.zeros(3)
        self.tau_rw = np.zeros(3)
        self.mode = Mode.DETUMBLE
        self.last_sensors = None

    def current_mode(self) -> Mode:
        return Mode.DETUMBLE if self.t < self.config.detumble_s else Mode.SUN_POINT

    def environment_at(self, t: float, q: np.ndarray):
        r, v = rv_eci(t, self.config.altitude_m, self.config.inclination_deg)
        sun = sun_eci(t)
        b = mag_dipole_eci(r)
        return r, v, sun, b

    def _external_torque(self, q: np.ndarray, r: np.ndarray, b_eci: np.ndarray) -> np.ndarray:
        tau_gg = gravity_gradient_torque(self.vehicle.inertia_b, r, q)
        b_b = rotate_n_to_b(q, b_eci)
        tau_m = residual_dipole_torque(self.vehicle.residual_dipole_b, b_b)
        tau_u = self.user.torque_body()
        return tau_gg + tau_m + tau_u

    def step(self) -> None:
        cfg = self.config
        if cfg.scripted_tumble_s is not None:
            if self.t < cfg.scripted_tumble_s <= self.t + self.dt:
                self.user.request_tumble(self.rng)
        self.mode = self.current_mode()
        r, v, sun, b = self.environment_at(self.t, self.q)

        dw = self.user.pop_omega_impulse()
        if np.linalg.norm(dw) > 0.0:
            self.omega = self.omega + dw

        if self.step_i % self.ctrl_every == 0:
            sample = self.sensors.measure(self.q, self.omega, r, v, b, sun)
            self.last_sensors = sample
            self.u_cmd = self.controller.compute(self.mode, sample, self.wheels.omega)

        tau_rw, h_w = self.wheels.apply(self.u_cmd, self.dt)
        self.tau_rw = tau_rw
        tau_ext = self._external_torque(self.q, r, b)
        self.q, self.omega = attitude_step(self.vehicle, self.q, self.omega, h_w, tau_ext, tau_rw, self.dt)
        self.t += self.dt
        self.step_i += 1

    def snapshot(self) -> Frame:
        r, _v, sun, b = self.environment_at(self.t, self.q)
        return make_frame(
            t=self.t,
            mode=self.mode,
            engine=self.engine_name,
            q=self.q,
            omega=self.omega,
            rw_rpm=self.wheels.rpm(),
            sun_eci=sun,
            b_eci=b,
            r_eci=r,
            sun_cmd=self.vehicle.sun_body_cmd,
            tau_user=self.user.last_tau,
            tau_rw=self.tau_rw,
            user_active=self.user.active(),
        )

    def run(self, duration_s: float | None = None, log_hz: float = 20.0) -> list[Frame]:
        duration = self.config.duration_s if duration_s is None else duration_s
        every = max(1, int(round(self.config.physics_hz / log_hz)))
        frames: list[Frame] = []
        nsteps = int(round(duration / self.dt))
        for i in range(nsteps):
            self.step()
            if i % every == 0:
                frames.append(self.snapshot())
        frames.append(self.snapshot())
        return frames
