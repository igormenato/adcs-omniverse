"""Quaternion (scalar-first), MRP, and DCM helpers backed by Basilisk RigidBodyKinematics."""

from __future__ import annotations

import numpy as np
from Basilisk.utilities import RigidBodyKinematics as rbk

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
    return np.asarray(
        rbk.addEP(
            np.asarray(q1, dtype=float).reshape(4),
            np.asarray(q2, dtype=float).reshape(4),
        ),
        dtype=float,
    )


def quat_conj(q: np.ndarray) -> np.ndarray:
    return np.array([q[0], -q[1], -q[2], -q[3]])


def dcm_bn(q: np.ndarray) -> np.ndarray:
    """Rotation matrix mapping inertial vectors to body (v_b = C_BN @ v_n)."""
    return np.asarray(rbk.EP2C(quat_normalize(q)), dtype=float)


def dcm_nb(q: np.ndarray) -> np.ndarray:
    """Rotation matrix mapping body vectors to inertial (v_n = C_NB @ v_b)."""
    return dcm_bn(q).T


def rotate_n_to_b(q: np.ndarray, v_n: np.ndarray) -> np.ndarray:
    return dcm_bn(q) @ v_n


def rotate_b_to_n(q: np.ndarray, v_b: np.ndarray) -> np.ndarray:
    return dcm_nb(q) @ v_b


def quat_to_mrp(q: np.ndarray) -> np.ndarray:
    return np.asarray(rbk.EP2MRP(quat_normalize(q)), dtype=float)


def quat_from_mrp(sigma: np.ndarray) -> np.ndarray:
    """MRP (sigma) to scalar-first quaternion."""
    s = np.asarray(sigma, dtype=float).reshape(3)
    return quat_normalize(np.asarray(rbk.MRP2EP(s), dtype=float))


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
