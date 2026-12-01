"""Drop-in cubesat mesh discovery and 2U scaling."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.mesh import find_cubesat_mesh, scale_to_2u, unit_scale_from_longest


def test_priority_prefers_usd(tmp_path: Path | None = None):
    folder = ROOT / "assets"
    found = find_cubesat_mesh(ROOT)
    assert found is not None and found.stem.lower() == "cubesat"
    assert found.name == "cubesat.glb"
    assert 10_000 < found.stat().st_size < 2_000_000
    assert folder.is_dir()


def test_mm_becomes_2u():
    # 100 x 100 x 200 mm
    s = scale_to_2u([0, 0, 0], [100, 100, 200])
    assert abs(unit_scale_from_longest(200.0) - 0.001) < 1e-12
    longest_m = 200.0 * s
    assert 0.19 < longest_m < 0.21


def test_cm_becomes_2u():
    s = scale_to_2u([0, 0, 0], [10, 10, 20])
    assert abs(s - 0.01) < 1e-12


def test_meters_unchanged():
    s = scale_to_2u([-0.05, -0.05, -0.10], [0.05, 0.05, 0.10])
    assert abs(s - 1.0) < 1e-9


if __name__ == "__main__":
    test_priority_prefers_usd()
    test_mm_becomes_2u()
    test_cm_becomes_2u()
    test_meters_unchanged()
    print("ok mesh")
