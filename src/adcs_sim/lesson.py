"""2-minute on-screen class script. Shared by Isaac overlay and WebGL HUD."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class LessonAction(str, Enum):
    NONE = "none"
    SUN_POINT = "sun_point"
    ECLIPSE = "eclipse"
    DAYSIDE = "dayside"


@dataclass(frozen=True)
class Beat:
    t0: float
    t1: float
    pt: str
    en: str
    action: LessonAction = LessonAction.NONE


LESSON_S = 120.0

# Six beats, ~2 minutes. Actions fire once when the beat starts so an
# unattended projector still shows sun-point and eclipse.
BEATS: tuple[Beat, ...] = (
    Beat(
        0.0,
        18.0,
        "CubeSat 2U em LEO a 500 km. A Terra no fundo tem o tamanho angular real.",
        "2U CubeSat in 500 km LEO. Earth is true angular size.",
    ),
    Beat(
        18.0,
        36.0,
        "Detumbling. Três rodas de reação amortecem |ω|.",
        "Detumble. Three reaction wheels kill the body rate.",
    ),
    Beat(
        36.0,
        55.0,
        "Apontamento solar. A face dourada +Z vai para o Sol.",
        "Sun-point. Gold +Z face tracks the Sun.",
        LessonAction.SUN_POINT,
    ),
    Beat(
        55.0,
        80.0,
        "Segure 1–6 ou T. A seta laranja é o torque — o ADCS rejeita. Shift-arraste também.",
        "Hold 1–6 or T. Orange arrow is your torque — ADCS rejects it. Shift-drag works too.",
    ),
    Beat(
        80.0,
        105.0,
        "Eclipse. A Terra tapa o Sol. CSS apaga; sem Sol o FSW segura a taxa.",
        "Eclipse. Earth blocks the Sun. CSS go dark; FSW holds rate.",
        LessonAction.ECLIPSE,
    ),
    Beat(
        105.0,
        LESSON_S,
        "Sensores 2U: gyro, mag, CSS, GPS. FSW Basilisk; a dinâmica é nossa.",
        "2U sensors: gyro, mag, CSS, GPS. Basilisk FSW; dynamics are ours.",
        LessonAction.DAYSIDE,
    ),
)


def beat_at(elapsed_s: float) -> tuple[int, Beat]:
    """Return 0-based index and beat for lesson elapsed time."""
    t = max(0.0, float(elapsed_s))
    if t >= LESSON_S:
        return len(BEATS) - 1, BEATS[-1]
    for i, beat in enumerate(BEATS):
        if beat.t0 <= t < beat.t1:
            return i, beat
    return len(BEATS) - 1, BEATS[-1]


def clock_label(elapsed_s: float) -> str:
    t = int(max(0.0, min(LESSON_S, float(elapsed_s))))
    return f"{t // 60}:{t % 60:02d}"
