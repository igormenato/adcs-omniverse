"""Sensor geometry & sample dataclass (measurements produced by Basilisk sensors)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

CSS_FACES = [
    np.array([1.0, 0.0, 0.0]),
    np.array([-1.0, 0.0, 0.0]),
    np.array([0.0, 1.0, 0.0]),
    np.array([0.0, -1.0, 0.0]),
    np.array([0.0, 0.0, 1.0]),
    np.array([0.0, 0.0, -1.0]),
]


@dataclass
class SensorSample:
    omega_b: np.ndarray
    b_b: np.ndarray
    sun_b: np.ndarray
    css: np.ndarray
    r_eci: np.ndarray
    v_eci: np.ndarray
    sun_valid: bool
    nadir_b: np.ndarray
