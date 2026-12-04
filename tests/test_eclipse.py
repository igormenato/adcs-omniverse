"""Earth eclipse (CSS dark) + click/drag torque recovery + 2-min lesson."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.commands import apply_input, handle_key
from adcs_sim.constants import DemoConfig, Mode
from adcs_sim.hud_copy import keys_help_line
from adcs_sim.lesson import BEATS, LESSON_S, beat_at
from adcs_sim.simulation import AdcsSimulation


def _cfg(**kw) -> DemoConfig:
    base: dict[str, Any] = dict(sensor_noise=False, scripted_tumble_s=None, seed=3)
    base.update(kw)
    return DemoConfig(**base)


def test_dayside_css_valid():
    sim = AdcsSimulation(_cfg())
    sim.step()
    fr = sim.snapshot()
    assert fr.eclipse < 0.05
    assert fr.sun_valid is True
    assert sim.last_sensors is not None
    assert float(np.linalg.norm(sim.last_sensors.css)) > 0.2


def test_jump_eclipse_darkens_css():
    sim = AdcsSimulation(_cfg())
    sim.step()
    apply_input(sim, {"type": "eclipse", "umbra": True})
    sim.step()
    fr = sim.snapshot()
    assert fr.eclipse >= 0.99
    assert fr.sun_valid is False
    assert sim.last_sensors is not None
    assert float(np.linalg.norm(sim.last_sensors.css)) < 0.05
    apply_input(sim, {"type": "eclipse", "umbra": False})
    sim.step()
    day = sim.snapshot()
    assert day.eclipse < 0.05
    assert day.sun_valid is True


def test_key_e_toggles_eclipse():
    sim = AdcsSimulation(_cfg())
    sim.step()
    handle_key(sim, "e", True)
    sim.step()
    assert sim.snapshot().eclipse >= 0.99
    handle_key(sim, "e", True)
    sim.step()
    assert sim.snapshot().eclipse < 0.05


def test_sun_point_holds_rate_in_umbra():
    sim = AdcsSimulation(_cfg(detumble_s=2.0))
    sim.run(duration_s=2.0, log_hz=5.0)
    sim.set_mode(Mode.SUN_POINT)
    sim.run(duration_s=8.0, log_hz=5.0)
    sim.set_state(omega=np.deg2rad(np.array([4.0, -3.0, 2.0])))
    sim.jump_eclipse(True)
    w0 = float(np.linalg.norm(sim.omega))
    sim.run(duration_s=6.0, log_hz=5.0)
    w1 = float(np.linalg.norm(sim.omega))
    fr = sim.snapshot()
    assert fr.eclipse >= 0.99
    assert fr.sun_valid is False
    assert w1 < w0 * 0.55


def test_drag_torque_then_adcs_recovers():
    sim = AdcsSimulation(_cfg(detumble_s=100.0))
    sim.set_state(omega=np.zeros(3))
    sim.set_mode(Mode.DETUMBLE)
    apply_input(sim, {"type": "drag", "body": [0.0, 1.0, 0.0], "pressed": True})
    sim.run(duration_s=0.6, log_hz=10.0)
    mid = sim.snapshot()
    assert mid.user_active
    assert abs(mid.tau_user[1]) > 1e-4
    w_hit = float(np.linalg.norm(sim.omega))
    assert w_hit > np.deg2rad(2.0)
    apply_input(sim, {"type": "drag", "pressed": False})
    assert not sim.user.active()
    sim.run(duration_s=10.0, log_hz=5.0)
    w_end = float(np.linalg.norm(sim.omega))
    assert w_end < w_hit * 0.5
    assert w_end < np.deg2rad(8.0)


def test_keys_help_orbit_vs_torque():
    line = keys_help_line()
    assert "1–3" in line
    assert "M" in line
    assert "arraste" in line
    more = keys_help_line(more=True)
    assert "1–6" in more
    assert "Shift-arraste" in more


def test_lesson_beats_cover_two_minutes():
    assert abs(BEATS[-1].t1 - LESSON_S) < 1e-9
    assert len(BEATS) == 6
    i, beat = beat_at(0.0)
    assert i == 0
    assert "500 km" in beat.pt
    j, drag = beat_at(60.0)
    assert j == 3
    assert "1–3" in drag.pt
    k, ecl = beat_at(90.0)
    assert k == 4
    assert "Eclipse" in ecl.pt


def test_lesson_auto_jumps_eclipse():
    sim = AdcsSimulation(_cfg(detumble_s=200.0))
    apply_input(sim, {"type": "lesson", "on": True})
    assert sim.lesson_on
    # Skip to the eclipse beat without waiting 80 s of wall clock.
    sim.t = sim.lesson_t0 + 80.05
    sim.step()
    fr = sim.snapshot()
    assert fr.lesson_on
    assert fr.lesson_index == 5
    assert fr.eclipse >= 0.99
    handle_key(sim, "l", True)
    assert not sim.lesson_on


def test_reset_clears_eclipse_drag_lesson():
    sim = AdcsSimulation(_cfg())
    sim.jump_eclipse(True)
    apply_input(sim, {"type": "drag", "body": [1.0, 0.0, 0.0], "pressed": True})
    sim.start_lesson()
    apply_input(sim, {"type": "reset"})
    assert sim.nu0 == 0.0
    assert float(np.linalg.norm(sim.user.drag)) < 1e-12
    assert not sim.lesson_on
    assert sim.camera_preset == "chase"
    sim.step()
    assert sim.snapshot().eclipse < 0.05


if __name__ == "__main__":
    test_dayside_css_valid()
    print("ok dayside")
    test_jump_eclipse_darkens_css()
    print("ok eclipse css")
    test_key_e_toggles_eclipse()
    print("ok key e")
    test_sun_point_holds_rate_in_umbra()
    print("ok umbra hold")
    test_drag_torque_then_adcs_recovers()
    print("ok drag recover")
    test_keys_help_orbit_vs_torque()
    print("ok keys help")
    test_lesson_beats_cover_two_minutes()
    print("ok lesson copy")
    test_lesson_auto_jumps_eclipse()
    print("ok lesson eclipse")
    test_reset_clears_eclipse_drag_lesson()
    print("ok reset")
    print("ALL PASS")
