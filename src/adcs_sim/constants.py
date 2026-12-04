"""Vehicle, orbit, actuator, demo, and mode constants."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np
from Basilisk.utilities import orbitalMotion


class Mode(StrEnum):
    DETUMBLE = "DETUMBLE"
    SUN_POINT = "SUN_POINT"
    SUN_HOLD = "SUN_HOLD"
    RATE_HOLD = "RATE_HOLD"
    NADIR = "NADIR"


class ModeSource(StrEnum):
    AUTO = "auto"
    MANUAL = "manual"


# --- Earth / orbit (from Basilisk orbitalMotion) ---
MU_EARTH = float(orbitalMotion.MU_EARTH * 1e9)  # m^3/s^2
R_EARTH = float(orbitalMotion.REQ_EARTH * 1e3)  # m
W_EARTH = float(orbitalMotion.OMEGA_EARTH)  # rad/s
MAG_DIPOLE = 7.94e15  # T m^3, dipole moment
ALTITUDE_M = 500.0e3
INCLINATION_DEG = 51.6
SUN_ECI0 = np.array([1.0, 0.15, 0.05], dtype=float)

# --- 2U CubeSat (10 x 10 x 20 cm visual envelope; +Z is the long/sun axis) ---
MASS_KG = 2.6
SIZE_XYZ_M = (0.10, 0.10, 0.20)


def _box_inertia(mass: float, size: tuple[float, float, float]) -> np.ndarray:
    x, y, z = size
    ixx = mass / 12.0 * (y * y + z * z)
    iyy = mass / 12.0 * (x * x + z * z)
    izz = mass / 12.0 * (x * x + y * y)
    return np.diag([ixx, iyy, izz])


INERTIA_B = _box_inertia(MASS_KG, SIZE_XYZ_M)

# --- Reaction wheels (3-axis, body-aligned) ---
RW_INERTIA = 1.5e-5  # kg m^2
RW_U_MAX = 3.0e-3  # N·m
RW_RPM_MAX = 6000.0
RW_GS = np.eye(3)
RW_SAT_FRAC = 0.92  # HUD / flag threshold vs mechanical stop

# Residual dipole (A·m^2) — cheap disturbance
RESIDUAL_DIPOLE_B = np.array([0.04, -0.02, 0.01], dtype=float)

# Magnetorquers (body-aligned coils). Dipole is demo-scaled so a saturated
# 2U wheel (~9 mN·m·s) dumps in tens of seconds at LEO |B|~3e-5 T.
# Flight 2U rods are typically 0.2–2 A·m²; keep the law (m = k h×B / |B|²).
MTQ_M_MAX = 150.0  # A·m², teaching-scaled so |m×B| can match RW u_max at LEO |B|
MTQ_K_DUMP = 0.25
MTQ_K_BDOT = 4.0e5  # A·m² / (rad/s · T) — B-dot rate damp while dumping
MTQ_DUMP_ON_FRAC = 0.70
MTQ_DUMP_OFF_FRAC = 0.35

# Sun face: body +Z. Nadir lite: body −Z toward Earth.
SUN_BODY_CMD = np.array([0.0, 0.0, 1.0], dtype=float)
NADIR_BODY_CMD = np.array([0.0, 0.0, -1.0], dtype=float)

# Interactive disturbance (class highlight). Levels are hold-to-apply body torque.
USER_TORQUE_NM = 8.0e-3
TORQUE_LEVELS = {
    "light": 4.0e-3,
    "med": 8.0e-3,
    "hard": 16.0e-3,
}
TORQUE_LEVEL_ORDER = ("light", "med", "hard")
TUMBLE_IMPULSE_DPS = 18.0  # random delta-omega on T

# Timing
PHYSICS_HZ = 100
CONTROL_HZ = 10
DETUMBLE_S = 30.0
DEMO_S = 90.0


@dataclass
class CubeSat2U:
    mass_kg: float = MASS_KG
    size_xyz_m: tuple[float, float, float] = SIZE_XYZ_M
    inertia_b: np.ndarray = field(default_factory=lambda: INERTIA_B.copy())
    rw_inertia: float = RW_INERTIA
    rw_u_max: float = RW_U_MAX
    rw_rpm_max: float = RW_RPM_MAX
    rw_gs: np.ndarray = field(default_factory=lambda: RW_GS.copy())
    residual_dipole_b: np.ndarray = field(default_factory=lambda: RESIDUAL_DIPOLE_B.copy())
    mtq_m_max: float = MTQ_M_MAX
    mtq_k_dump: float = MTQ_K_DUMP
    mtq_k_bdot: float = MTQ_K_BDOT
    mtq_dump_on: float = MTQ_DUMP_ON_FRAC
    mtq_dump_off: float = MTQ_DUMP_OFF_FRAC
    sun_body_cmd: np.ndarray = field(default_factory=lambda: SUN_BODY_CMD.copy())
    nadir_body_cmd: np.ndarray = field(default_factory=lambda: NADIR_BODY_CMD.copy())


@dataclass
class DemoConfig:
    altitude_m: float = ALTITUDE_M
    inclination_deg: float = INCLINATION_DEG
    physics_hz: int = PHYSICS_HZ
    control_hz: int = CONTROL_HZ
    detumble_s: float = DETUMBLE_S
    duration_s: float = DEMO_S
    seed: int = 7
    scripted_tumble_s: float | None = 48.0
    sensor_noise: bool = True
    auto_modes: bool = True
