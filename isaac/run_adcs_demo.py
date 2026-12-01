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

from isaac.livestream import enable_extensions, prepare_kit_argv, print_professor_help, public_ip
from isaac.record import ViewportRecorder

os.environ.setdefault("OMNI_KIT_ACCEPT_EULA", "YES")
os.environ.setdefault("NVIDIA_DRIVER_CAPABILITIES", "all")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="CubeSat 2U ADCS — Isaac Sim 4.x")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--livestream", action="store_true", help="WebRTC stream (cloud GPU, no DISPLAY)")
    p.add_argument(
        "--public-ip",
        default=None,
        help="Public IP for livestream (or env PUBLIC_IP). Opens TCP 49100 / UDP 47998.",
    )
    p.add_argument(
        "--record",
        nargs="?",
        const="output/adcs_class.mp4",
        default=None,
        metavar="MP4",
        help="Headless class video (default output/adcs_class.mp4, 90 s if --duration omitted)",
    )
    p.add_argument("--engine", default="auto", choices=["auto", "bsk", "pd"])
    p.add_argument("--duration", type=float, default=0.0, help="Seconds; 0 = until the window closes")
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--no-scripted-tumble", action="store_true")
    return p.parse_args(argv)


def _apply_camera(stage, preset_id: str, sun_eci=None) -> None:
    # Kit viewport APIs exist only after SimulationApp; keep this helper lazy.
    from pxr import Gf, UsdGeom

    from adcs_sim.camera import frame_for_preset

    eye, target = frame_for_preset(preset_id, sun_eci)
    eye = list(eye)
    target = list(target)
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


def _enable_rtx_sun_look() -> None:
    try:
        import carb.settings

        s = carb.settings.get_settings()
    except Exception:
        return
    for key, value in (
        ("/rtx/background/color", [0.0, 0.0, 0.015]),
        ("/rtx/shadows/enabled", True),
        ("/rtx/post/bloom/enabled", True),
        ("/rtx/post/bloom/intensity", 0.45),
        ("/rtx/post/bloom/cutoff", 0.8),
        ("/rtx/post/lensFlare/enabled", True),
        ("/rtx/post/lensFlares/enabled", True),
        ("/rtx/directLighting/sampledLighting/enabled", True),
    ):
        try:
            s.set(key, value)
        except Exception:
            pass


def main() -> int:
    args = parse_args()
    if args.record:
        args.headless = True
        if args.duration <= 0:
            args.duration = 90.0
    if args.livestream:
        args.headless = True
        prepare_kit_argv(public=public_ip(args.public_ip))

    config = {
        "width": args.width,
        "height": args.height,
        "window_width": args.width,
        "window_height": args.height,
        "headless": bool(args.headless),
        "hide_ui": False,
        "renderer": "RayTracedLighting",
        "anti_aliasing": 3,
    }
    try:
        from isaacsim import SimulationApp
    except ImportError:
        print(
            "Isaac Sim não encontrado neste Python.\n"
            "Na caixa RTX:  ./install.sh && ./run_demo.sh\n"
            "  professor:   ./run_demo.sh --livestream\n"
            "  vídeo:       ./run_demo.sh --record\n"
            "Sem GPU:        ./run_fallback.sh"
        )
        return 2

    simulation_app = SimulationApp(config)

    recorder = None
    if args.livestream:
        ext = enable_extensions()
        if ext is None:
            print("[adcs] nenhuma extensão de livestream carregou; confira o Kit log.")
        print_professor_help(public=public_ip(args.public_ip))
    if args.record:
        recorder = ViewportRecorder(Path(args.record))
        recorder.bind()
        print(f"[adcs] --record {args.duration:.0f} s → {args.record}")

    import omni.usd

    from adcs_sim.camera import DEFAULT_PRESET
    from adcs_sim.commands import apply_input, handle_key
    from adcs_sim.constants import DemoConfig
    from adcs_sim.hud_copy import keys_help_line
    from adcs_sim.simulation import AdcsSimulation
    from isaac.input_map import bind_carb_keyboard, bind_carb_mouse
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

    _enable_rtx_sun_look()

    last_cam = {"id": DEFAULT_PRESET, "auto_sun": False}

    def apply_cam(preset_id: str, sun_eci=None) -> None:
        sim.set_camera_preset(preset_id)
        last_cam["id"] = preset_id
        _apply_camera(stage, preset_id, sun_eci)

    apply_cam(DEFAULT_PRESET)

    def on_key(name: str, pressed: bool) -> None:
        result = handle_key(sim, name, pressed)
        if result.camera:
            apply_cam(result.camera)
        if result.note == "mais":
            hud.toggle_more()
        elif result.note:
            print(f"[adcs] {result.note}")

    hud = TelemetryHud(sim, apply_cam)
    bind_carb_keyboard(on_key)

    def on_drag(dx: float, dy: float, pressed: bool) -> None:
        apply_input(sim, {"type": "drag", "dx": dx, "dy": dy, "pressed": pressed})

    bind_carb_mouse(on_drag)

    # Physics at 100 Hz; render every N steps so the viewport stays smooth.
    render_every = 5
    max_steps = None if args.duration <= 0 else int(args.duration / sim.dt)

    step = 0
    while simulation_app.is_running():
        sim.step()
        if step % render_every == 0:
            fr = sim.snapshot()
            sun_eci = fr.sun_eci if fr.sun_eci is not None else fr.sun_b
            update_scene(
                handles,
                sim.q,
                fr.r_eci_km,
                sun_eci,
                fr.sun_b,
                fr.b_b,
                sim.omega,
                sim.user.last_tau,
                eclipse=fr.eclipse,
            )
            # Sun-point / sun-hold: frame the visible disk unless the operator
            # already picked another camera. Chase is the auto-sequence default.
            if fr.mode in ("SUN_POINT", "SUN_HOLD"):
                if not last_cam["auto_sun"] and last_cam["id"] == "chase":
                    apply_cam("sun", sun_eci)
                    last_cam["auto_sun"] = True
            else:
                last_cam["auto_sun"] = False
            if fr.camera and fr.camera != last_cam["id"]:
                apply_cam(fr.camera, sun_eci)
            if last_cam["id"] == "sun":
                _apply_camera(stage, "sun", sun_eci)
            hud.update(fr, sim.engine_label)
            simulation_app.update()
            if recorder is not None:
                recorder.grab()
        step += 1
        if max_steps is not None and step >= max_steps:
            break

    if recorder is not None:
        recorder.finish()
    simulation_app.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
