"""Keyboard / on-screen commands shared by Isaac and the WebGL HUD.

Visualizer-only side effects (camera) are returned as tags so both front-ends
apply the same preset list from `adcs_sim.camera`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from adcs_sim.camera import PRESET_KEYS, next_preset
from adcs_sim.constants import TORQUE_LEVEL_ORDER, Mode
from adcs_sim.disturbance import screen_drag_to_body

MODE_KEYS: dict[str, Mode] = {
    "d": Mode.DETUMBLE,
    "s": Mode.SUN_POINT,
    "h": Mode.SUN_HOLD,
    "r": Mode.RATE_HOLD,
    "n": Mode.NADIR,
}


@dataclass
class CommandResult:
    camera: str | None = None
    note: str | None = None


def apply_input(sim: Any, data: dict) -> CommandResult:
    """Apply a JSON-shaped command (WebGL POST or Isaac key handler)."""
    kind = str(data.get("type") or "")
    out = CommandResult()
    if kind == "key":
        return handle_key(sim, str(data.get("key", "")), bool(data.get("pressed")))
    if kind == "axis":
        sim.user.set_held_axis(int(data.get("axis", 0)), float(data.get("sign", 0)))
        return out
    if kind == "tumble":
        sim.user.request_tumble(sim.rng)
        out.note = "tumble"
        return out
    if kind == "release":
        sim.user.held[:] = 0.0
        return out
    if kind == "mode":
        raw = str(data.get("mode", "")).strip()
        if raw.lower() == "auto":
            sim.set_auto()
            out.note = "auto"
            return out
        try:
            sim.set_mode(Mode(raw.upper()))
            out.note = f"mode:{sim.mode.value}"
        except ValueError:
            pass
        return out
    if kind == "auto":
        sim.set_auto()
        out.note = "auto"
        return out
    if kind == "noise":
        if "enabled" in data:
            sim.set_sensor_noise(bool(data.get("enabled")))
        else:
            sim.toggle_sensor_noise()
        out.note = f"noise:{int(sim.sensors.enabled)}"
        return out
    if kind == "camera":
        preset = str(data.get("preset") or "")
        if preset in ("next", "cycle", ""):
            preset = next_preset(sim.camera_preset)
        sim.set_camera_preset(preset)
        out.camera = sim.camera_preset
        return out
    if kind == "torque_level":
        sim.set_torque_level(str(data.get("level") or "med"))
        out.note = f"tau:{sim.user.level}"
        return out
    if kind == "pause":
        if "paused" in data:
            sim.paused = bool(data.get("paused"))
        else:
            sim.toggle_pause()
        out.note = f"pause:{int(sim.paused)}"
        return out
    if kind == "wheels_reset":
        sim.reset_wheels()
        out.note = "wheels_reset"
        return out
    if kind == "reset":
        sim.reset_demo()
        out.note = "reset"
        return out
    if kind == "pulse":
        sim.user.pulse_axis(int(data.get("axis", 1)), float(data.get("sign", 1.0)))
        out.note = "pulse"
        return out
    if kind == "drag":
        # UI: Shift+left-drag (bare left-drag orbits the camera).
        pressed = bool(data.get("pressed", True))
        if not pressed:
            sim.user.clear_drag()
            out.note = "drag:off"
            return out
        if "body" in data:
            sim.user.set_drag(data.get("body") or [0.0, 0.0, 0.0])
        else:
            tau = screen_drag_to_body(
                float(data.get("dx", 0.0)),
                float(data.get("dy", 0.0)),
                sim.q,
                sim.camera_preset,
                sun_eci=None,
            )
            sim.user.set_drag(tau)
        out.note = "drag"
        return out
    if kind == "eclipse":
        if "umbra" in data:
            cam = sim.jump_eclipse(bool(data.get("umbra")))
        else:
            cam = sim.toggle_eclipse()
        out.camera = cam
        out.note = f"eclipse:{int(sim.eclipse_forced)}"
        return out
    if kind == "lesson":
        if "on" in data:
            if bool(data.get("on")):
                sim.start_lesson()
            else:
                sim.stop_lesson()
        else:
            sim.toggle_lesson()
        out.note = f"lesson:{int(sim.lesson_on)}"
        return out
    if kind == "mais":
        out.note = "mais"
        return out
    return out


def handle_key(sim: Any, key: str, pressed: bool) -> CommandResult:
    k = key.lower()
    out = CommandResult()
    if k in ("1", "2", "3", "4", "5", "6"):
        sim.user.apply_key(k, pressed)
        return out
    if not pressed:
        return out
    if k == "t":
        sim.user.request_tumble(sim.rng)
        out.note = "tumble"
        return out
    if k in MODE_KEYS:
        sim.set_mode(MODE_KEYS[k])
        out.note = f"mode:{sim.mode.value}"
        return out
    if k == "a":
        sim.set_auto()
        out.note = "auto"
        return out
    if k == "i":
        sim.toggle_sensor_noise()
        out.note = f"noise:{int(sim.sensors.enabled)}"
        return out
    if k == "p":
        sim.toggle_pause()
        out.note = f"pause:{int(sim.paused)}"
        return out
    if k == "w":
        sim.reset_wheels()
        out.note = "wheels_reset"
        return out
    if k in ("escape", "esc", "x"):
        sim.reset_demo()
        out.note = "reset"
        return out
    if k == "c":
        sim.set_camera_preset(next_preset(sim.camera_preset))
        out.camera = sim.camera_preset
        return out
    if k in PRESET_KEYS:
        sim.set_camera_preset(PRESET_KEYS[k])
        out.camera = sim.camera_preset
        return out
    if k in ("[", "minus", "-"):
        sim.nudge_torque_level(-1)
        out.note = f"tau:{sim.user.level}"
        return out
    if k in ("]", "equal", "+", "="):
        sim.nudge_torque_level(+1)
        out.note = f"tau:{sim.user.level}"
        return out
    if k in TORQUE_LEVEL_ORDER:
        sim.set_torque_level(k)
        return out
    if k == "e":
        cam = sim.toggle_eclipse()
        out.camera = cam
        out.note = f"eclipse:{int(sim.eclipse_forced)}"
        return out
    if k == "l":
        sim.toggle_lesson()
        out.note = f"lesson:{int(sim.lesson_on)}"
        return out
    if k == "m":
        out.note = "mais"
        return out
    return out
