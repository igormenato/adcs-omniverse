"""Keyboard: 1/2/3 +axes, 4/5/6 −axes, T random tumble. Shared with the web HUD."""

from __future__ import annotations

from typing import Callable


def bind_carb_keyboard(on_key: Callable[[str, bool], None], on_tumble: Callable[[], None]) -> object | None:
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

    key_names = {
        carb.input.KeyboardInput.KEY_1: "1",
        carb.input.KeyboardInput.KEY_2: "2",
        carb.input.KeyboardInput.KEY_3: "3",
        carb.input.KeyboardInput.KEY_4: "4",
        carb.input.KeyboardInput.KEY_5: "5",
        carb.input.KeyboardInput.KEY_6: "6",
        carb.input.KeyboardInput.NUMPAD_1: "1",
        carb.input.KeyboardInput.NUMPAD_2: "2",
        carb.input.KeyboardInput.NUMPAD_3: "3",
        carb.input.KeyboardInput.NUMPAD_4: "4",
        carb.input.KeyboardInput.NUMPAD_5: "5",
        carb.input.KeyboardInput.NUMPAD_6: "6",
    }

    def handler(event, *args, **kwargs):
        del args, kwargs
        pressed = event.type == carb.input.KeyboardEventType.KEY_PRESS
        released = event.type == carb.input.KeyboardEventType.KEY_RELEASE
        if not (pressed or released):
            return True
        if event.input in (carb.input.KeyboardInput.T,):
            if pressed:
                on_tumble()
            return True
        name = key_names.get(event.input)
        if name:
            on_key(name, pressed)
        return True

    return input_iface.subscribe_to_keyboard_events(keyboard, handler)
