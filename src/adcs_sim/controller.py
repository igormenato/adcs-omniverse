"""FSW: Basilisk cssWlsEst + sunSafePoint + hillPoint + mrpFeedback + MTQ dump."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class ControlRef:
    omega_cmd: np.ndarray = field(default_factory=lambda: np.zeros(3))


def engine_banner() -> str:
    return "Basilisk 6DOF + RWs + MTQ + cssWlsEst + sunSafePoint + hillPoint"
