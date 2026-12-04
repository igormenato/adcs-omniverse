"""Closed-loop ADCS simulation backed by Basilisk (6DOF, effectors, env, sensors, FSW)."""

from __future__ import annotations

import logging
from dataclasses import replace

import numpy as np

from adcs_sim.camera import DEFAULT_PRESET, preset_by_id
from adcs_sim.constants import (
    RW_SAT_FRAC,
    TORQUE_LEVEL_ORDER,
    CubeSat2U,
    DemoConfig,
    Mode,
    ModeSource,
)
from adcs_sim.controller import ControlRef, engine_banner
from adcs_sim.disturbance import UserDisturbance
from adcs_sim.environment import eclipse_fraction, find_anomaly_for_eclipse, sun_eci
from adcs_sim.lesson import LESSON_S, LessonAction, beat_at
from adcs_sim.math_so3 import quat_normalize
from adcs_sim.orbit import orbit_elements, rv_eci, rv_from_u
from adcs_sim.plant_bsk import BasiliskPlant
from adcs_sim.telemetry import Frame, make_frame

log = logging.getLogger("adcs")


def _initial_tumble(rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    q = quat_normalize(rng.normal(size=4))
    omega = np.deg2rad(rng.uniform(-22.0, 22.0, size=3))
    omega[2] += np.deg2rad(8.0)
    return q, omega


class _WheelsView:
    """Read-only view of the Basilisk reaction-wheel state."""

    def __init__(self, sim: AdcsSimulation):
        self._sim = sim

    @property
    def omega(self) -> np.ndarray:
        return self._sim._state.rw_speed.copy()

    @property
    def u(self) -> np.ndarray:
        return self._sim._state.rw_u.copy()

    def rpm(self) -> np.ndarray:
        return self.omega * 60.0 / (2.0 * np.pi)

    def frac(self) -> np.ndarray:
        return np.abs(self.rpm()) / max(self._sim.vehicle.rw_rpm_max, 1.0)

    def saturated(self) -> np.ndarray:
        return self.frac() >= RW_SAT_FRAC

    def momentum(self) -> np.ndarray:
        veh = self._sim.vehicle
        return veh.rw_gs @ (veh.rw_inertia * self.omega)

    def reset(self) -> None:
        self._sim.set_state(rw_speed=np.zeros(3))


class _MtqView:
    """Read-only view of the FSW's MTQ dump state."""

    def __init__(self, sim: AdcsSimulation):
        self._sim = sim

    @property
    def m(self) -> np.ndarray:
        return self._sim._state.m.copy()

    @property
    def dumping(self) -> bool:
        return bool(self._sim.controller.dumping)


class _SensorsView:
    """View/toggle over Basilisk sensor noise configuration."""

    def __init__(self, sim: AdcsSimulation):
        self._sim = sim

    @property
    def enabled(self) -> bool:
        return bool(self._sim.plant.sensor_noise_enabled)

    def set_enabled(self, enabled: bool) -> None:
        self._sim.plant.set_sensor_noise(bool(enabled))


class AdcsSimulation:
    def __init__(self, config: DemoConfig | None = None, vehicle: CubeSat2U | None = None):
        self.config = config or DemoConfig()
        self.vehicle = vehicle or CubeSat2U()
        self.rng = np.random.default_rng(self.config.seed)
        self.dt = 1.0 / self.config.physics_hz
        self.ctrl_every = max(1, int(round(self.config.physics_hz / self.config.control_hz)))
        q0, omega0 = _initial_tumble(self.rng)
        self.plant = BasiliskPlant(
            self.vehicle,
            self.config,
            q0=q0,
            omega0=omega0,
            with_fsw=True,
        )
        assert self.plant.fsw is not None
        self.controller = self.plant.fsw
        self.engine_name = getattr(self.controller, "name", "bsk")
        self.engine_label = engine_banner()
        self._state = self.plant.read()
        self.wheels = _WheelsView(self)
        self.mtq = _MtqView(self)
        self.sensors = _SensorsView(self)
        self.user = UserDisturbance()
        self.t = 0.0
        self.step_i = 0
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

    @property
    def q(self) -> np.ndarray:
        return self._state.q.copy()

    @property
    def omega(self) -> np.ndarray:
        return self._state.omega.copy()

    def set_state(
        self,
        *,
        q: np.ndarray | None = None,
        omega: np.ndarray | None = None,
        rw_speed: np.ndarray | None = None,
        r: np.ndarray | None = None,
        v: np.ndarray | None = None,
        mtq_dipole: np.ndarray | None = None,
        mtq_dumping: bool | None = None,
    ) -> None:
        """Seed the Basilisk plant/FSW state. Demo time is unchanged."""
        if q is not None:
            self.plant.write_q(q)
        if omega is not None:
            self.plant.write_omega(omega)
        if rw_speed is not None:
            self.plant.write_rw_omega(rw_speed)
        if r is not None or v is not None:
            if r is None or v is None:
                raise ValueError("r and v must be given together")
            self.plant.write_rv(r, v)
        if mtq_dumping is not None:
            self.controller.dumping = bool(mtq_dumping)
        if mtq_dipole is not None:
            self.controller.mtq_dipole[:] = np.asarray(mtq_dipole, dtype=float).reshape(3)
        self._sync_from_plant()

    def _sync_from_plant(self) -> None:
        """Refresh the read-only views from the Basilisk messages."""
        self._state = self.plant.read()
        self.tau_rw = self._state.tau_rw.copy()
        self.tau_mtq = self._state.tau_mtq.copy()
        self.last_eclipse = float(self._state.eclipse)
        if self.step_i > 0:  # FSW messages do not exist before the first step
            self.controller.sync_outputs(self.mode)
        self.last_sensors = self.plant.measure(self._state)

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
        log.info("mode AUTO (t=%.1f -> %s)", self.t, self.mode.value)

    def set_sensor_noise(self, enabled: bool) -> None:
        self.sensors.set_enabled(enabled)

    def toggle_sensor_noise(self) -> None:
        self.set_sensor_noise(not self.sensors.enabled)

    def toggle_pause(self) -> None:
        self.paused = not self.paused

    def reset_wheels(self) -> None:
        self.wheels.reset()

    def reset_demo(self) -> None:
        """Class-demo full reset after a runaway tumble (not a flight command)."""
        self.t = 0.0
        self.step_i = 0
        q0, omega0 = _initial_tumble(self.rng)
        self.nu0 = 0.0
        r0, v0 = rv_eci(0.0, self.config.altitude_m, self.config.inclination_deg)
        self.plant.reset(q0, omega0, r0=r0, v0=v0)
        assert self.plant.fsw is not None
        self.controller = self.plant.fsw
        self._sync_from_plant()
        self.wheels.reset()
        self.tau_rw[:] = 0.0
        self.tau_mtq[:] = 0.0
        self.user.held[:] = 0.0
        self.user.drag[:] = 0.0
        self.user.last_tau[:] = 0.0
        self.user._pulse_left = 0
        self.paused = False
        self.omega_hold[:] = 0.0
        self.last_sensors = None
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
        del t, q
        state = self.plant.read()
        return state.r_eci, state.v_eci, state.sun_eci, state.b_eci

    def _mean_motion(self) -> float:
        _a, n, _inc, _p = orbit_elements(self.config.altitude_m, self.config.inclination_deg)
        return float(n)

    def jump_eclipse(self, umbra: bool | None = None) -> None:
        """Slide the orbit in true anomaly so the CubeSat is in umbra or dayside.

        Demo time `t` is unchanged (HUD clock keeps running); the operator's
        camera is left alone.
        """
        state = self.plant.read()
        sun = sun_eci(self.t)
        if umbra is None:
            umbra = eclipse_fraction(state.r_eci, sun) < 0.5
        u = find_anomaly_for_eclipse(
            sun,
            want_umbra=bool(umbra),
            altitude_m=self.config.altitude_m,
            inclination_deg=self.config.inclination_deg,
        )
        self.nu0 = float(u) - self._mean_motion() * self.t
        self.eclipse_forced = bool(umbra)
        r2, v2 = rv_from_u(
            u,
            altitude_m=self.config.altitude_m,
            inclination_deg=self.config.inclination_deg,
        )
        self.set_state(r=r2, v=v2)
        self.last_eclipse = eclipse_fraction(r2, sun)
        self._state = replace(
            self._state, r_eci=r2, v_eci=v2, sun_eci=sun, eclipse=self.last_eclipse
        )
        self.last_sensors = self.plant.measure(self._state)

    def toggle_eclipse(self) -> None:
        r, _v, sun, _b = self.environment_at(self.t, self.q)
        self.jump_eclipse(eclipse_fraction(r, sun) < 0.5)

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
            self.jump_eclipse(True)
            return None
        if action is LessonAction.DAYSIDE:
            self.jump_eclipse(False)
            return None
        _never: LessonAction = action
        raise ValueError(f"unhandled lesson action {_never}")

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

        dw = self.user.pop_omega_impulse()
        if np.linalg.norm(dw) > 0.0:
            self.set_state(omega=self.omega + dw)

        ref = ControlRef(omega_cmd=self.omega_hold)
        self.controller.prepare(self.mode, self._state.rw_speed, ref.omega_cmd)

        tau_user = self.user.torque_body()
        sun = sun_eci(self.t)
        self.plant.step(tau_user=tau_user, sun_eci=sun, dt=self.dt)
        self._sync_from_plant()

        self.t += self.dt
        self.step_i += 1

    def snapshot(self) -> Frame:
        state = self.plant.read()
        sun = sun_eci(self.t)
        ecl = self.last_eclipse if self.step_i == 0 else state.eclipse
        return make_frame(
            t=self.t,
            mode=self.mode,
            engine=self.engine_name,
            q=self.q,
            omega=self.omega,
            rw_rpm=self.wheels.rpm(),
            sun_eci=sun,
            b_eci=state.b_eci,
            r_eci=state.r_eci,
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
            eclipse=ecl,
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
