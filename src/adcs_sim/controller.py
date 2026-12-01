"""FSW factory: Basilisk cssWlsEst+sunSafePoint+mrpFeedback+MTQ dump, else in-repo PD."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np

from adcs_sim.constants import CubeSat2U, Mode
from adcs_sim.controller_bsk import BasiliskFswController
from adcs_sim.controller_pd import RwPdController
from adcs_sim.sensors import SensorSample

log = logging.getLogger("adcs")


@dataclass
class ControlRef:
    """Extra FSW references that are not sensor measurements."""

    omega_cmd: np.ndarray = field(default_factory=lambda: np.zeros(3))


class Controller(Protocol):
    name: str

    def compute(
        self,
        mode: Mode,
        sensors: SensorSample,
        rw_omega: np.ndarray,
        ref: ControlRef | None = None,
    ) -> np.ndarray: ...


def try_basilisk(vehicle: CubeSat2U, dt_s: float) -> Controller | None:
    try:
        import Basilisk  # optional runtime probe; numpy/protobuf may clash with Isaac

        ctrl = BasiliskFswController(vehicle, dt_s=dt_s)
        log.info(
            "FSW engine: Basilisk %s (cssWlsEst + sunSafePoint + mrpFeedback + MTQ dump)",
            getattr(Basilisk, "__version__", "ok"),
        )
        return ctrl
    except Exception as exc:
        log.warning("Basilisk FSW unavailable (%s); using in-repo RW PD.", exc)
        return None


def make_controller(vehicle: CubeSat2U, engine: str = "auto", dt_s: float = 0.1) -> Controller:
    engine = (engine or "auto").lower()
    if engine == "pd":
        log.info("FSW engine: in-repo RW PD (forced)")
        return RwPdController(vehicle)
    if engine in ("bsk", "basilisk", "auto"):
        ctrl = try_basilisk(vehicle, dt_s)
        if ctrl is not None:
            return ctrl
        if engine != "auto":
            log.warning("Requested Basilisk but import/init failed; falling back to PD.")
        return RwPdController(vehicle)
    raise ValueError(f"Unknown engine '{engine}' (use auto|bsk|pd)")


def engine_banner(ctrl: Any) -> str:
    name = getattr(ctrl, "name", type(ctrl).__name__)
    if name == "bsk":
        return "Basilisk FSW  cssWlsEst + sunSafePoint MRP + MTQ dump"
    return "PD local  detumble + apontamento solar (RW)"
