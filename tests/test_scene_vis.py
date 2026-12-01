"""Viewport Sun helpers — visual scale. Eclipse geometry is shared with CSS."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.camera import frame_for_preset, sun_disk_frame
from adcs_sim.constants import R_EARTH
from adcs_sim.environment import sun_eci
from adcs_sim.math_so3 import normalize
from adcs_sim.orbit import rv_eci
from adcs_sim.scene_vis import SUN_DISTANCE_VIS, eclipse_fraction, sun_visual_pos
from adcs_sim.simulation import AdcsSimulation
from adcs_sim.constants import DemoConfig


def test_dayside_is_not_eclipse():
    r = np.array([R_EARTH + 500e3, 0.0, 0.0])
    sun = np.array([1.0, 0.0, 0.0])
    assert eclipse_fraction(r, sun) == 0.0


def test_umbra_when_earth_blocks_sun():
    r = np.array([-(R_EARTH + 500e3), 0.0, 0.0])
    sun = np.array([1.0, 0.0, 0.0])
    assert eclipse_fraction(r, sun) == 1.0


def test_penumbra_soft_edge():
    r = np.array([-(R_EARTH + 500e3), R_EARTH - 20e3, 0.0])
    sun = np.array([1.0, 0.0, 0.0])
    frac = eclipse_fraction(r, sun)
    assert 0.0 < frac < 1.0


def test_sun_disk_frame_looks_at_sun():
    sun = normalize(np.array([1.0, 0.15, 0.05]))
    eye, target = sun_disk_frame(sun)
    look = np.array(target) - np.array(eye)
    assert float(np.dot(normalize(look), sun)) > 0.85
    to_sat = -np.array(eye)
    # CubeSat at the origin must stay inside a 48° FOV (half-angle 24°).
    assert float(np.dot(normalize(look), normalize(to_sat))) > np.cos(np.deg2rad(24.0))
    eye2, tgt2 = frame_for_preset("sun", sun)
    assert eye2 == eye and tgt2 == target
    chase_eye, chase_tgt = frame_for_preset("chase", sun)
    assert chase_tgt == (0.0, 0.0, 0.0)
    assert chase_eye[0] > 0.0


def test_visual_sun_stays_beyond_earth():
    pos = sun_visual_pos(np.array([1.0, 0.0, 0.0]))
    assert abs(float(np.linalg.norm(pos)) - SUN_DISTANCE_VIS) < 1e-9


def test_demo_window_does_not_change_adcs_sun():
    """Lighting helpers must not alter closed-loop sun / rates."""
    cfg = DemoConfig(engine="pd", duration_s=2.0, sensor_noise=False, scripted_tumble_s=None)
    sim = AdcsSimulation(cfg)
    q0 = sim.q.copy()
    w0 = sim.omega.copy()
    sun0 = sun_eci(0.0)
    r0, _ = rv_eci(0.0)
    _ = eclipse_fraction(r0, sun0)
    _ = sun_disk_frame(sun0)
    assert np.allclose(sim.q, q0)
    assert np.allclose(sim.omega, w0)
    assert np.allclose(sun_eci(0.0), sun0)


if __name__ == "__main__":
    test_dayside_is_not_eclipse()
    test_umbra_when_earth_blocks_sun()
    test_penumbra_soft_edge()
    test_sun_disk_frame_looks_at_sun()
    test_visual_sun_stays_beyond_earth()
    test_demo_window_does_not_change_adcs_sun()
    print("ok scene_vis")
