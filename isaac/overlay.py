"""Projector HUD overlay (omni.ui). Class chrome first; extras behind Mais."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from adcs_sim.camera import PRESETS
from adcs_sim.commands import apply_input
from adcs_sim.constants import TORQUE_LEVEL_ORDER, Mode
from adcs_sim.hud_copy import (
    BANNER_DUMP_EN,
    BANNER_DUMP_PT,
    BANNER_ECLIPSE_EN,
    BANNER_ECLIPSE_PT,
    BANNER_HIT_EN,
    BANNER_HIT_PT,
    BANNER_IDLE_EN,
    BANNER_IDLE_PT,
    BANNER_PAUSE_EN,
    BANNER_PAUSE_PT,
    BANNER_SAT_EN,
    BANNER_SAT_PT,
    MAIS_PT,
    TORQUE_PT_EN,
    camera_badge,
    field_pt,
    keys_help_line,
    mode_badge,
    source_badge,
)

INK = 0xFFF4F6F8
MUTED = 0xFFC8CED8
GOLD = 0xFFE8B84A
WARN = 0xFFF0A202

HERO = {"font_size": 22, "color": INK}
MODE = {"font_size": 18, "color": GOLD}
META = {"font_size": 14, "color": MUTED}
TITLE = {"font_size": 20, "color": INK}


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
        self.more = False
        self._labels = {}
        self._more_frame = None
        try:
            import omni.ui as ui

            self.ui = ui
            self.window = ui.Window("ADCS CubeSat 2U", width=420, height=620)
            self._build(ui)
            self.enabled = True
        except Exception as exc:
            print(f"[adcs] overlay omni.ui indisponível ({exc}); HUD no terminal.")
            self.ui = None

    def _cmd(self, payload: dict) -> None:
        result = apply_input(self.sim, payload)
        if result.camera:
            self.on_camera(result.camera)

    def _sync_more_help(self) -> None:
        if "help" in self._labels:
            self._labels["help"].text = keys_help_line(more=self.more)

    def toggle_more(self) -> bool:
        self.more = not self.more
        if self._more_frame is not None:
            try:
                self._more_frame.collapsed = not self.more
            except Exception:
                pass
        self._sync_more_help()
        return self.more

    def _on_more_collapsed(self, collapsed: bool) -> None:
        self.more = not bool(collapsed)
        self._sync_more_help()

    def _build(self, ui) -> None:
        def lab(name, text, style=META, height=0):
            kwargs = {"word_wrap": True, "style": style}
            if height:
                kwargs["height"] = height
            self._labels[name] = ui.Label(text, **kwargs)

        with self.window.frame:
            with ui.ScrollingFrame():
                with ui.VStack(spacing=6, height=0):
                    ui.Label("ADCS CubeSat 2U", height=28, style=TITLE)
                    lab("mode", "DETUMBLING · Detumble", MODE, 26)
                    lab("src", "AUTO")
                    lab("wnorm", "|ω|  0.0 °/s", HERO, 28)
                    lab("sun", "Sol  — °", HERO, 28)
                    lab("ecl", "Sol: CSS OK")
                    ui.Spacer(height=6)
                    lab("t", "t = 0.0 s")
                    lab("engine", "FSW: —")
                    lab("omega", "ω = [0 0 0] °/s")
                    lab("rpm", "Rodas")
                    lab("barx", "X ------------")
                    lab("bary", "Y ------------")
                    lab("barz", "Z ------------")
                    lab("sat", "RW: OK")
                    lab("tau", "τ = [0 0 0] mN·m")
                    lab("cam", "Câmera: Chase")
                    lab("banner", BANNER_IDLE_PT, META)
                    ui.Spacer(height=8)
                    ui.Label("Modo", style=META)
                    with ui.HStack(height=32):
                        ui.Button(
                            "D Detumble",
                            clicked_fn=lambda: self._cmd({"type": "mode", "mode": "DETUMBLE"}),
                        )
                        ui.Button(
                            "S Sun-point",
                            clicked_fn=lambda: self._cmd({"type": "mode", "mode": "SUN_POINT"}),
                        )
                        ui.Button("A Auto", clicked_fn=lambda: self._cmd({"type": "auto"}))
                    ui.Spacer(height=6)
                    ui.Label("Distúrbio — 1–3 / T", style={"font_size": 14, "color": WARN})
                    with ui.HStack(height=32):
                        ui.Button(
                            "+X (1)",
                            clicked_fn=lambda: self._cmd({"type": "axis", "axis": 0, "sign": 1}),
                        )
                        ui.Button(
                            "+Y (2)",
                            clicked_fn=lambda: self._cmd({"type": "axis", "axis": 1, "sign": 1}),
                        )
                        ui.Button(
                            "+Z (3)",
                            clicked_fn=lambda: self._cmd({"type": "axis", "axis": 2, "sign": 1}),
                        )
                    ui.Button(
                        "T  Tumble", clicked_fn=lambda: self._cmd({"type": "tumble"}), height=34
                    )
                    ui.Spacer(height=6)
                    ui.Label("Câmera", style=META)
                    with ui.HStack(height=32):
                        for p in PRESETS:
                            ui.Button(
                                p.label_en,
                                clicked_fn=lambda pid=p.id: self._cmd(
                                    {"type": "camera", "preset": pid}
                                ),
                            )
                    ui.Button(
                        "Esc Reset", clicked_fn=lambda: self._cmd({"type": "reset"}), height=34
                    )
                    ui.Spacer(height=8)
                    self._more_frame = ui.CollapsableFrame(
                        f"{MAIS_PT}  (M)", collapsed=True, height=0
                    )
                    try:
                        self._more_frame.set_collapsed_changed_fn(self._on_more_collapsed)
                    except Exception:
                        pass
                    with self._more_frame:
                        with ui.VStack(spacing=6, height=0):
                            lab("wcmd", "ω cmd = [0 0 0] °/s")
                            lab("nadir", f"{field_pt('nadir')} = —")
                            lab("mtq", "MTQ = [0 0 0] A·m²")
                            lab("noise", "Ruído: ON")
                            lab("level", "Nível: Médio")
                            with ui.HStack(height=32):
                                ui.Button(
                                    "H Hold",
                                    clicked_fn=lambda: self._cmd(
                                        {"type": "mode", "mode": "SUN_HOLD"}
                                    ),
                                )
                                ui.Button(
                                    "R Rate",
                                    clicked_fn=lambda: self._cmd(
                                        {"type": "mode", "mode": "RATE_HOLD"}
                                    ),
                                )
                                ui.Button(
                                    "N Nadir",
                                    clicked_fn=lambda: self._cmd({"type": "mode", "mode": "NADIR"}),
                                )
                            with ui.HStack(height=32):
                                ui.Button(
                                    "−X (4)",
                                    clicked_fn=lambda: self._cmd(
                                        {"type": "axis", "axis": 0, "sign": -1}
                                    ),
                                )
                                ui.Button(
                                    "−Y (5)",
                                    clicked_fn=lambda: self._cmd(
                                        {"type": "axis", "axis": 1, "sign": -1}
                                    ),
                                )
                                ui.Button(
                                    "−Z (6)",
                                    clicked_fn=lambda: self._cmd(
                                        {"type": "axis", "axis": 2, "sign": -1}
                                    ),
                                )
                            ui.Button(
                                "Pulso +Y",
                                clicked_fn=lambda: self._cmd(
                                    {"type": "pulse", "axis": 1, "sign": 1}
                                ),
                            )
                            ui.Button(
                                "Soltar torque", clicked_fn=lambda: self._cmd({"type": "release"})
                            )
                            with ui.HStack(height=32):
                                for lv in TORQUE_LEVEL_ORDER:
                                    ui.Button(
                                        TORQUE_PT_EN[lv][0],
                                        clicked_fn=lambda name=lv: self._cmd(
                                            {"type": "torque_level", "level": name}
                                        ),
                                    )
                            with ui.HStack(height=32):
                                ui.Button(
                                    "I Ruído", clicked_fn=lambda: self._cmd({"type": "noise"})
                                )
                                ui.Button(
                                    "P Pausa", clicked_fn=lambda: self._cmd({"type": "pause"})
                                )
                                ui.Button(
                                    "W RW", clicked_fn=lambda: self._cmd({"type": "wheels_reset"})
                                )
                            with ui.HStack(height=32):
                                ui.Button(
                                    "E Eclipse", clicked_fn=lambda: self._cmd({"type": "eclipse"})
                                )
                                ui.Button(
                                    "L Aula", clicked_fn=lambda: self._cmd({"type": "lesson"})
                                )
                    lab("lesson", "")
                    lab("help", keys_help_line(more=False), META)

    def update(self, frame, engine_label: str) -> None:
        try:
            mode = Mode(frame.mode)
        except ValueError:
            mode = Mode.DETUMBLE
        rpm = np.asarray(frame.rw_rpm, dtype=float)
        frac = frame.rw_frac or (np.abs(rpm) / 6000.0).tolist()
        sat = frame.rw_sat or [False, False, False]
        axes = " ".join(frame.held_axes or []) or "—"
        ecl = float(getattr(frame, "eclipse", 0.0) or 0.0)
        sun_ok = bool(getattr(frame, "sun_valid", True)) and ecl < 0.5
        if frame.paused:
            banner = f"{BANNER_PAUSE_PT}  /  {BANNER_PAUSE_EN}"
        elif frame.user_active:
            extra = "  ·  RW SAT" if frame.rw_any_sat else ""
            extra += "  ·  MTQ dump" if frame.mtq_dumping else ""
            banner = f"{BANNER_HIT_PT}  /  {BANNER_HIT_EN}  ({axes}){extra}"
        elif frame.mtq_dumping:
            banner = f"{BANNER_DUMP_PT}  /  {BANNER_DUMP_EN}"
        elif ecl >= 0.5:
            banner = f"{BANNER_ECLIPSE_PT}  /  {BANNER_ECLIPSE_EN}"
        elif frame.rw_any_sat:
            banner = f"{BANNER_SAT_PT}  /  {BANNER_SAT_EN}"
        else:
            banner = f"{BANNER_IDLE_PT}  /  {BANNER_IDLE_EN}"
        lesson = ""
        if getattr(frame, "lesson_on", False):
            lesson = (
                f"Aula {frame.lesson_index}/{frame.lesson_total}  {frame.lesson_clock}  —  "
                f"{frame.lesson_pt}"
            )
        wcmd = frame.omega_cmd_dps or [0.0, 0.0, 0.0]
        noise = "ON" if frame.sensor_noise else "OFF"
        sat_txt = "SAT" if frame.rw_any_sat else "OK"
        text = {
            "mode": mode_badge(mode),
            "src": source_badge(frame.mode_source),
            "engine": f"FSW: {engine_label}",
            "t": f"t = {frame.t:5.1f} s",
            "omega": f"ω = {_fmt_vec(frame.omega_dps)} °/s",
            "wnorm": f"|ω|  {frame.omega_norm_dps:.1f} °/s",
            "wcmd": f"ω cmd = {_fmt_vec(wcmd)} °/s",
            "sun": "Sol  —  CSS" if not sun_ok else f"Sol  {frame.sun_err_deg:5.1f} °",
            "ecl": "ECLIPSE · CSS DARK" if ecl >= 0.5 else "Sol: CSS OK",
            "nadir": f"{field_pt('nadir')} = {frame.nadir_err_deg:5.1f} °",
            "rpm": f"{field_pt('rpm')}  {_fmt_vec(rpm, 0)} RPM",
            "barx": f"X {_bar(frac[0])}  {rpm[0]:+.0f}" + ("  SAT" if sat[0] else ""),
            "bary": f"Y {_bar(frac[1])}  {rpm[1]:+.0f}" + ("  SAT" if sat[1] else ""),
            "barz": f"Z {_bar(frac[2])}  {rpm[2]:+.0f}" + ("  SAT" if sat[2] else ""),
            "sat": f"RW: {sat_txt}",
            "mtq": f"MTQ = {_fmt_vec(frame.mtq_am2 or [0, 0, 0], 2)} A·m²"
            + ("  DUMP" if frame.mtq_dumping else ""),
            "tau": f"τ = {_fmt_vec(np.array(frame.tau_user) * 1e3)} mN·m  ({axes})",
            "noise": f"Ruído: {noise}",
            "level": f"Nível: {TORQUE_PT_EN.get(frame.torque_level, (frame.torque_level, ''))[0]}",
            "cam": f"Câmera: {camera_badge(frame.camera)}",
            "banner": banner,
            "lesson": lesson,
        }
        if self.enabled:
            for k, v in text.items():
                if k in self._labels:
                    self._labels[k].text = v
        elif int(frame.t * 10) % 10 == 0:
            print(" | ".join(text[k] for k in ("mode", "t", "wnorm", "sun", "sat")))
