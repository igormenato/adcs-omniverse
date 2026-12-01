"""Quaternion (scalar-first), MRP, and DCM helpers."""

from __future__ import annotations

import numpy as np

EPS = 1e-15


def normalize(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    if n < EPS:
        return np.zeros_like(v)
    return v / n


def wrap_pi(a: float) -> float:
    return float((a + np.pi) % (2.0 * np.pi) - np.pi)


def quat_normalize(q: np.ndarray) -> np.ndarray:
    q = np.asarray(q, dtype=float).reshape(4)
    n = float(np.linalg.norm(q))
    if n < EPS:
        return np.array([1.0, 0.0, 0.0, 0.0])
    if q[0] < 0.0:
        q = -q
        n = float(np.linalg.norm(q))
    return q / n


def quat_mul(q1: np.ndarray, q2: np.ndarray) -> np.ndarray:
    w1, x1, y1, z1 = q1
    w2, x2, y2, z2 = q2
    return np.array(
        [
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        ]
    )


def quat_conj(q: np.ndarray) -> np.ndarray:
    return np.array([q[0], -q[1], -q[2], -q[3]])


def dcm_nb(q: np.ndarray) -> np.ndarray:
    """Rotation matrix mapping body vectors to inertial (v_n = C_NB @ v_b)."""
    w, x, y, z = quat_normalize(q)
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
        ]
    )


def dcm_bn(q: np.ndarray) -> np.ndarray:
    return dcm_nb(q).T


def rotate_n_to_b(q: np.ndarray, v_n: np.ndarray) -> np.ndarray:
    return dcm_bn(q) @ v_n


def rotate_b_to_n(q: np.ndarray, v_b: np.ndarray) -> np.ndarray:
    return dcm_nb(q) @ v_b


def quat_from_omega_dt(q: np.ndarray, omega_b: np.ndarray, dt: float) -> np.ndarray:
    """First-order quaternion integration, body-rate omega (rad/s)."""
    wx, wy, wz = omega_b
    omega_mat = np.array(
        [
            [0.0, -wx, -wy, -wz],
            [wx, 0.0, wz, -wy],
            [wy, -wz, 0.0, wx],
            [wz, wy, -wx, 0.0],
        ]
    )
    qn = q + 0.5 * dt * (omega_mat @ q)
    return quat_normalize(qn)


def quat_to_mrp(q: np.ndarray) -> np.ndarray:
    q = quat_normalize(q)
    w, x, y, z = q
    denom = 1.0 + w
    if abs(denom) < 1e-8:
        return np.array([x, y, z], dtype=float)
    return np.array([x, y, z], dtype=float) / denom


def angle_between(a: np.ndarray, b: np.ndarray) -> float:
    aa = normalize(a)
    bb = normalize(b)
    c = float(np.clip(np.dot(aa, bb), -1.0, 1.0))
    return float(np.arccos(c))


def look_rotation(direction: np.ndarray, up: np.ndarray = np.array([0.0, 1.0, 0.0])) -> np.ndarray:
    """Return 3x3 with column 2 along `direction` (Z+), for arrow meshes."""
    z = normalize(direction)
    if np.linalg.norm(z) < EPS:
        return np.eye(3)
    x = np.cross(up, z)
    if np.linalg.norm(x) < 1e-8:
        x = np.cross(np.array([1.0, 0.0, 0.0]), z)
    x = normalize(x)
    y = np.cross(z, x)
    return np.column_stack([x, y, z])
