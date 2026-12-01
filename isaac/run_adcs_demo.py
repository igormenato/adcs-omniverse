#!/usr/bin/env python3
"""Isaac Sim 4.x ADCS demo.

Must be launched with Isaac's Python (see ./run_demo.sh). Dynamics live in
adcs_sim (Keplerian orbit + Euler 6DOF). Basilisk is FSW-only.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

os.environ.setdefault("OMNI_KIT_ACCEPT_EULA", "YES")
os.environ.setdefault("NVIDIA_DRIVER_CAPABILITIES", "all")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="CubeSat 2U ADCS — Isaac Sim 4.x")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--livestream", action="store_true", help="WebRTC stream (cloud GPU, no DISPLAY)")
    p.add_argument("--engine", default="auto", choices=["auto", "bsk", "pd"])
    p.add_argument("--duration", type=float, default=0.0, help="Seconds; 0 = until the window closes")
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--no-scripted-tumble", action="store_true")
    return p.parse_args(argv)


def _apply_camera(stage, preset_id: str) -> None:
    # Kit viewport APIs exist only after SimulationApp; keep this helper lazy.
    from pxr import Gf, UsdGeom

    from adcs_sim.camera import preset_by_id

    preset = preset_by_id(preset_id)
    eye = list(preset.eye)
    target = list(preset.target)
    try:
        from isaacsim.core.utils.viewports import set_camera_view

        set_camera_view(eye=eye, target=target, camera_prim_path="/OmniverseKit_Persp")
        return
    except Exception:
        pass
    try:
        cam = UsdGeom.Camera.Define(stage, "/World/Camera")
        cam.AddTranslateOp().Set(Gf.Vec3d(*eye))
    except Exception:
        pass


def main() -> int:
    args = parse_args()
    if args.livestream:
        args.headless = True

    config = {
        "width": args.width,
        "height": args.height,
        "window_width": args.width,
        "window_height": args.height,
        "headless": bool(args.headless),
        "renderer": "RayTracedLighting",
        "anti_aliasing": 3,
    }
    try:
        from isaacsim import SimulationApp
    except ImportError:
        print(
            "Isaac Sim não encontrado neste Python.\n"
            "Na caixa RTX:  ./install.sh && ./run_demo.sh\n"
            "Sem GPU:        ./run_fallback.sh"
        )
        return 2

    simulation_app = SimulationApp(config)

    if args.livestream:
        for ext in (
            "omni.kit.livestream.webrtc",
            "omni.kit.livestream.native",
            "isaacsim.streaming",
        ):
            try:
                from isaacsim.core.utils.extensions import enable_extension

                enable_extension(ext)
                print(f"[adcs] livestream extension: {ext}")
                break
            except Exception:
                try:
                    from omni.isaac.core.utils.extensions import enable_extension as enable_extension_old

                    enable_extension_old(ext)
                    print(f"[adcs] livestream extension: {ext}")
                    break
                except Exception:
                    continue

    import omni.usd

    from adcs_sim.camera import DEFAULT_PRESET
    from adcs_sim.commands import handle_key
    from adcs_sim.constants import DemoConfig
    from adcs_sim.hud_copy import keys_help_line
    from adcs_sim.simulation import AdcsSimulation
    from isaac.input_map import bind_carb_keyboard
    from isaac.overlay import TelemetryHud
    from isaac.scene import build_world, update_scene

    cfg = DemoConfig(
        engine=args.engine,
        scripted_tumble_s=None if args.no_scripted_tumble else 48.0,
    )
    sim = AdcsSimulation(cfg)
    print(f"[adcs] FSW: {sim.engine_label}")
    print(f"[adcs] {keys_help_line()}")

    ctx = omni.usd.get_context()
    ctx.new_stage()
    stage = ctx.get_stage()
    handles = build_world(stage)

    try:
        import carb.settings

        carb.settings.get_settings().set("/rtx/background/color", [0.0, 0.0, 0.02])
    except Exception:
        pass

    def apply_cam(preset_id: str) -> None:
        sim.set_camera_preset(preset_id)
        _apply_camera(stage, preset_id)

    apply_cam(DEFAULT_PRESET)

    def on_key(name: str, pressed: bool) -> None:
        result = handle_key(sim, name, pressed)
        if result.camera:
            apply_cam(result.camera)
        if result.note:
            print(f"[adcs] {result.note}")

    hud = TelemetryHud(sim, apply_cam)
    bind_carb_keyboard(on_key)

    # Physics at 100 Hz; render every N steps so the viewport stays smooth.
    render_every = 5
    max_steps = None if args.duration <= 0 else int(args.duration / sim.dt)

    step = 0
    while simulation_app.is_running():
        sim.step()
        if step % render_every == 0:
            fr = sim.snapshot()
            update_scene(handles, sim.q, fr.r_eci_km, fr.sun_b, fr.b_b, sim.omega, sim.user.last_tau)
            hud.update(fr, sim.engine_label)
            simulation_app.update()
        step += 1
        if max_steps is not None and step >= max_steps:
            break

    simulation_app.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
