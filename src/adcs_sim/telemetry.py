"""Snapshot + CSV/JSON helpers for HUD, plots, and the web visualizer."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from adcs_sim.constants import Mode
from adcs_sim.math_so3 import dcm_bn, rotate_n_to_b


@dataclass
class Frame:
    t: float
    mode: str
    engine: str
    q: list[float]
    omega_dps: list[float]
    rw_rpm: list[float]
    sun_err_deg: float
    sun_b: list[float]
    b_b: list[float]
    r_eci_km: list[float]
    tau_user: list[float]
    tau_rw: list[float]
    omega_norm_dps: float
    user_active: bool


def sun_error_deg(q: np.ndarray, sun_eci: np.ndarray, sun_cmd: np.ndarray) -> float:
    sun_b = rotate_n_to_b(q, sun_eci)
    c = float(np.clip(np.dot(sun_b / (np.linalg.norm(sun_b) + 1e-15), sun_cmd), -1.0, 1.0))
    return float(np.degrees(np.arccos(c)))


def make_frame(
    t: float,
    mode: Mode,
    engine: str,
    q: np.ndarray,
    omega: np.ndarray,
    rw_rpm: np.ndarray,
    sun_eci: np.ndarray,
    b_eci: np.ndarray,
    r_eci: np.ndarray,
    sun_cmd: np.ndarray,
    tau_user: np.ndarray,
    tau_rw: np.ndarray,
    user_active: bool,
) -> Frame:
    cbn = dcm_bn(q)
    return Frame(
        t=float(t),
        mode=mode.value,
        engine=engine,
        q=np.asarray(q, dtype=float).reshape(4).tolist(),
        omega_dps=np.degrees(omega).tolist(),
        rw_rpm=np.asarray(rw_rpm, dtype=float).reshape(3).tolist(),
        sun_err_deg=sun_error_deg(q, sun_eci, sun_cmd),
        sun_b=(cbn @ sun_eci).tolist(),
        b_b=(cbn @ b_eci).tolist(),
        r_eci_km=(np.asarray(r_eci) / 1000.0).tolist(),
        tau_user=np.asarray(tau_user, dtype=float).reshape(3).tolist(),
        tau_rw=np.asarray(tau_rw, dtype=float).reshape(3).tolist(),
        omega_norm_dps=float(np.linalg.norm(np.degrees(omega))),
        user_active=bool(user_active),
    )


def dump_json(frames: list[Frame], path: Path, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"meta": meta, "frames": [asdict(f) for f in frames]}
    path.write_text(json.dumps(payload), encoding="utf-8")


def dump_csv(frames: list[Frame], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = [
        "t",
        "mode",
        "engine",
        "wx_dps",
        "wy_dps",
        "wz_dps",
        "rpm_x",
        "rpm_y",
        "rpm_z",
        "sun_err_deg",
        "tau_user_x",
        "tau_user_y",
        "tau_user_z",
    ]
    lines = [",".join(cols)]
    for f in frames:
        lines.append(
            ",".join(
                [
                    f"{f.t:.3f}",
                    f.mode,
                    f.engine,
                    f"{f.omega_dps[0]:.4f}",
                    f"{f.omega_dps[1]:.4f}",
                    f"{f.omega_dps[2]:.4f}",
                    f"{f.rw_rpm[0]:.2f}",
                    f"{f.rw_rpm[1]:.2f}",
                    f"{f.rw_rpm[2]:.2f}",
                    f"{f.sun_err_deg:.3f}",
                    f"{f.tau_user[0]:.5f}",
                    f"{f.tau_user[1]:.5f}",
                    f"{f.tau_user[2]:.5f}",
                ]
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
