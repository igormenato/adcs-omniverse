"""Closed-loop ADCS simulation: Keplerian orbit + 6DOF + FSW + user torque."""

from __future__ import annotations

import logging

import numpy as np

from adcs_sim.actuators import Magnetorquers, ReactionWheels
from adcs_sim.camera import DEFAULT_PRESET, preset_by_id
from adcs_sim.constants import CubeSat2U, DemoConfig, Mode, ModeSource, TORQUE_LEVEL_ORDER
from adcs_sim.controller import ControlRef, engine_banner, make_controller
from adcs_sim.disturbance import UserDisturbance
from adcs_sim.dynamics import attitude_step
from adcs_sim.environment import (
    eclipse_fraction,
    find_anomaly_for_eclipse,
    gravity_gradient_torque,
    mag_dipole_eci,
    residual_dipole_torque,
    sun_eci,
)
from adcs_sim.lesson import LESSON_S, LessonAction, beat_at
from adcs_sim.math_so3 import quat_normalize, rotate_n_to_b
from adcs_sim.orbit import orbit_elements, rv_eci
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
        self.mtq = Magnetorquers(self.vehicle)
        self.sensors = SensorSuite(self.rng, enabled=self.config.sensor_noise)
        self.user = UserDisturbance()
        self.t = 0.0
        self.step_i = 0
        self.q, self.omega = _initial_tumble(self.rng)
        self.u_cmd = np.zeros(3)
        self.tau_rw = np.zeros(3)
        self.tau_mtq = np.zeros(3)
        self.mode = Mode.DETUMBLE
        self.mode_source = ModeSource.AUTO if self.config.auto_modes else ModeSource.MANUAL
        self.mode_manual = Mode.DETUMBLE
        self.omega_hold = np.zeros(3)
        self.paused = False
        self.camera_preset = DEFAULT_PRESET
        self.last_sensors = None
        self.nu0 = 0.0
        self.eclipse_forced = False
        self.lesson_on = False
        self.lesson_t0 = 0.0
        self.lesson_fired: set[int] = set()
        self.last_eclipse = 0.0

    def current_mode(self) -> Mode:
        if self.mode_source is ModeSource.MANUAL:
            return self.mode_manual
        return Mode.DETUMBLE if self.t < self.config.detumble_s else Mode.SUN_POINT

    def set_mode(self, mode: Mode) -> None:
        self.mode_source = ModeSource.MANUAL
        self.mode_manual = mode
        if mode is Mode.RATE_HOLD:
            self.omega_hold = np.asarray(self.omega, dtype=float).reshape(3).copy()
        self.mode = mode
        log.info("mode MANUAL %s", mode.value)

    def set_auto(self) -> None:
        self.mode_source = ModeSource.AUTO
        self.mode = self.current_mode()
        log.info("mode AUTO (t=%.1f → %s)", self.t, self.mode.value)

    def set_sensor_noise(self, enabled: bool) -> None:
        self.sensors.set_enabled(enabled)

    def toggle_sensor_noise(self) -> None:
        self.set_sensor_noise(not self.sensors.enabled)

    def toggle_pause(self) -> None:
        self.paused = not self.paused

    def reset_wheels(self) -> None:
        self.wheels.reset()
        self.u_cmd[:] = 0.0

    def reset_demo(self) -> None:
        """Class-demo full reset after a runaway tumble (not a flight command)."""
        self.t = 0.0
        self.step_i = 0
        self.q, self.omega = _initial_tumble(self.rng)
        self.reset_wheels()
        self.mtq.reset()
        reset_fsw = getattr(self.controller, "reset", None)
        if callable(reset_fsw):
            reset_fsw()
        self.tau_mtq[:] = 0.0
        self.user.held[:] = 0.0
        self.user.drag[:] = 0.0
        self.user.last_tau[:] = 0.0
        self.user._pulse_left = 0
        self.paused = False
        self.omega_hold[:] = 0.0
        self.last_sensors = None
        self.nu0 = 0.0
        self.eclipse_forced = False
        self.lesson_on = False
        self.lesson_t0 = 0.0
        self.lesson_fired.clear()
        self.last_eclipse = 0.0
        self.set_camera_preset(DEFAULT_PRESET)
        self.set_auto()

    def set_torque_level(self, level: str) -> None:
        self.user.set_level(level)

    def nudge_torque_level(self, delta: int) -> None:
        order = list(TORQUE_LEVEL_ORDER)
        i = order.index(self.user.level) if self.user.level in order else 1
        self.user.set_level(order[int(np.clip(i + delta, 0, len(order) - 1))])

    def set_camera_preset(self, preset_id: str) -> None:
        self.camera_preset = preset_by_id(preset_id).id

    def environment_at(self, t: float, q: np.ndarray):
        del q
        r, v = rv_eci(
            t,
            self.config.altitude_m,
            self.config.inclination_deg,
            nu0=self.nu0,
        )
        sun = sun_eci(t)
        b = mag_dipole_eci(r)
        return r, v, sun, b

    def _mean_motion(self) -> float:
        _a, n, _inc, _p = orbit_elements(self.config.altitude_m, self.config.inclination_deg)
        return float(n)

    def jump_eclipse(self, umbra: bool | None = None) -> str:
        """Slide the orbit in true anomaly so the CubeSat is in umbra or dayside.

        Demo time `t` is unchanged (HUD clock keeps running). Returns a camera
        preset the visualizer should snap to.
        """
        r, _v, sun, _b = self.environment_at(self.t, self.q)
        if umbra is None:
            umbra = eclipse_fraction(r, sun) < 0.5
        u = find_anomaly_for_eclipse(
            sun,
            want_umbra=bool(umbra),
            altitude_m=self.config.altitude_m,
            inclination_deg=self.config.inclination_deg,
        )
        self.nu0 = float(u) - self._mean_motion() * self.t
        self.eclipse_forced = bool(umbra)
        r2, v2, sun2, b2 = self.environment_at(self.t, self.q)
        self.last_eclipse = eclipse_fraction(r2, sun2)
        self.last_sensors = self.sensors.measure(
            self.q, self.omega, r2, v2, b2, sun2, eclipse=self.last_eclipse
        )
        # Viewport already dims the sun; leave the operator's camera alone.
        return None

    def toggle_eclipse(self) -> str:
        r, _v, sun, _b = self.environment_at(self.t, self.q)
        return self.jump_eclipse(eclipse_fraction(r, sun) < 0.5)

    def start_lesson(self) -> None:
        self.lesson_on = True
        self.lesson_t0 = self.t
        self.lesson_fired.clear()

    def stop_lesson(self) -> None:
        self.lesson_on = False

    def toggle_lesson(self) -> None:
        if self.lesson_on:
            self.stop_lesson()
        else:
            self.start_lesson()

    def lesson_elapsed(self) -> float:
        if not self.lesson_on:
            return 0.0
        return max(0.0, self.t - self.lesson_t0)

    def _lesson_tick(self) -> str | None:
        if not self.lesson_on:
            return None
        elapsed = self.lesson_elapsed()
        if elapsed >= LESSON_S:
            self.lesson_on = False
            return None
        idx, beat = beat_at(elapsed)
        if idx in self.lesson_fired:
            return None
        self.lesson_fired.add(idx)
        action = beat.action
        if action is LessonAction.NONE:
            return None
        if action is LessonAction.SUN_POINT:
            if self.mode_source is ModeSource.AUTO and self.mode is Mode.DETUMBLE:
                self.set_mode(Mode.SUN_POINT)
            return None
        if action is LessonAction.ECLIPSE:
            return self.jump_eclipse(True)
        if action is LessonAction.DAYSIDE:
            return self.jump_eclipse(False)
        _never: LessonAction = action
        raise ValueError(f"unhandled lesson action {_never}")

    def _external_torque(self, q: np.ndarray, r: np.ndarray, b_eci: np.ndarray) -> np.ndarray:
        tau_gg = gravity_gradient_torque(self.vehicle.inertia_b, r, q)
        b_b = rotate_n_to_b(q, b_eci)
        tau_res = residual_dipole_torque(self.vehicle.residual_dipole_b, b_b)
        tau_u = self.user.torque_body()
        return tau_gg + tau_res + tau_u + self.tau_mtq

    def step(self) -> None:
        if self.paused:
            return
        cfg = self.config
        if cfg.scripted_tumble_s is not None:
            if self.t < cfg.scripted_tumble_s <= self.t + self.dt:
                self.user.request_tumble(self.rng)
        self.mode = self.current_mode()
        cam = self._lesson_tick()
        if cam:
            self.set_camera_preset(cam)
        r, v, sun, b = self.environment_at(self.t, self.q)
        ecl = eclipse_fraction(r, sun)
        self.last_eclipse = ecl

        dw = self.user.pop_omega_impulse()
        if np.linalg.norm(dw) > 0.0:
            self.omega = self.omega + dw

        b_b = rotate_n_to_b(self.q, b)
        if self.step_i % self.ctrl_every == 0:
            sample = self.sensors.measure(self.q, self.omega, r, v, b, sun, eclipse=ecl)
            self.last_sensors = sample
            ref = ControlRef(omega_cmd=self.omega_hold)
            self.u_cmd = self.controller.compute(self.mode, sample, self.wheels.omega, ref)
            if getattr(self.controller, "owns_mtq", False):
                self.mtq.dumping = bool(self.controller.dumping)
                self.mtq.m[:] = np.asarray(self.controller.mtq_dipole, dtype=float).reshape(3)
            else:
                self.mtq.update_dump(self.wheels.momentum(), self.wheels.frac())
                self.mtq.dipole_cmd(self.wheels.momentum(), b_b, self.omega)

        self.tau_mtq = self.mtq.torque(b_b)
        u_apply = np.asarray(self.u_cmd, dtype=float).reshape(3).copy()
        if self.mtq.dumping:
            # Plant-side unwind even when Basilisk owns the dipole: attitude
            # u would otherwise keep a wheel on the mechanical stop. τ_mtq on
            # the body cancels the motor torque so |ω| is not slammed.
            frac = self.wheels.frac()
            off = self.vehicle.mtq_dump_off
            for i in range(3):
                if frac[i] >= off:
                    u_apply[i] = float(self.tau_mtq[i])
        tau_rw, h_w = self.wheels.apply(u_apply, self.dt)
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
            nadir_cmd=self.vehicle.nadir_body_cmd,
            rw_u=self.wheels.u,
            rw_sat=self.wheels.saturated(),
            sensor_noise=self.sensors.enabled,
            mode_source=self.mode_source,
            paused=self.paused,
            torque_level=self.user.level,
            camera=self.camera_preset,
            omega_cmd=self.omega_hold,
            held=self.user.held,
            held_axes=self.user.held_axes(),
            rpm_max=self.vehicle.rw_rpm_max,
            mtq_am2=self.mtq.m,
            tau_mtq=self.tau_mtq,
            mtq_dumping=self.mtq.dumping,
            sun_valid=True if self.last_sensors is None else bool(self.last_sensors.sun_valid),
            lesson_on=self.lesson_on,
            lesson_elapsed=self.lesson_elapsed(),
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
