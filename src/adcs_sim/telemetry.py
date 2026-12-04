"""Snapshot + CSV/JSON helpers for HUD, plots, and the web visualizer."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from adcs_sim.constants import RW_RPM_MAX, Mode, ModeSource
from adcs_sim.environment import eclipse_fraction
from adcs_sim.hud_copy import mode_badge, source_badge
from adcs_sim.lesson import BEATS, beat_at, clock_label
from adcs_sim.math_so3 import angle_between, dcm_bn, normalize, rotate_n_to_b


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
    nadir_err_deg: float = 0.0
    pointing_err_deg: float = 0.0
    rw_frac: list[float] | None = None
    rw_sat: list[bool] | None = None
    rw_u_mnm: list[float] | None = None
    sensor_noise: bool = True
    mode_source: str = "auto"
    paused: bool = False
    torque_level: str = "med"
    camera: str = "chase"
    omega_cmd_dps: list[float] | None = None
    held: list[float] | None = None
    held_axes: list[str] | None = None
    mode_label: str = ""
    source_label: str = ""
    rw_any_sat: bool = False
    mtq_am2: list[float] | None = None
    tau_mtq: list[float] | None = None
    mtq_dumping: bool = False
    sun_eci: list[float] | None = None
    eclipse: float = 0.0
    sun_valid: bool = True
    lesson_on: bool = False
    lesson_index: int = 0
    lesson_total: int = 0
    lesson_pt: str = ""
    lesson_en: str = ""
    lesson_clock: str = "0:00"


def sun_error_deg(q: np.ndarray, sun_eci: np.ndarray, sun_cmd: np.ndarray) -> float:
    sun_b = rotate_n_to_b(q, sun_eci)
    return float(np.degrees(angle_between(sun_b, sun_cmd)))


def nadir_error_deg(q: np.ndarray, r_eci: np.ndarray, nadir_cmd: np.ndarray) -> float:
    nadir_n = -normalize(np.asarray(r_eci, dtype=float))
    nadir_b = rotate_n_to_b(q, nadir_n)
    return float(np.degrees(angle_between(nadir_b, nadir_cmd)))


def pointing_error_deg(mode: Mode, sun_err: float, nadir_err: float, omega_err_dps: float) -> float:
    if mode is Mode.NADIR:
        return nadir_err
    if mode is Mode.RATE_HOLD:
        return omega_err_dps
    if mode is Mode.DETUMBLE:
        return omega_err_dps
    if mode in (Mode.SUN_POINT, Mode.SUN_HOLD):
        return sun_err
    raise ValueError(f"unhandled mode {mode}")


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
    nadir_cmd: np.ndarray | None = None,
    rw_u: np.ndarray | None = None,
    rw_sat: np.ndarray | None = None,
    sensor_noise: bool = True,
    mode_source: ModeSource | str = ModeSource.AUTO,
    paused: bool = False,
    torque_level: str = "med",
    camera: str = "chase",
    omega_cmd: np.ndarray | None = None,
    held: np.ndarray | None = None,
    held_axes: list[str] | None = None,
    rpm_max: float = RW_RPM_MAX,
    mtq_am2: np.ndarray | None = None,
    tau_mtq: np.ndarray | None = None,
    mtq_dumping: bool = False,
    sun_valid: bool = True,
    eclipse: float | None = None,
    lesson_on: bool = False,
    lesson_elapsed: float = 0.0,
) -> Frame:
    cbn = dcm_bn(q)
    sun_err = sun_error_deg(q, sun_eci, sun_cmd)
    n_cmd = np.array([0.0, 0.0, -1.0]) if nadir_cmd is None else np.asarray(nadir_cmd, dtype=float)
    nadir_err = nadir_error_deg(q, r_eci, n_cmd)
    rpm = np.asarray(rw_rpm, dtype=float).reshape(3)
    frac = (np.abs(rpm) / max(float(rpm_max), 1.0)).tolist()
    sat = (
        [False, False, False]
        if rw_sat is None
        else [bool(x) for x in np.asarray(rw_sat).reshape(3)]
    )
    w_cmd = np.zeros(3) if omega_cmd is None else np.asarray(omega_cmd, dtype=float).reshape(3)
    omega_err = float(np.linalg.norm(np.degrees(omega) - np.degrees(w_cmd)))
    src = mode_source if isinstance(mode_source, ModeSource) else ModeSource(mode_source)
    u = np.zeros(3) if rw_u is None else np.asarray(rw_u, dtype=float).reshape(3)
    ecl = eclipse_fraction(r_eci, sun_eci) if eclipse is None else float(np.clip(eclipse, 0.0, 1.0))
    lesson_idx = 0
    lesson_pt = ""
    lesson_en = ""
    if lesson_on:
        lesson_idx, beat = beat_at(lesson_elapsed)
        lesson_idx = lesson_idx + 1
        lesson_pt = beat.pt
        lesson_en = beat.en
    return Frame(
        t=float(t),
        mode=mode.value,
        engine=engine,
        q=np.asarray(q, dtype=float).reshape(4).tolist(),
        omega_dps=np.degrees(omega).tolist(),
        rw_rpm=rpm.tolist(),
        sun_err_deg=sun_err,
        sun_b=(cbn @ sun_eci).tolist(),
        b_b=(cbn @ b_eci).tolist(),
        r_eci_km=(np.asarray(r_eci) / 1000.0).tolist(),
        tau_user=np.asarray(tau_user, dtype=float).reshape(3).tolist(),
        tau_rw=np.asarray(tau_rw, dtype=float).reshape(3).tolist(),
        omega_norm_dps=float(np.linalg.norm(np.degrees(omega))),
        user_active=bool(user_active),
        nadir_err_deg=nadir_err,
        pointing_err_deg=pointing_error_deg(mode, sun_err, nadir_err, omega_err),
        rw_frac=frac,
        rw_sat=sat,
        rw_u_mnm=(u * 1e3).tolist(),
        sensor_noise=bool(sensor_noise),
        mode_source=src.value,
        paused=bool(paused),
        torque_level=torque_level,
        camera=camera,
        omega_cmd_dps=np.degrees(w_cmd).tolist(),
        held=None if held is None else np.asarray(held, dtype=float).reshape(3).tolist(),
        held_axes=list(held_axes or []),
        mode_label=mode_badge(mode),
        source_label=source_badge(src),
        rw_any_sat=bool(any(sat) or max(frac) >= 0.92),
        mtq_am2=np.zeros(3).tolist()
        if mtq_am2 is None
        else np.asarray(mtq_am2, dtype=float).reshape(3).tolist(),
        tau_mtq=np.zeros(3).tolist()
        if tau_mtq is None
        else np.asarray(tau_mtq, dtype=float).reshape(3).tolist(),
        mtq_dumping=bool(mtq_dumping),
        sun_eci=normalize(np.asarray(sun_eci, dtype=float).reshape(3)).tolist(),
        eclipse=ecl,
        sun_valid=bool(sun_valid) and ecl < 0.5,
        lesson_on=bool(lesson_on),
        lesson_index=lesson_idx,
        lesson_total=len(BEATS),
        lesson_pt=lesson_pt,
        lesson_en=lesson_en,
        lesson_clock=clock_label(lesson_elapsed) if lesson_on else "0:00",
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
        "nadir_err_deg",
        "tau_user_x",
        "tau_user_y",
        "tau_user_z",
        "rw_sat",
        "noise",
    ]
    lines = [",".join(cols)]
    for f in frames:
        sat = 1 if f.rw_any_sat else 0
        noise = 1 if f.sensor_noise else 0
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
                    f"{f.nadir_err_deg:.3f}",
                    f"{f.tau_user[0]:.5f}",
                    f"{f.tau_user[1]:.5f}",
                    f"{f.tau_user[2]:.5f}",
                    str(sat),
                    str(noise),
                ]
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
