"""Interactive user torque: keys 1–6 / T, optional Shift-drag, plus tumble impulse."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from adcs_sim.camera import frame_for_preset
from adcs_sim.constants import TORQUE_LEVELS, TUMBLE_IMPULSE_DPS, USER_TORQUE_NM
from adcs_sim.math_so3 import normalize, rotate_n_to_b


# Keyboard map shared with Isaac overlay and the web HUD.
# Hold 1/2/3 → +X/+Y/+Z body torque; 4/5/6 → negative; T → random tumble.
KEY_PLUS = {"1": 0, "2": 1, "3": 2}
KEY_MINUS = {"4": 0, "5": 1, "6": 2}

_PULSE_STEPS = 40  # ~0.4 s at 100 Hz


@dataclass
class UserDisturbance:
    torque_nm: float = USER_TORQUE_NM
    tumble_dps: float = TUMBLE_IMPULSE_DPS
    level: str = "med"
    held: np.ndarray = field(default_factory=lambda: np.zeros(3))
    drag: np.ndarray = field(default_factory=lambda: np.zeros(3))
    impulse_omega: np.ndarray = field(default_factory=lambda: np.zeros(3))
    last_tau: np.ndarray = field(default_factory=lambda: np.zeros(3))
    _pulse_left: int = 0
    _pulse_axis: int = 1
    _pulse_sign: float = 1.0

    def set_level(self, name: str) -> None:
        key = (name or "med").lower()
        if key not in TORQUE_LEVELS:
            key = "med"
        self.level = key
        self.torque_nm = float(TORQUE_LEVELS[key])

    def set_held_axis(self, axis: int, sign: float) -> None:
        if 0 <= axis <= 2:
            self.held[axis] = float(np.clip(sign, -1.0, 1.0))

    def apply_key(self, key: str, pressed: bool) -> None:
        k = key.lower()
        if k in KEY_PLUS:
            self.held[KEY_PLUS[k]] = 1.0 if pressed else 0.0
        elif k in KEY_MINUS:
            self.held[KEY_MINUS[k]] = -1.0 if pressed else 0.0

    def set_drag(self, body_vec) -> None:
        v = np.asarray(body_vec, dtype=float).reshape(3)
        n = float(np.linalg.norm(v))
        if n < 1e-9:
            self.drag[:] = 0.0
            return
        scale = min(n, 1.0)
        self.drag = (v / n) * scale

    def clear_drag(self) -> None:
        self.drag[:] = 0.0
        if float(np.linalg.norm(self.held)) < 1e-9 and self._pulse_left == 0:
            self.last_tau[:] = 0.0

    def pulse_axis(self, axis: int = 1, sign: float = 1.0, steps: int = _PULSE_STEPS) -> None:
        self._pulse_axis = int(np.clip(axis, 0, 2))
        self._pulse_sign = 1.0 if sign >= 0.0 else -1.0
        self._pulse_left = max(1, int(steps))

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
        held = self.held.copy()
        if self._pulse_left > 0:
            held[self._pulse_axis] = self._pulse_sign
            self._pulse_left -= 1
        cmd = held + self.drag
        n = float(np.linalg.norm(cmd))
        if n > 1.0:
            cmd = cmd / n
        tau = cmd * self.torque_nm
        self.last_tau = tau.copy()
        return tau

    def active(self) -> bool:
        return bool(
            np.linalg.norm(self.last_tau) > 1e-9
            or np.linalg.norm(self.held) > 0.0
            or np.linalg.norm(self.drag) > 0.0
            or self._pulse_left > 0
        )

    def held_axes(self) -> list[str]:
        names = []
        labels = ("+X", "+Y", "+Z")
        neg = ("−X", "−Y", "−Z")
        for i, v in enumerate(self.held):
            if v > 0.5:
                names.append(labels[i])
            elif v < -0.5:
                names.append(neg[i])
        if self._pulse_left > 0:
            tag = labels[self._pulse_axis] if self._pulse_sign > 0 else neg[self._pulse_axis]
            if tag not in names:
                names.append(tag)
        if float(np.linalg.norm(self.drag)) > 0.12:
            names.append("shift-drag")
        return names


def screen_drag_to_body(
    dx: float,
    dy: float,
    q: np.ndarray,
    camera_preset: str,
    sun_eci: np.ndarray | None = None,
) -> np.ndarray:
    """Map pointer delta (right, up) to a body-frame torque direction.

    Drag right → torque about camera-up (CubeSat spins with the pointer).
    """
    eye, target = frame_for_preset(camera_preset, sun_eci)
    fwd = normalize(np.asarray(target, dtype=float) - np.asarray(eye, dtype=float))
    world_up = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(fwd, world_up))) > 0.95:
        world_up = np.array([0.0, 1.0, 0.0])
    right = normalize(np.cross(fwd, world_up))
    up = normalize(np.cross(right, fwd))
    tau_world = up * float(dx) - right * float(dy)
    return rotate_n_to_b(q, tau_world)
