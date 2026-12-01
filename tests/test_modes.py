"""Extra class-demo modes: sun hold, rate hold, nadir lite, RW sat, noise toggle."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.commands import apply_input, handle_key
from adcs_sim.constants import DemoConfig, Mode, ModeSource
from adcs_sim.simulation import AdcsSimulation
from adcs_sim.telemetry import nadir_error_deg


def _quiet_cfg(**kw) -> DemoConfig:
    base = dict(engine="pd", sensor_noise=False, scripted_tumble_s=None, seed=3)
    base.update(kw)
    return DemoConfig(**base)


def test_sun_point_pd_reduces_error():
    sim = AdcsSimulation(_quiet_cfg(detumble_s=6.0, duration_s=24.0))
    sim.run(duration_s=6.0, log_hz=5.0)
    sim.set_mode(Mode.SUN_POINT)
    mid = sim.snapshot().sun_err_deg
    sim.run(duration_s=16.0, log_hz=5.0)
    end = sim.snapshot().sun_err_deg
    assert end < 15.0
    assert end < mid - 20.0


def test_sun_hold_reduces_sun_error():
    sim = AdcsSimulation(_quiet_cfg(detumble_s=6.0, duration_s=24.0))
    sim.run(duration_s=6.0, log_hz=5.0)
    sim.set_mode(Mode.SUN_HOLD)
    mid = sim.snapshot().sun_err_deg
    sim.run(duration_s=16.0, log_hz=5.0)
    end = sim.snapshot().sun_err_deg
    assert sim.mode is Mode.SUN_HOLD
    assert sim.mode_source is ModeSource.MANUAL
    assert end < mid - 8.0


def test_rate_hold_keeps_commanded_rate():
    sim = AdcsSimulation(_quiet_cfg(detumble_s=100.0, duration_s=8.0))
    sim.omega = np.deg2rad(np.array([6.0, -2.0, 1.0]))
    sim.set_mode(Mode.RATE_HOLD)
    cmd = sim.omega_hold.copy()
    sim.run(duration_s=4.0, log_hz=5.0)
    err = float(np.linalg.norm(sim.omega - cmd))
    assert sim.mode is Mode.RATE_HOLD
    assert err < np.deg2rad(2.5)


def test_nadir_lite_reduces_nadir_error():
    sim = AdcsSimulation(_quiet_cfg(detumble_s=5.0, duration_s=28.0))
    sim.run(duration_s=5.0, log_hz=5.0)
    sim.set_mode(Mode.NADIR)
    e0 = nadir_error_deg(sim.q, sim.environment_at(sim.t, sim.q)[0], sim.vehicle.nadir_body_cmd)
    sim.run(duration_s=18.0, log_hz=5.0)
    e1 = sim.snapshot().nadir_err_deg
    assert sim.mode is Mode.NADIR
    assert e1 < e0 - 8.0


def test_auto_then_manual_then_auto():
    sim = AdcsSimulation(_quiet_cfg(detumble_s=30.0, duration_s=40.0))
    sim.run(duration_s=2.0, log_hz=2.0)
    assert sim.mode is Mode.DETUMBLE
    handle_key(sim, "n", True)
    assert sim.mode is Mode.NADIR
    assert sim.mode_source is ModeSource.MANUAL
    handle_key(sim, "a", True)
    assert sim.mode_source is ModeSource.AUTO
    assert sim.mode is Mode.DETUMBLE


def test_rw_speed_saturation_flags():
    sim = AdcsSimulation(_quiet_cfg(detumble_s=100.0))
    wmax = sim.vehicle.rw_rpm_max * 2.0 * np.pi / 60.0
    sim.wheels.omega[:] = wmax * 0.99
    tau, _h = sim.wheels.apply(np.array([sim.vehicle.rw_u_max] * 3), sim.dt)
    del tau
    assert bool(sim.wheels.saturated().any())
    fr = sim.snapshot()
    assert fr.rw_any_sat
    assert fr.rw_frac is not None and max(fr.rw_frac) > 0.9
    sim.reset_wheels()
    assert float(np.linalg.norm(sim.wheels.omega)) < 1e-12
    assert not bool(sim.wheels.saturated().any())


def test_sensor_noise_toggle_and_pause():
    sim = AdcsSimulation(_quiet_cfg())
    assert sim.sensors.enabled is False
    handle_key(sim, "i", True)
    assert sim.sensors.enabled is True
    t0 = sim.t
    handle_key(sim, "p", True)
    assert sim.paused
    sim.step()
    assert abs(sim.t - t0) < 1e-12
    handle_key(sim, "p", True)
    sim.step()
    assert sim.t > t0


def test_reset_demo_returns_to_auto_tumble():
    sim = AdcsSimulation(_quiet_cfg(detumble_s=30.0))
    sim.run(duration_s=2.0, log_hz=2.0)
    sim.set_mode(Mode.NADIR)
    sim.omega = np.array([4.0, 4.0, 4.0])
    apply_input(sim, {"type": "reset"})
    assert sim.mode_source is ModeSource.AUTO
    assert sim.mode is Mode.DETUMBLE
    assert sim.t < 1e-9
    assert float(np.linalg.norm(sim.wheels.omega)) < 1e-12


def test_commands_camera_and_torque_level():
    sim = AdcsSimulation(_quiet_cfg())
    r = apply_input(sim, {"type": "camera", "preset": "limb"})
    assert r.camera == "limb"
    assert sim.camera_preset == "limb"
    apply_input(sim, {"type": "torque_level", "level": "hard"})
    assert sim.user.level == "hard"
    handle_key(sim, "[", True)
    assert sim.user.level == "med"
    apply_input(sim, {"type": "mode", "mode": "SUN_HOLD"})
    assert sim.mode is Mode.SUN_HOLD


if __name__ == "__main__":
    test_sun_point_pd_reduces_error()
    print("ok sun-point pd")
    test_sun_hold_reduces_sun_error()
    print("ok sun hold")
    test_rate_hold_keeps_commanded_rate()
    print("ok rate hold")
    test_nadir_lite_reduces_nadir_error()
    print("ok nadir")
    test_auto_then_manual_then_auto()
    print("ok auto/manual")
    test_rw_speed_saturation_flags()
    print("ok rw sat")
    test_sensor_noise_toggle_and_pause()
    print("ok noise/pause")
    test_reset_demo_returns_to_auto_tumble()
    print("ok reset")
    test_commands_camera_and_torque_level()
    print("ok commands")
    print("ALL PASS")
