"""Portuguese + English HUD copy. Isaac overlay and WebGL markup must match this."""

from __future__ import annotations

from adcs_sim.constants import Mode, ModeSource

# Primary PT, secondary EN — shown as "PT · EN" on the designed HUD.
MODE_PT_EN: dict[Mode, tuple[str, str]] = {
    Mode.DETUMBLE: ("DETUMBLING", "Detumble"),
    Mode.SUN_POINT: ("APONTAMENTO SOLAR", "Sun-point"),
    Mode.SUN_HOLD: ("HOLD SOLAR", "Sun-point hold"),
    Mode.RATE_HOLD: ("HOLD DE TAXA", "Rate hold"),
    Mode.NADIR: ("NADIR LITE", "Nadir lite"),
}

SOURCE_PT_EN: dict[ModeSource, tuple[str, str]] = {
    ModeSource.AUTO: ("AUTO", "Auto sequence"),
    ModeSource.MANUAL: ("MANUAL", "Manual"),
}

CAMERA_PT_EN = {
    "chase": ("Perseguição", "Chase"),
    "profile": ("Perfil", "Profile"),
    "limb": ("Limbo", "Limb"),
    "sun": ("Sol", "Sun"),
    "wide": ("Aberta", "Wide"),
}

TORQUE_PT_EN = {
    "light": ("Leve", "Light"),
    "med": ("Médio", "Medium"),
    "hard": ("Forte", "Hard"),
}

FIELD_PT_EN = {
    "t": ("Tempo", "Time"),
    "mode": ("Modo", "Mode"),
    "src": ("Fonte", "Source"),
    "engine": ("FSW", "FSW"),
    "omega": ("ω corpo", "Body rate"),
    "wnorm": ("|ω|", "|ω|"),
    "wcmd": ("ω cmd", "ω cmd"),
    "sun": ("Erro solar", "Sun error"),
    "nadir": ("Erro nadir", "Nadir error"),
    "point": ("Erro de apontamento", "Pointing error"),
    "rpm": ("Rodas", "Wheels"),
    "sat": ("Saturação RW", "RW saturation"),
    "mtq": ("MTQ", "MTQ"),
    "u": ("u motor", "Motor u"),
    "tau": ("Distúrbio τ", "Disturbance τ"),
    "noise": ("Ruído sensores", "Sensor noise"),
    "level": ("Nível τ", "Torque level"),
    "cam": ("Câmera", "Camera"),
    "pause": ("Pausa", "Pause"),
    "eclipse": ("Eclipse", "Eclipse"),
    "css": ("CSS", "CSS"),
    "lesson": ("Aula", "Lesson"),
}

TITLE_PT = "ADCS CubeSat 2U"
TITLE_EN = "2U CubeSat ADCS"
KICKER_PT = "Isaac Sim · fallback WebGL"
KICKER_EN = "Isaac Sim · WebGL fallback"

BANNER_IDLE_PT = "LEO ~500 km · 3 RW · MTQ dump no campo B"
BANNER_IDLE_EN = "LEO ~500 km · 3 RW · MTQ momentum dump into B"
BANNER_HIT_PT = "DISTÚRBIO APLICADO — o ADCS está rejeitando o torque"
BANNER_HIT_EN = "DISTURBANCE ON — ADCS is rejecting the torque"
BANNER_SAT_PT = "RODA SATURADA — MTQ dump de momento no campo B"
BANNER_SAT_EN = "WHEEL SATURATED — MTQ dumping momentum into B"
BANNER_DUMP_PT = "MTQ DESAT — coils descarregam as rodas no B"
BANNER_DUMP_EN = "MTQ DESAT — coils dumping wheels into B"
BANNER_PAUSE_PT = "PAUSADO — física congelada (P continua)"
BANNER_PAUSE_EN = "PAUSED — physics frozen (P resumes)"
BANNER_ECLIPSE_PT = "ECLIPSE — CSS apagados; FSW segura a taxa"
BANNER_ECLIPSE_EN = "ECLIPSE — CSS dark; FSW holds rate"

# Class HUD: few buttons the lecturer actually presses.
KEYS_HELP_CLASS = [
    ("D S A", "modos · modes"),
    ("1–3  T", "distúrbio · disturbance"),
    ("C  7–0  arraste", "câmera · camera"),
    ("Esc / X", "reset sim"),
    ("M", "mais · more"),
]

# Full map behind the "Mais" toggle (keys still work with the panel closed).
KEYS_HELP_MORE = [
    ("D S H R N A", "modos · modes"),
    ("1–6  T", "distúrbio · disturbance"),
    ("Shift-arraste", "torque ponteiro · pointer torque"),
    ("E", "eclipse"),
    ("L", "aula · lesson"),
    ("[ ]", "nível τ · torque level"),
    ("I", "ruído · sensor noise"),
    ("C  7–0  arraste", "câmera · camera"),
    ("P", "pausa · pause"),
    ("W", "reset RW (demo)"),
    ("Esc / X", "reset sim"),
    ("M", "mais · more"),
]

KEYS_HELP = KEYS_HELP_CLASS
MAIS_PT = "Mais"
MAIS_EN = "More"


def mode_badge(mode: Mode | str) -> str:
    m = Mode(mode) if not isinstance(mode, Mode) else mode
    pt, en = MODE_PT_EN[m]
    return f"{pt} · {en}"


def source_badge(src: ModeSource | str) -> str:
    s = ModeSource(src) if not isinstance(src, ModeSource) else src
    pt, en = SOURCE_PT_EN[s]
    return f"{pt} · {en}"


def field_label(key: str) -> str:
    pt, en = FIELD_PT_EN[key]
    if pt == en:
        return pt
    return f"{pt} · {en}"


def field_pt(key: str) -> str:
    """Portuguese-only label for compact projector HUD rows."""
    return FIELD_PT_EN[key][0]


def camera_badge(preset: str) -> str:
    pt, en = CAMERA_PT_EN.get(preset, (preset, preset))
    return f"{pt} · {en}"


def torque_badge(level: str) -> str:
    pt, en = TORQUE_PT_EN.get(level, (level, level))
    return f"{pt} · {en}"


def keys_help_line(*, more: bool = False) -> str:
    items = KEYS_HELP_MORE if more else KEYS_HELP_CLASS
    return "   ".join(f"{k} {h}" for k, h in items)
