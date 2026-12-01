"""Typical 2U suite: gyro/IMU, magnetometer, coarse sun sensors, GPS."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from adcs_sim.math_so3 import normalize, rotate_n_to_b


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


class SensorSuite:
    def __init__(self, rng: np.random.Generator, enabled: bool = True):
        self.rng = rng
        self.enabled = enabled
        self.gyro_bias = rng.normal(0.0, np.deg2rad(0.15), size=3) if enabled else np.zeros(3)

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = bool(enabled)
        if self.enabled and float(np.linalg.norm(self.gyro_bias)) < 1e-12:
            self.gyro_bias = self.rng.normal(0.0, np.deg2rad(0.15), size=3)

    def measure(
        self,
        q: np.ndarray,
        omega_b: np.ndarray,
        r_eci: np.ndarray,
        v_eci: np.ndarray,
        b_eci: np.ndarray,
        sun_eci: np.ndarray,
        eclipse: float = 0.0,
    ) -> SensorSample:
        sun_b_true = rotate_n_to_b(q, sun_eci)
        b_b_true = rotate_n_to_b(q, b_eci)
        nadir_true = rotate_n_to_b(q, -normalize(r_eci))
        illum = float(np.clip(1.0 - float(eclipse), 0.0, 1.0))
        if not self.enabled:
            css = illum * np.array([max(0.0, float(np.dot(sun_b_true, n))) for n in CSS_FACES])
            mag = float(np.linalg.norm(css))
            sun_valid = mag > 0.15 and illum > 0.5
            sun_b = normalize(sun_b_true) if sun_valid else np.zeros(3)
            return SensorSample(
                omega_b.copy(),
                b_b_true,
                sun_b,
                css,
                r_eci.copy(),
                v_eci.copy(),
                sun_valid,
                nadir_true.copy(),
            )

        omega = omega_b + self.gyro_bias + self.rng.normal(0.0, np.deg2rad(0.05), size=3)
        b_b = b_b_true + self.rng.normal(0.0, 2e-7, size=3)
        css = []
        for n in CSS_FACES:
            c = illum * max(0.0, float(np.dot(sun_b_true, n)))
            css.append(c + self.rng.normal(0.0, 0.02 * max(illum, 0.05)))
        css_a = np.clip(css, 0.0, None)
        sun_est = np.zeros(3)
        for c, n in zip(css_a, CSS_FACES):
            sun_est = sun_est + c * n
        mag = float(np.linalg.norm(sun_est))
        sun_valid = mag > 0.15 and illum > 0.5
        # Do not leak the true sun vector into FSW when CSS are dark.
        sun_b = normalize(sun_est) if sun_valid else np.zeros(3)
        r_n = r_eci + self.rng.normal(0.0, 8.0, size=3)
        v_n = v_eci + self.rng.normal(0.0, 0.05, size=3)
        nadir_b = rotate_n_to_b(q, -normalize(r_n))
        return SensorSample(omega, b_b, sun_b, css_a, r_n, v_n, sun_valid, nadir_b)
