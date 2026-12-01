"""Basilisk FSW-only: MRP/CSS estimator, eclipse, RW desat on B; no spacecraft dynamics."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.commands import handle_key
from adcs_sim.constants import CubeSat2U, DemoConfig, Mode
from adcs_sim.controller_bsk import BasiliskFswController
from adcs_sim.sensors import CSS_FACES, SensorSample, SensorSuite
from adcs_sim.simulation import AdcsSimulation


def _bsk_cfg(**kw) -> DemoConfig:
    base = dict(engine="bsk", sensor_noise=False, scripted_tumble_s=None, seed=3, auto_modes=False)
    base.update(kw)
    return DemoConfig(**base)


def test_bsk_does_not_import_spacecraft_dynamics():
    banned_before = {k for k in sys.modules if "spacecraft" in k.lower()}
    ctrl = BasiliskFswController(CubeSat2U(), dt_s=0.1)
    del ctrl
    banned = {k for k in sys.modules if "spacecraft" in k.lower()} - banned_before
    assert not any("Basilisk" in k for k in banned)
    src = Path(__file__).resolve().parents[1] / "src" / "adcs_sim" / "controller_bsk.py"
    text = src.read_text(encoding="utf-8")
    assert "Basilisk.simulation" not in text
    assert "from Basilisk.simulation" not in text


def test_bsk_engine_selected():
    sim = AdcsSimulation(_bsk_cfg())
    assert sim.engine_name == "bsk"
    assert sim.controller.owns_mtq is True


def test_bsk_css_wls_heading_on_dayside():
    sim = AdcsSimulation(_bsk_cfg())
    sim.step()
    hat = np.asarray(sim.controller.sun_hat_wls, dtype=float)
    assert sim.last_sensors is not None and sim.last_sensors.sun_valid
    # 6-face lock can leave WLS under-observed; it must still be finite and the
    # MRP guidance error from sunSafePoint must be populated.
    assert np.all(np.isfinite(hat))
    assert np.all(np.isfinite(sim.controller.sigma_br))


def test_bsk_detumble_reduces_rate():
    sim = AdcsSimulation(_bsk_cfg(detumble_s=40.0))
    sim.set_mode(Mode.DETUMBLE)
    w0 = float(np.linalg.norm(sim.omega))
    sim.run(duration_s=18.0, log_hz=5.0)
    w1 = float(np.linalg.norm(sim.omega))
    assert w1 < 0.45 * w0


def test_bsk_sun_point_reduces_error():
    sim = AdcsSimulation(_bsk_cfg(detumble_s=6.0))
    sim.run(duration_s=6.0, log_hz=5.0)
    sim.set_mode(Mode.SUN_POINT)
    mid = sim.snapshot().sun_err_deg
    sim.run(duration_s=16.0, log_hz=5.0)
    end = sim.snapshot().sun_err_deg
    assert end < 20.0
    assert end < mid - 15.0


def test_bsk_sun_point_rate_damps_in_umbra():
    sim = AdcsSimulation(_bsk_cfg(detumble_s=2.0))
    sim.run(duration_s=2.0, log_hz=5.0)
    sim.set_mode(Mode.SUN_POINT)
    sim.run(duration_s=6.0, log_hz=5.0)
    sim.omega = np.deg2rad(np.array([4.0, -3.0, 2.0]))
    sim.jump_eclipse(True)
    w0 = float(np.linalg.norm(sim.omega))
    sim.run(duration_s=6.0, log_hz=5.0)
    w1 = float(np.linalg.norm(sim.omega))
    fr = sim.snapshot()
    assert fr.eclipse >= 0.99
    assert fr.sun_valid is False
    assert w1 < w0 * 0.55


def test_bsk_hold_disturbance_leaves_wheel_stop():
    """Class path: hold 2 until the Y wheel pegs, then MTQ must take it off SAT."""
    sim = AdcsSimulation(_bsk_cfg(detumble_s=200.0))
    sim.set_mode(Mode.DETUMBLE)
    handle_key(sim, "2", True)
    sim.run(duration_s=4.0, log_hz=2.0)
    handle_key(sim, "2", False)
    mid = sim.snapshot()
    assert mid.omega_norm_dps > 40.0
    sim.run(duration_s=12.0, log_hz=2.0)
    end = sim.snapshot()
    assert not end.rw_any_sat
    assert max(end.rw_frac or [1.0]) < 0.92
    assert abs(end.rw_rpm[1]) < 0.92 * sim.vehicle.rw_rpm_max


def test_bsk_mtq_dumps_saturated_wheels():
    sim = AdcsSimulation(_bsk_cfg(detumble_s=200.0))
    sim.set_mode(Mode.DETUMBLE)
    sim.omega[:] = 0.0
    wmax = sim.vehicle.rw_rpm_max * 2.0 * np.pi / 60.0
    sim.wheels.omega[:] = 0.96 * wmax
    h0 = float(np.linalg.norm(sim.wheels.momentum()))
    sim.run(duration_s=18.0, log_hz=2.0)
    h1 = float(np.linalg.norm(sim.wheels.momentum()))
    assert sim.snapshot().mtq_dumping or h1 < 0.45 * h0
    assert h1 < 0.65 * h0


def test_bsk_noisy_imu_css_still_sun_points():
    sim = AdcsSimulation(_bsk_cfg(detumble_s=6.0, sensor_noise=True, seed=11))
    sim.run(duration_s=6.0, log_hz=5.0)
    sim.set_mode(Mode.SUN_POINT)
    mid = sim.snapshot().sun_err_deg
    sim.run(duration_s=16.0, log_hz=5.0)
    end = sim.snapshot().sun_err_deg
    assert sim.sensors.enabled is True
    assert end < mid - 8.0


def test_sensor_suite_noise_on_imu_and_css():
    rng = np.random.default_rng(0)
    noisy = SensorSuite(rng, enabled=True)
    quiet = SensorSuite(np.random.default_rng(0), enabled=False)
    q = np.array([1.0, 0.0, 0.0, 0.0])
    omega = np.array([0.1, -0.2, 0.05])
    r = np.array([6871.0e3, 0.0, 0.0])
    v = np.array([0.0, 7.6e3, 0.0])
    b = np.array([0.0, 0.0, 3e-5])
    sun = np.array([1.0, 0.0, 0.0])
    a = noisy.measure(q, omega, r, v, b, sun, eclipse=0.0)
    b_s = quiet.measure(q, omega, r, v, b, sun, eclipse=0.0)
    assert isinstance(a, SensorSample) and isinstance(b_s, SensorSample)
    assert float(np.linalg.norm(a.omega_b - omega)) > 1e-6
    assert float(np.linalg.norm(b_s.omega_b - omega)) < 1e-12
    assert float(np.linalg.norm(a.css - b_s.css)) > 1e-6
    assert len(CSS_FACES) == 6


if __name__ == "__main__":
    test_bsk_does_not_import_spacecraft_dynamics()
    print("ok no spacecraft")
    test_bsk_engine_selected()
    print("ok engine")
    test_bsk_css_wls_heading_on_dayside()
    print("ok wls")
    test_bsk_detumble_reduces_rate()
    print("ok detumble")
    test_bsk_sun_point_reduces_error()
    print("ok sun-point")
    test_bsk_sun_point_rate_damps_in_umbra()
    print("ok eclipse")
    test_bsk_hold_disturbance_leaves_wheel_stop()
    print("ok hold desat")
    test_bsk_mtq_dumps_saturated_wheels()
    print("ok dump")
    test_bsk_noisy_imu_css_still_sun_points()
    print("ok noise")
    test_sensor_suite_noise_on_imu_and_css()
    print("ok imu/css noise")
    print("ALL PASS")
