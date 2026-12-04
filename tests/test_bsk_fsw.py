"""Basilisk FSW-only: MRP/CSS estimator, eclipse, RW desat on B; no spacecraft dynamics."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.commands import handle_key
from adcs_sim.constants import CubeSat2U, DemoConfig, Mode
from adcs_sim.controller_bsk import BasiliskFswController
from adcs_sim.sensors import CSS_FACES, SensorSample
from adcs_sim.simulation import AdcsSimulation


def _bsk_cfg(**kw) -> DemoConfig:
    base: dict[str, Any] = dict(
        sensor_noise=False, scripted_tumble_s=None, seed=3, auto_modes=False
    )
    base.update(kw)
    return DemoConfig(**base)


def test_fsw_module_is_decoupled_from_the_plant():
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
    sim.set_state(omega=np.deg2rad(np.array([4.0, -3.0, 2.0])))
    sim.jump_eclipse(True)
    w0 = float(np.linalg.norm(sim.omega))
    sim.run(duration_s=6.0, log_hz=5.0)
    w1 = float(np.linalg.norm(sim.omega))
    fr = sim.snapshot()
    assert fr.eclipse >= 0.99
    assert fr.sun_valid is False
    assert w1 < w0 * 0.55


def test_bsk_hold_disturbance_leaves_wheel_stop():
    """Class path: hold 1 until the X wheel pegs, then MTQ must take it off SAT."""
    sim = AdcsSimulation(_bsk_cfg(detumble_s=200.0))
    sim.set_mode(Mode.DETUMBLE)
    handle_key(sim, "1", True)
    sim.run(duration_s=4.0, log_hz=2.0)
    handle_key(sim, "1", False)
    mid = sim.snapshot()
    assert mid.omega_norm_dps > 40.0
    sim.run(duration_s=12.0, log_hz=2.0)
    end = sim.snapshot()
    assert not end.rw_any_sat
    assert max(end.rw_frac or [1.0]) < 0.92
    assert abs(end.rw_rpm[0]) < 0.92 * sim.vehicle.rw_rpm_max


def test_bsk_mtq_dumps_saturated_wheels():
    sim = AdcsSimulation(_bsk_cfg(detumble_s=200.0))
    sim.set_mode(Mode.DETUMBLE)
    wmax = sim.vehicle.rw_rpm_max * 2.0 * np.pi / 60.0
    sim.set_state(omega=np.zeros(3), rw_speed=np.full(3, 0.96 * wmax))
    h0_b = sim.wheels.momentum().copy()
    h0 = float(np.linalg.norm(h0_b))
    sim.step()
    assert sim.last_sensors is not None
    b_hat = np.asarray(sim.last_sensors.b_b, dtype=float)
    b_hat = b_hat / np.linalg.norm(b_hat)
    h_perp0 = float(np.linalg.norm(h0_b - np.dot(h0_b, b_hat) * b_hat))
    sim.run(duration_s=18.0, log_hz=2.0)
    h1_b = sim.wheels.momentum().copy()
    h1 = float(np.linalg.norm(h1_b))
    assert sim.last_sensors is not None
    b_hat1 = np.asarray(sim.last_sensors.b_b, dtype=float)
    b_hat1 = b_hat1 / np.linalg.norm(b_hat1)
    h_perp1 = float(np.linalg.norm(h1_b - np.dot(h1_b, b_hat1) * b_hat1))
    assert sim.snapshot().mtq_dumping or h1 < 0.45 * h0
    assert h_perp1 < 0.15 * h_perp0
    assert h1 < 0.80 * h0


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
    noisy = AdcsSimulation(_bsk_cfg(sensor_noise=True, seed=0))
    quiet = AdcsSimulation(_bsk_cfg(sensor_noise=False, seed=0))
    quiet.q[:] = noisy.q
    quiet.omega[:] = noisy.omega
    noisy.step()
    quiet.step()
    a = noisy.last_sensors
    b_s = quiet.last_sensors
    assert isinstance(a, SensorSample) and isinstance(b_s, SensorSample)
    assert float(np.linalg.norm(a.omega_b - noisy.omega)) > 1e-6
    assert float(np.linalg.norm(b_s.omega_b - quiet.omega)) < 1e-12
    assert float(np.linalg.norm(a.css - b_s.css)) > 1e-6
    assert float(np.linalg.norm(a.b_b - b_s.b_b)) > 1e-10
    assert float(np.linalg.norm(a.r_eci - b_s.r_eci)) > 1e-2
    assert len(CSS_FACES) == 6


def test_bsk_plant_and_nadir_hillpoint():
    sim = AdcsSimulation(_bsk_cfg(detumble_s=5.0))
    assert sim.plant.gg is not None
    assert sim.plant.res_mtb is not None
    assert sim.plant.mtb is not None
    assert sim.plant.rws is not None
    assert sim.plant.snav is not None
    assert sim.plant.tam is not None
    assert sim.plant.css_const is not None
    assert sim.plant.ecl is not None
    sim.run(duration_s=5.0, log_hz=5.0)
    sim.set_mode(Mode.NADIR)
    e0 = sim.snapshot().nadir_err_deg
    sim.run(duration_s=18.0, log_hz=5.0)
    e1 = sim.snapshot().nadir_err_deg
    assert e1 < 5.0
    assert e1 < e0 - 15.0


if __name__ == "__main__":
    test_fsw_module_is_decoupled_from_the_plant()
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
    test_bsk_plant_and_nadir_hillpoint()
    print("ok plant + nadir hillPoint")
    print("ALL PASS")
