"""Projector stills: Earth as 2D backdrop, 2U CubeSat as a close-up 3D body."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from adcs_sim.hud_copy import mode_badge
from adcs_sim.math_so3 import dcm_nb
from adcs_sim.telemetry import Frame
from adcs_sim.textures import find_earth_texture

REPO = Path(__file__).resolve().parents[2]
EARTH = find_earth_texture(REPO)
SAT_SCALE = 5.5


def _cube_faces(q: np.ndarray, size=(0.10, 0.10, 0.20), scale=SAT_SCALE):
    sx, sy, sz = np.array(size) * scale / 2.0
    corners = np.array([[i, j, k] for i in (-sx, sx) for j in (-sy, sy) for k in (-sz, sz)])
    rot = dcm_nb(np.asarray(q, dtype=float))
    pts = corners @ rot.T
    faces_i = [
        [0, 1, 3, 2],
        [4, 5, 7, 6],
        [0, 1, 5, 4],
        [2, 3, 7, 6],
        [0, 2, 6, 4],
        [1, 3, 7, 5],
    ]
    return [[pts[i] for i in face] for face in faces_i]


def _earth_bg() -> np.ndarray:
    if EARTH is not None:
        img = Image.open(EARTH).convert("RGB")
        w, h = img.size
        # Crop a limb-like region (Pacific / Americas) and darken space around it.
        crop = img.crop((int(w * 0.15), int(h * 0.08), int(w * 0.95), int(h * 0.92)))
        return np.asarray(crop, dtype=np.uint8)
    return np.zeros((720, 1280, 3), dtype=np.uint8)


def _draw_frame(fig, fr: Frame, earth: np.ndarray, azim: float) -> None:
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    bg = fig.add_axes([0, 0, 1, 1])
    bg.imshow(earth, aspect="auto", extent=[0, 1, 0, 1])
    bg.set_xlim(0, 1)
    bg.set_ylim(0, 1)
    bg.axis("off")
    # Vignette / space
    bg.axvspan(0.62, 1.0, color="#050814", alpha=0.18)
    ax = fig.add_axes([0.18, 0.08, 0.72, 0.82], projection="3d")
    ax.set_facecolor((0, 0, 0, 0))
    ax.xaxis.pane.fill = False
    ax.yaxis.pane.fill = False
    ax.zaxis.pane.fill = False
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.pane.set_edgecolor((1, 1, 1, 0))
        axis.line.set_color((1, 1, 1, 0))
        axis.set_ticklabels([])
        axis.set_ticks([])
    faces = _cube_faces(np.array(fr.q))
    colors = ["#1a222c", "#2a3340", "#08245c", "#0d3a88", "#e0a51a", "#d7dde6"]
    ax.add_collection3d(
        Poly3DCollection(faces, facecolors=colors, edgecolors="#f2f6ff", linewidths=1.1, alpha=1.0)
    )
    rot = dcm_nb(np.array(fr.q))
    for vec, col, scale in (
        (rot[:, 0], "#ff6b6b", 0.85),
        (rot[:, 1], "#51cf66", 0.85),
        (rot[:, 2], "#74c0fc", 1.05),
    ):
        ax.plot([0, vec[0] * scale], [0, vec[1] * scale], [0, vec[2] * scale], color=col, lw=3.0)
    sun_b = np.array(fr.sun_b, dtype=float)
    sun_n = rot @ (sun_b / (np.linalg.norm(sun_b) + 1e-9))
    ax.plot(
        [0, sun_n[0] * 1.15], [0, sun_n[1] * 1.15], [0, sun_n[2] * 1.15], color="#ffd43b", lw=2.6
    )
    tau = np.array(fr.tau_user, dtype=float)
    if np.linalg.norm(tau) > 1e-9:
        tn = rot @ (tau / (np.linalg.norm(tau) + 1e-9))
        ax.plot([0, tn[0] * 1.25], [0, tn[1] * 1.25], [0, tn[2] * 1.25], color="#ff922b", lw=3.6)
    ax.set_xlim(-0.85, 0.85)
    ax.set_ylim(-0.85, 0.85)
    ax.set_zlim(-0.7, 0.7)
    try:
        ax.set_box_aspect((1, 1, 0.85))
    except Exception:
        pass
    ax.view_init(elev=18, azim=azim)
    ax.set_axis_off()
    try:
        mode = mode_badge(fr.mode)
    except Exception:
        mode = fr.mode
    fig.text(
        0.03, 0.94, "ADCS CubeSat 2U  ·  LEO 500 km", color="#e8f1ff", fontsize=17, weight="bold"
    )
    fig.text(
        0.03,
        0.89,
        f"{mode}   t={fr.t:.1f}s   |ω|={fr.omega_norm_dps:.1f}°/s   erro solar={fr.sun_err_deg:.1f}°   RPM={fr.rw_rpm[0]:.0f}/{fr.rw_rpm[1]:.0f}/{fr.rw_rpm[2]:.0f}",
        color="#d7e7ff",
        fontsize=11,
        bbox={"facecolor": "#050814", "alpha": 0.55, "pad": 6, "edgecolor": "none"},
    )
    fig.text(
        0.03,
        0.05,
        "RGB = eixos do corpo    amarelo = Sol    laranja = τ distúrbio    +Z dourado = face solar",
        color="#c5d4ea",
        fontsize=10,
    )


def save_scene_stills(frames: list[Frame], out_dir: Path) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_dir.mkdir(parents=True, exist_ok=True)
    earth = _earth_bg()
    picks = {
        "scene_detumble.png": (min(frames, key=lambda f: abs(f.t - 1.2)), 48),
        "scene_sunpoint.png": (min(frames, key=lambda f: abs(f.t - 40.0)), 38),
        "scene_tumble.png": (min(frames, key=lambda f: abs(f.t - 49.2)), 55),
    }
    written: list[Path] = []
    for name, (fr, az) in picks.items():
        fig = plt.figure(figsize=(12.8, 7.2), facecolor="#050814")
        _draw_frame(fig, fr, earth, az)
        path = out_dir / name
        fig.savefig(path, dpi=140, facecolor=fig.get_facecolor())
        plt.close(fig)
        written.append(path)
    return written


def save_hud_strip(frames: list[Frame], out_dir: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t = np.array([f.t for f in frames])
    w = np.array([f.omega_norm_dps for f in frames])
    e = np.array([f.sun_err_deg for f in frames])
    fig, ax = plt.subplots(figsize=(12.8, 3.2), facecolor="#070b16")
    ax.set_facecolor("#0b1020")
    ax.plot(t, w, color="#74c0fc", lw=2.0, label="|ω| °/s")
    ax.plot(t, e, color="#ffd43b", lw=2.0, label="erro solar · sun err °")
    ax.axvline(30.0, color="#80ed99", ls="--", lw=1.2, label="sun-point auto")
    ax.axvline(48.0, color="#ff922b", ls="--", lw=1.2, label="tumble scriptado · scripted")
    ax.set_xlabel("t (s)", color="#d7e7ff")
    ax.tick_params(colors="#d7e7ff")
    ax.legend(facecolor="#10182a", edgecolor="#2a3b55", labelcolor="#d7e7ff")
    ax.grid(alpha=0.25)
    for s in ax.spines.values():
        s.set_color("#8fb3d9")
    fig.tight_layout()
    path = out_dir / "hud_strip.png"
    fig.savefig(path, dpi=130, facecolor=fig.get_facecolor())
    plt.close(fig)
    return path


def save_preview_video(frames: list[Frame], out_path: Path, fps: int = 16) -> Path | None:
    import shutil
    import subprocess
    import tempfile

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if not shutil.which("ffmpeg"):
        return None
    earth = _earth_bg()
    step = max(1, int(round(len(frames) / (14 * fps))))
    subset = frames[::step]
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        for i, fr in enumerate(subset):
            fig = plt.figure(figsize=(12.8, 7.2), facecolor="#050814")
            _draw_frame(fig, fr, earth, azim=42 + 0.12 * i)
            fig.savefig(tdir / f"f{i:04d}.png", dpi=80, facecolor=fig.get_facecolor())
            plt.close(fig)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                str(tdir / "f%04d.png"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "22",
                str(out_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    return out_path
