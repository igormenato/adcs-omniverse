"""Companion telemetry plots (Portuguese labels) for the class projector."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from adcs_sim.telemetry import Frame


def save_telemetry_plots(frames: list[Frame], out_dir: Path) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_dir.mkdir(parents=True, exist_ok=True)
    t = np.array([f.t for f in frames])
    omega = np.array([f.omega_dps for f in frames])
    rpm = np.array([f.rw_rpm for f in frames])
    err = np.array([f.sun_err_deg for f in frames])
    tau = np.array([f.tau_user for f in frames])
    mode = [f.mode for f in frames]

    plt.rcParams.update(
        {
            "font.size": 11,
            "axes.facecolor": "#0b1020",
            "figure.facecolor": "#070b16",
            "axes.edgecolor": "#8fb3d9",
            "axes.labelcolor": "#d7e7ff",
            "xtick.color": "#d7e7ff",
            "ytick.color": "#d7e7ff",
            "text.color": "#d7e7ff",
            "grid.color": "#1c2a44",
        }
    )
    colors = ["#ff6b6b", "#51cf66", "#74c0fc"]

    mode_colors = {
        "DETUMBLE": "#1b3a4a",
        "SUN_POINT": "#14331f",
        "SUN_HOLD": "#3a2f0a",
        "RATE_HOLD": "#2a1635",
        "NADIR": "#0f1f3a",
    }

    def _mode_bands(ax):
        switches = [0]
        for i in range(1, len(mode)):
            if mode[i] != mode[i - 1]:
                switches.append(i)
        switches.append(len(mode) - 1)
        for a, b in zip(switches, switches[1:], strict=False):
            color = mode_colors.get(mode[a], "#14331f")
            ax.axvspan(t[a], t[b], color=color, alpha=0.55, lw=0)

    fig, axes = plt.subplots(4, 1, figsize=(12.5, 10.5), sharex=True)
    titles = [
        "ω  (°/s)  ·  body rate",
        "Rodas · Wheels (RPM)",
        "Erro solar · Sun error (°)",
        "Distúrbio τ · Disturbance (mN·m)",
    ]
    series = [
        (omega, ["ωx", "ωy", "ωz"], 1.0),
        (rpm, ["RWx", "RWy", "RWz"], 1.0),
        (err.reshape(-1, 1), ["∠(Sol, +Z)"], 1.0),
        (tau * 1e3, ["τx", "τy", "τz"], 1.0),
    ]
    for ax, title, (data, labels, _) in zip(axes, titles, series, strict=True):
        _mode_bands(ax)
        for i, lab in enumerate(labels):
            ax.plot(t, data[:, i], color=colors[i % 3], lw=1.6, label=lab)
        ax.set_ylabel(title)
        ax.grid(True, alpha=0.35)
        ax.legend(loc="upper right", facecolor="#10182a", edgecolor="#2a3b55")
    axes[-1].set_xlabel("Tempo · Time (s)")
    axes[0].set_title("ADCS CubeSat 2U — telemetria · telemetry")
    fig.tight_layout()
    path = out_dir / "telemetry_overview.png"
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return [path]
