"""Magnetorquer momentum dump + 1–6 hold/release (no key-repeat latch)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.commands import handle_key
from adcs_sim.constants import DemoConfig, Mode
from adcs_sim.simulation import AdcsSimulation


def _cfg(**kw) -> DemoConfig:
    base = dict(engine="pd", sensor_noise=False, scripted_tumble_s=None, seed=3, auto_modes=False)
    base.update(kw)
    return DemoConfig(**base)


def test_key_repeat_does_not_latch_torque():
    sim = AdcsSimulation(_cfg(detumble_s=100.0))
    sim.set_mode(Mode.DETUMBLE)
    handle_key(sim, "1", True)
    for _ in range(80):
        handle_key(sim, "1", True)
    assert float(sim.user.held[0]) == 1.0
    assert float(np.linalg.norm(sim.user.held[1:])) == 0.0
    handle_key(sim, "1", False)
    assert float(np.linalg.norm(sim.user.held)) == 0.0
    tau = sim.user.torque_body()
    assert float(np.linalg.norm(tau)) < 1e-12


def test_hold_then_release_clears_user_torque():
    sim = AdcsSimulation(_cfg(detumble_s=100.0))
    sim.set_mode(Mode.DETUMBLE)
    handle_key(sim, "2", True)
    sim.run(duration_s=0.4, log_hz=10.0)
    assert sim.user.active()
    handle_key(sim, "2", False)
    sim.step()
    assert float(np.linalg.norm(sim.user.held)) == 0.0
    assert float(np.linalg.norm(sim.user.last_tau)) < 1e-12


def test_mtq_dumps_saturated_wheels():
    sim = AdcsSimulation(_cfg(detumble_s=200.0))
    sim.set_mode(Mode.DETUMBLE)
    sim.omega[:] = 0.0
    wmax = sim.vehicle.rw_rpm_max * 2.0 * np.pi / 60.0
    sim.wheels.omega[:] = 0.96 * wmax
    h0 = float(np.linalg.norm(sim.wheels.momentum()))
    sim.run(duration_s=18.0, log_hz=2.0)
    h1 = float(np.linalg.norm(sim.wheels.momentum()))
    assert sim.snapshot().mtq_dumping or h1 < 0.45 * h0
    assert h1 < 0.65 * h0


def test_hold_1_then_mtq_recovers():
    sim = AdcsSimulation(_cfg(detumble_s=200.0))
    sim.set_mode(Mode.DETUMBLE)
    sim.omega[:] = 0.0
    sim.wheels.reset()
    handle_key(sim, "1", True)
    sim.run(duration_s=4.0, log_hz=5.0)
    handle_key(sim, "1", False)
    mid = sim.snapshot()
    assert mid.omega_norm_dps > 40.0
    sim.run(duration_s=22.0, log_hz=2.0)
    end = sim.snapshot()
    assert end.omega_norm_dps < 0.35 * mid.omega_norm_dps
    assert not end.rw_any_sat
    assert max(end.rw_frac or [1.0]) < 0.70


def test_esc_reset_clears_mtq_and_wheels():
    sim = AdcsSimulation(_cfg())
    sim.wheels.omega[:] = 50.0
    sim.mtq.dumping = True
    sim.mtq.m[:] = 3.0
    handle_key(sim, "escape", True)
    assert float(np.linalg.norm(sim.wheels.omega)) < 1e-12
    assert float(np.linalg.norm(sim.mtq.m)) < 1e-12
    assert not sim.mtq.dumping
    assert sim.t < 1e-9
