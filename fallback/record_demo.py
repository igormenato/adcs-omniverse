#!/usr/bin/env python3
"""Headless: run the closed-loop demo, write plots/JSON/CSV (class backup)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.constants import DemoConfig
from adcs_sim.plots import save_telemetry_plots
from adcs_sim.preview import save_hud_strip, save_preview_video, save_scene_stills
from adcs_sim.simulation import AdcsSimulation
from adcs_sim.telemetry import dump_csv, dump_json


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--engine", default="auto", choices=["auto", "bsk", "pd"])
    p.add_argument("--duration", type=float, default=70.0)
    p.add_argument("--out", type=Path, default=ROOT / "output")
    args = p.parse_args()

    cfg = DemoConfig(engine=args.engine, duration_s=args.duration, scripted_tumble_s=48.0)
    sim = AdcsSimulation(cfg)
    print(f"[record] FSW: {sim.engine_label}")
    frames = sim.run(duration_s=args.duration, log_hz=20.0)
    args.out.mkdir(parents=True, exist_ok=True)
    dump_json(frames, args.out / "telemetry.json", {"engine": sim.engine_name, "label": sim.engine_label})
    dump_csv(frames, args.out / "telemetry.csv")
    plots = save_telemetry_plots(frames, args.out)
    plots.extend(save_scene_stills(frames, args.out))
    plots.append(save_hud_strip(frames, args.out))
    vid = save_preview_video(frames, args.out / "adcs_demo.mp4")
    if vid:
        plots.append(vid)
    w0 = frames[0].omega_norm_dps
    w_end_det = min(frames, key=lambda f: abs(f.t - 30.0)).omega_norm_dps
    sun_end = frames[-1].sun_err_deg
    print(f"[record] |ω| t=0 {w0:.1f} °/s  t≈30s {w_end_det:.1f} °/s  erro solar final {sun_end:.1f} °")
    print(f"[record] wrote {args.out / 'telemetry.json'}")
    for pth in plots:
        print(f"[record] plot {pth}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
