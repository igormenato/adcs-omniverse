"""Keyboard map shared conceptually with the web HUD (`adcs_sim.commands`)."""

from __future__ import annotations

from typing import Callable


def bind_carb_keyboard(on_key: Callable[[str, bool], None]) -> object | None:
    """Subscribe to Isaac/Kit keyboard. Returns subscription or None."""
    try:
        import carb.input
        import omni.appwindow
    except Exception as exc:
        print(f"[adcs] teclado carb indisponível ({exc})")
        return None

    app_window = omni.appwindow.get_default_app_window()
    keyboard = app_window.get_keyboard()
    input_iface = carb.input.acquire_input_interface()
    ki = carb.input.KeyboardInput

    def add(mapping: dict[object, str], attr: str, name: str) -> None:
        key = getattr(ki, attr, None)
        if key is not None:
            mapping[key] = name

    key_names: dict[object, str] = {}
    for attr, name in (
        ("KEY_1", "1"),
        ("KEY_2", "2"),
        ("KEY_3", "3"),
        ("KEY_4", "4"),
        ("KEY_5", "5"),
        ("KEY_6", "6"),
        ("KEY_7", "7"),
        ("KEY_8", "8"),
        ("KEY_9", "9"),
        ("KEY_0", "0"),
        ("NUMPAD_1", "1"),
        ("NUMPAD_2", "2"),
        ("NUMPAD_3", "3"),
        ("NUMPAD_4", "4"),
        ("NUMPAD_5", "5"),
        ("NUMPAD_6", "6"),
        ("NUMPAD_7", "7"),
        ("NUMPAD_8", "8"),
        ("NUMPAD_9", "9"),
        ("NUMPAD_0", "0"),
        ("A", "a"),
        ("C", "c"),
        ("D", "d"),
        ("E", "e"),
        ("H", "h"),
        ("I", "i"),
        ("L", "l"),
        ("N", "n"),
        ("P", "p"),
        ("R", "r"),
        ("S", "s"),
        ("T", "t"),
        ("W", "w"),
        ("LEFT_BRACKET", "["),
        ("RIGHT_BRACKET", "]"),
        ("MINUS", "-"),
        ("EQUALS", "="),
        ("ADD", "="),
        ("SUBTRACT", "-"),
        ("ESCAPE", "escape"),
        ("X", "x"),
    ):
        add(key_names, attr, name)

    down = set()

    def handler(event, *args, **kwargs):
        del args, kwargs
        et = event.type
        repeat_t = getattr(carb.input.KeyboardEventType, "KEY_REPEAT", None)
        if repeat_t is not None and et == repeat_t:
            return True
        pressed = et == carb.input.KeyboardEventType.KEY_PRESS
        released = et == carb.input.KeyboardEventType.KEY_RELEASE
        if not (pressed or released):
            return True
        name = key_names.get(event.input)
        if not name:
            return True
        if pressed:
            if name in down:
                return True
            down.add(name)
        else:
            down.discard(name)
        on_key(name, pressed)
        return True

    return input_iface.subscribe_to_keyboard_events(keyboard, handler)


def bind_carb_mouse(on_drag) -> object | None:
    """Left-drag near the CubeSat (screen center) applies body torque."""
    try:
        import carb.input
        import omni.appwindow
    except Exception as exc:
        print(f"[adcs] mouse carb indisponível ({exc})")
        return None

    app_window = omni.appwindow.get_default_app_window()
    mouse = app_window.get_mouse()
    input_iface = carb.input.acquire_input_interface()
    dragging = {"on": False, "x0": 0.0, "y0": 0.0}

    def _coords(event):
        x = getattr(event, "x", None)
        y = getattr(event, "y", None)
        if x is None:
            try:
                x, y = input_iface.get_mouse_coords_pixel(mouse)
            except Exception:
                return 0.0, 0.0
        return float(x), float(y)

    def handler(event, *args, **kwargs):
        del args, kwargs
        et = event.type
        down = et == carb.input.MouseEventType.LEFT_BUTTON_DOWN
        up = et == carb.input.MouseEventType.LEFT_BUTTON_UP
        move = et == carb.input.MouseEventType.MOVE
        if not (down or up or move):
            return True
        x, y = _coords(event)
        if down:
            try:
                w = float(app_window.get_width())
                h = float(app_window.get_height())
            except Exception:
                w, h = 1920.0, 1080.0
            nx = abs(x / max(w, 1.0) - 0.5)
            ny = abs(y / max(h, 1.0) - 0.5)
            if nx < 0.18 and ny < 0.22:
                dragging["on"] = True
                dragging["x0"] = x
                dragging["y0"] = y
                on_drag(0.0, 0.08, True)
            return True
        if up and dragging["on"]:
            dragging["on"] = False
            on_drag(0.0, 0.0, False)
            return True
        if move and dragging["on"]:
            dx = (x - dragging["x0"]) / 140.0
            dy = (dragging["y0"] - y) / 140.0
            on_drag(dx, dy, True)
        return True

    return input_iface.subscribe_to_mouse_events(mouse, handler)
