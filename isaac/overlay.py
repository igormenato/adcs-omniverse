"""Portuguese telemetry overlay (omni.ui) + on-screen torque buttons."""

from __future__ import annotations

from typing import Callable

import numpy as np


def _fmt_vec(v, nd=1) -> str:
    return f"[{v[0]:+.{nd}f} {v[1]:+.{nd}f} {v[2]:+.{nd}f}]"


class TelemetryHud:
    def __init__(self, on_axis: Callable[[int, float], None], on_tumble: Callable[[], None]):
        self.on_axis = on_axis
        self.on_tumble = on_tumble
        self.enabled = False
        self._labels = {}
        try:
            import omni.ui as ui

            self.ui = ui
            self.window = ui.Window("ADCS CubeSat 2U", width=460, height=620)
            self._build(ui)
            self.enabled = True
        except Exception as exc:
            print(f"[adcs] overlay omni.ui indisponível ({exc}); HUD no terminal.")
            self.ui = None

    def _build(self, ui) -> None:
        def lab(name, text):
            self._labels[name] = ui.Label(text, word_wrap=True)

        with self.window.frame:
            with ui.VStack(spacing=6, height=0):
                ui.Label("ADCS · CubeSat 2U · LEO 500 km", height=28)
                lab("mode", "MODO: DETUMBLING")
                lab("engine", "FSW: —")
                lab("t", "t = 0.0 s")
                lab("omega", "ω = [0 0 0] °/s")
                lab("rpm", "Rodas = [0 0 0] RPM")
                lab("sun", "Erro solar = —")
                lab("tau", "τ usuário = [0 0 0] mN·m")
                lab("help", "1/2/3 eixos +  ·  4/5/6 eixos −  ·  T tumble")
                ui.Spacer(height=8)
                ui.Label("Distúrbio interativo (destaque da aula)")
                with ui.HStack(height=32):
                    ui.Button("+X (1)", clicked_fn=lambda: self.on_axis(0, 1.0))
                    ui.Button("+Y (2)", clicked_fn=lambda: self.on_axis(1, 1.0))
                    ui.Button("+Z (3)", clicked_fn=lambda: self.on_axis(2, 1.0))
                with ui.HStack(height=32):
                    ui.Button("−X (4)", clicked_fn=lambda: self.on_axis(0, -1.0))
                    ui.Button("−Y (5)", clicked_fn=lambda: self.on_axis(1, -1.0))
                    ui.Button("−Z (6)", clicked_fn=lambda: self.on_axis(2, -1.0))
                ui.Button("Tumble aleatório (T)", clicked_fn=self.on_tumble, height=36)
                ui.Button("Soltar torque", clicked_fn=lambda: [self.on_axis(i, 0.0) for i in range(3)])

    def update(self, frame, engine_label: str) -> None:
        mode_pt = "DETUMBLING" if frame.mode == "DETUMBLE" else "APONTAMENTO SOLAR"
        text = {
            "mode": f"MODO: {mode_pt}",
            "engine": f"FSW: {engine_label}",
            "t": f"t = {frame.t:5.1f} s",
            "omega": f"ω = {_fmt_vec(frame.omega_dps)} °/s   |ω|={frame.omega_norm_dps:.1f}",
            "rpm": f"Rodas = {_fmt_vec(frame.rw_rpm, 0)} RPM",
            "sun": f"Erro solar = {frame.sun_err_deg:5.1f} °",
            "tau": f"τ usuário = {_fmt_vec(np.array(frame.tau_user)*1e3)} mN·m",
        }
        if self.enabled:
            for k, v in text.items():
                self._labels[k].text = v
        elif int(frame.t * 10) % 10 == 0:
            print(" | ".join(text.values()))
