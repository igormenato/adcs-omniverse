"""Closed-loop: detumble kills rates; sun-point reduces sun error; PD fallback works."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.constants import DemoConfig, Mode
from adcs_sim.simulation import AdcsSimulation


def test_detumble_reduces_rate_pd():
    cfg = DemoConfig(engine="pd", detumble_s=40.0, duration_s=25.0, sensor_noise=False, scripted_tumble_s=None)
    sim = AdcsSimulation(cfg)
    w0 = float(np.linalg.norm(sim.omega))
    sim.run(duration_s=20.0, log_hz=5.0)
    w1 = float(np.linalg.norm(sim.omega))
    assert sim.engine_name == "pd"
    assert w1 < 0.4 * w0


def test_sun_point_reduces_error_auto():
    cfg = DemoConfig(engine="auto", detumble_s=8.0, duration_s=28.0, sensor_noise=False, scripted_tumble_s=None, seed=3)
    sim = AdcsSimulation(cfg)
    frames = sim.run(duration_s=28.0, log_hz=5.0)
    mid = [f.sun_err_deg for f in frames if 8.0 <= f.t <= 10.0]
    end = [f.sun_err_deg for f in frames if f.t >= 24.0]
    assert mid and end
    assert float(np.mean(end)) < float(np.mean(mid)) - 5.0
    assert sim.mode is Mode.SUN_POINT


def test_user_tumble_then_reject_pd():
    cfg = DemoConfig(engine="pd", detumble_s=100.0, duration_s=12.0, sensor_noise=False, scripted_tumble_s=None)
    sim = AdcsSimulation(cfg)
    sim.run(duration_s=4.0, log_hz=5.0)
    w_before = float(np.linalg.norm(sim.omega))
    sim.user.request_tumble(sim.rng)
    sim.step()
    w_hit = float(np.linalg.norm(sim.omega))
    sim.run(duration_s=6.0, log_hz=5.0)
    w_after = float(np.linalg.norm(sim.omega))
    assert w_hit > w_before + np.deg2rad(8.0)
    assert w_after < 0.6 * w_hit


if __name__ == "__main__":
    test_detumble_reduces_rate_pd()
    print("ok detumble pd")
    test_sun_point_reduces_error_auto()
    print("ok sun-point auto")
    test_user_tumble_then_reject_pd()
    print("ok tumble reject")
    print("ALL PASS")
