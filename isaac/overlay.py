"""Bilingual (PT+EN) telemetry overlay + on-screen mode / disturbance / camera controls."""

from __future__ import annotations

from typing import Callable

import numpy as np

from adcs_sim.camera import PRESETS
from adcs_sim.commands import apply_input
from adcs_sim.constants import Mode, TORQUE_LEVEL_ORDER
from adcs_sim.hud_copy import (
    BANNER_HIT_EN,
    BANNER_HIT_PT,
    BANNER_IDLE_EN,
    BANNER_IDLE_PT,
    BANNER_PAUSE_EN,
    BANNER_PAUSE_PT,
    BANNER_DUMP_EN,
    BANNER_DUMP_PT,
    BANNER_SAT_EN,
    BANNER_SAT_PT,
    camera_badge,
    field_label,
    keys_help_line,
    mode_badge,
    source_badge,
    torque_badge,
)


def _fmt_vec(v, nd=1) -> str:
    return f"[{v[0]:+.{nd}f} {v[1]:+.{nd}f} {v[2]:+.{nd}f}]"


def _bar(frac: float, width: int = 12) -> str:
    f = float(np.clip(frac, 0.0, 1.0))
    n = int(round(f * width))
    return "#" * n + "-" * (width - n)


class TelemetryHud:
    def __init__(self, sim, on_camera: Callable[[str], None]):
        self.sim = sim
        self.on_camera = on_camera
        self.enabled = False
        self._labels = {}
        try:
            import omni.ui as ui

            self.ui = ui
            self.window = ui.Window("ADCS CubeSat 2U  ·  PT+EN", width=520, height=860)
            self._build(ui)
            self.enabled = True
        except Exception as exc:
            print(f"[adcs] overlay omni.ui indisponível ({exc}); HUD no terminal.")
            self.ui = None

    def _cmd(self, payload: dict) -> None:
        result = apply_input(self.sim, payload)
        if result.camera:
            self.on_camera(result.camera)

    def _build(self, ui) -> None:
        def lab(name, text):
            self._labels[name] = ui.Label(text, word_wrap=True)

        with self.window.frame:
            with ui.VStack(spacing=5, height=0):
                ui.Label("ADCS CubeSat 2U  ·  LEO 500 km", height=26)
                lab("mode", "MODO · MODE: DETUMBLING · Detumble")
                lab("src", "FONTE · SOURCE: AUTO")
                lab("engine", "FSW: —")
                lab("t", "Tempo · Time  t = 0.0 s")
                lab("omega", "ω corpo · Body rate = [0 0 0] °/s")
                lab("wnorm", "|ω| = 0.0 °/s")
                lab("wcmd", "ω cmd = [0 0 0] °/s")
                lab("sun", "Erro solar · Sun error = —")
                lab("nadir", "Erro nadir · Nadir error = —")
                lab("rpm", "Rodas · Wheels")
                lab("barx", "X ------------")
                lab("bary", "Y ------------")
                lab("barz", "Z ------------")
                lab("sat", "Saturação RW · RW sat: não · no")
                lab("mtq", "MTQ = [0 0 0] A·m²")
                lab("tau", "Distúrbio τ · Disturbance = [0 0 0] mN·m")
                lab("noise", "Ruído sensores · Sensor noise: ON")
                lab("level", "Nível τ · Torque level: Médio · Medium")
                lab("cam", "Câmera · Camera: Perseguição · Chase")
                lab("banner", BANNER_IDLE_PT)
                lab("help", keys_help_line())
                ui.Spacer(height=4)
                ui.Label("Modos · Modes")
                with ui.HStack(height=30):
                    ui.Button("D Detumble", clicked_fn=lambda: self._cmd({"type": "mode", "mode": "DETUMBLE"}))
                    ui.Button("S Sun-point", clicked_fn=lambda: self._cmd({"type": "mode", "mode": "SUN_POINT"}))
                    ui.Button("H Hold", clicked_fn=lambda: self._cmd({"type": "mode", "mode": "SUN_HOLD"}))
                with ui.HStack(height=30):
                    ui.Button("R Rate hold", clicked_fn=lambda: self._cmd({"type": "mode", "mode": "RATE_HOLD"}))
                    ui.Button("N Nadir", clicked_fn=lambda: self._cmd({"type": "mode", "mode": "NADIR"}))
                    ui.Button("A Auto", clicked_fn=lambda: self._cmd({"type": "auto"}))
                ui.Label("Câmera · Camera")
                with ui.HStack(height=30):
                    for p in PRESETS:
                        ui.Button(
                            p.label_en,
                            clicked_fn=lambda pid=p.id: self._cmd({"type": "camera", "preset": pid}),
                        )
                ui.Label("Distúrbio · Disturbance (segure o eixo)")
                with ui.HStack(height=32):
                    ui.Button("+X (1)", clicked_fn=lambda: self._cmd({"type": "axis", "axis": 0, "sign": 1}))
                    ui.Button("+Y (2)", clicked_fn=lambda: self._cmd({"type": "axis", "axis": 1, "sign": 1}))
                    ui.Button("+Z (3)", clicked_fn=lambda: self._cmd({"type": "axis", "axis": 2, "sign": 1}))
                with ui.HStack(height=32):
                    ui.Button("−X (4)", clicked_fn=lambda: self._cmd({"type": "axis", "axis": 0, "sign": -1}))
                    ui.Button("−Y (5)", clicked_fn=lambda: self._cmd({"type": "axis", "axis": 1, "sign": -1}))
                    ui.Button("−Z (6)", clicked_fn=lambda: self._cmd({"type": "axis", "axis": 2, "sign": -1}))
                ui.Button("Tumble aleatório · Random (T)", clicked_fn=lambda: self._cmd({"type": "tumble"}), height=34)
                ui.Button("Pulso +Y · Pulse +Y", clicked_fn=lambda: self._cmd({"type": "pulse", "axis": 1, "sign": 1}))
                ui.Button("Soltar torque · Release", clicked_fn=lambda: self._cmd({"type": "release"}))
                with ui.HStack(height=30):
                    for lv in TORQUE_LEVEL_ORDER:
                        ui.Button(
                            torque_badge(lv),
                            clicked_fn=lambda name=lv: self._cmd({"type": "torque_level", "level": name}),
                        )
                with ui.HStack(height=30):
                    ui.Button("I Ruído · Noise", clicked_fn=lambda: self._cmd({"type": "noise"}))
                    ui.Button("P Pausa · Pause", clicked_fn=lambda: self._cmd({"type": "pause"}))
                    ui.Button("W Reset RW", clicked_fn=lambda: self._cmd({"type": "wheels_reset"}))
                ui.Button("Esc Reset sim", clicked_fn=lambda: self._cmd({"type": "reset"}), height=32)

    def update(self, frame, engine_label: str) -> None:
        try:
            mode = Mode(frame.mode)
        except ValueError:
            mode = Mode.DETUMBLE
        rpm = np.asarray(frame.rw_rpm, dtype=float)
        frac = frame.rw_frac or (np.abs(rpm) / 6000.0).tolist()
        sat = frame.rw_sat or [False, False, False]
        axes = " ".join(frame.held_axes or []) or "—"
        if frame.paused:
            banner = f"{BANNER_PAUSE_PT}  /  {BANNER_PAUSE_EN}"
        elif frame.user_active:
            extra = "  ·  RW SAT" if frame.rw_any_sat else ""
            extra += "  ·  MTQ dump" if frame.mtq_dumping else ""
            banner = f"{BANNER_HIT_PT}  /  {BANNER_HIT_EN}  ({axes}){extra}"
        elif frame.mtq_dumping:
            banner = f"{BANNER_DUMP_PT}  /  {BANNER_DUMP_EN}"
        elif frame.rw_any_sat:
            banner = f"{BANNER_SAT_PT}  /  {BANNER_SAT_EN}"
        else:
            banner = f"{BANNER_IDLE_PT}  /  {BANNER_IDLE_EN}"
        wcmd = frame.omega_cmd_dps or [0.0, 0.0, 0.0]
        noise = "ON" if frame.sensor_noise else "OFF"
        sat_txt = "SIM · YES" if frame.rw_any_sat else "não · no"
        text = {
            "mode": f"{field_label('mode')}: {mode_badge(mode)}",
            "src": f"{field_label('src')}: {source_badge(frame.mode_source)}",
            "engine": f"FSW: {engine_label}",
            "t": f"{field_label('t')}  t = {frame.t:5.1f} s",
            "omega": f"{field_label('omega')} = {_fmt_vec(frame.omega_dps)} °/s",
            "wnorm": f"|ω| = {frame.omega_norm_dps:.1f} °/s",
            "wcmd": f"{field_label('wcmd')} = {_fmt_vec(wcmd)} °/s",
            "sun": f"{field_label('sun')} = {frame.sun_err_deg:5.1f} °",
            "nadir": f"{field_label('nadir')} = {frame.nadir_err_deg:5.1f} °",
            "rpm": f"{field_label('rpm')}  {_fmt_vec(rpm, 0)} RPM",
            "barx": f"X {_bar(frac[0])}  {rpm[0]:+.0f} RPM" + ("  SAT" if sat[0] else ""),
            "bary": f"Y {_bar(frac[1])}  {rpm[1]:+.0f} RPM" + ("  SAT" if sat[1] else ""),
            "barz": f"Z {_bar(frac[2])}  {rpm[2]:+.0f} RPM" + ("  SAT" if sat[2] else ""),
            "sat": f"{field_label('sat')}: {sat_txt}",
            "mtq": f"{field_label('mtq')} = {_fmt_vec(frame.mtq_am2 or [0, 0, 0], 2)} A·m²"
            + ("  DUMP" if frame.mtq_dumping else ""),
            "tau": f"{field_label('tau')} = {_fmt_vec(np.array(frame.tau_user)*1e3)} mN·m  ({axes})",
            "noise": f"{field_label('noise')}: {noise}",
            "level": f"{field_label('level')}: {torque_badge(frame.torque_level)}",
            "cam": f"{field_label('cam')}: {camera_badge(frame.camera)}",
            "banner": banner,
        }
        if self.enabled:
            for k, v in text.items():
                self._labels[k].text = v
        elif int(frame.t * 10) % 10 == 0:
            print(" | ".join(text[k] for k in ("mode", "t", "wnorm", "sun", "sat")))
