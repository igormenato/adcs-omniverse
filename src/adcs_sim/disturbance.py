"""Interactive user torque: keys 1/2/3 (and 4/5/6) plus random tumble impulse."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from adcs_sim.constants import TUMBLE_IMPULSE_DPS, USER_TORQUE_NM
from adcs_sim.math_so3 import normalize


# Keyboard map shared with Isaac overlay and the web HUD.
# Hold 1/2/3 → +X/+Y/+Z body torque; 4/5/6 → negative; T → random tumble.
KEY_PLUS = {"1": 0, "2": 1, "3": 2}
KEY_MINUS = {"4": 0, "5": 1, "6": 2}


@dataclass
class UserDisturbance:
    torque_nm: float = USER_TORQUE_NM
    tumble_dps: float = TUMBLE_IMPULSE_DPS
    held: np.ndarray = field(default_factory=lambda: np.zeros(3))
    impulse_omega: np.ndarray = field(default_factory=lambda: np.zeros(3))
    last_tau: np.ndarray = field(default_factory=lambda: np.zeros(3))

    def set_held_axis(self, axis: int, sign: float) -> None:
        if 0 <= axis <= 2:
            self.held[axis] = float(np.clip(sign, -1.0, 1.0))

    def apply_key(self, key: str, pressed: bool) -> None:
        k = key.lower()
        if k in KEY_PLUS:
            self.held[KEY_PLUS[k]] = 1.0 if pressed else 0.0
        elif k in KEY_MINUS:
            self.held[KEY_MINUS[k]] = -1.0 if pressed else 0.0

    def request_tumble(self, rng: np.random.Generator) -> None:
        vec = rng.normal(0.0, 1.0, size=3)
        vec = normalize(vec)
        if np.linalg.norm(vec) < 1e-9:
            vec = np.array([1.0, 0.0, 0.0])
        self.impulse_omega = self.impulse_omega + vec * np.deg2rad(self.tumble_dps)

    def pop_omega_impulse(self) -> np.ndarray:
        dw = self.impulse_omega.copy()
        self.impulse_omega[:] = 0.0
        return dw

    def torque_body(self) -> np.ndarray:
        tau = self.held * self.torque_nm
        self.last_tau = tau.copy()
        return tau

    def active(self) -> bool:
        return bool(np.linalg.norm(self.last_tau) > 1e-9 or np.linalg.norm(self.held) > 0.0)
