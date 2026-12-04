"""Basilisk FSW: cssWlsEst, sunSafePoint, hillPoint/attTrackingError, mrpFeedback, RW & MTQ dump.

Attaches directly to a shared ``SimBaseClass`` via message ports (or runs
standalone in ``compute()``) without importing simulation plant modules.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from adcs_sim.constants import CubeSat2U, Mode
from adcs_sim.math_so3 import normalize
from adcs_sim.sensors import CSS_FACES, SensorSample

_CSS_THRESH = 0.15
_IDENTITY_3 = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
# Maps Hill frame {R1=+r_hat (zenith), R2=along-track, R3=orbit-normal} so that
# body -Z aligns with nadir (-r_hat): C_R0_R has columns [R2, R3, R1].
_NADIR_SIGMA_R0R = [-1.0 / 3.0, -1.0 / 3.0, -1.0 / 3.0]


class BasiliskFswController:
    """Basilisk flight software stack."""

    name = "bsk"
    owns_mtq = True

    def __init__(
        self,
        vehicle: CubeSat2U,
        dt_s: float = 0.1,
        *,
        sim: Any = None,
        links: dict[str, Any] | None = None,
    ):
        from Basilisk.architecture import messaging
        from Basilisk.fswAlgorithms import (
            attTrackingError,
            cssWlsEst,
            dipoleMapping,
            hillPoint,
            mrpFeedback,
            mtbFeedforward,
            mtbMomentumManagementSimple,
            rwMotorTorque,
            sunSafePoint,
            tamComm,
            torque2Dipole,
        )
        from Basilisk.utilities import SimulationBaseClass, macros

        self.vehicle = vehicle
        self._macros = macros
        self._messaging = messaging
        self.dt_s = dt_s
        self.dt_ns = macros.sec2nano(dt_s)
        self._standalone = sim is None

        if sim is None:
            sim = SimulationBaseClass.SimBaseClass()
            if hasattr(sim, "SetProgressBar"):
                sim.SetProgressBar(False)
        self.sim = sim

        fsw = sim.CreateNewProcess("fsw", 10)
        fsw.addTask(sim.CreateNewTask("fswPreTask", self.dt_ns), 15)
        fsw.addTask(sim.CreateNewTask("sspTask", self.dt_ns), 12)
        fsw.addTask(sim.CreateNewTask("nadirTask", self.dt_ns), 11)
        fsw.addTask(sim.CreateNewTask("fswPostTask", self.dt_ns), 10)

        self.css_est = cssWlsEst.cssWlsEst()
        self.css_est.ModelTag = "cssWlsEst"
        self.css_est.useWeights = False
        self.css_est.sensorUseThresh = _CSS_THRESH

        self.tam = tamComm.tamComm()
        self.tam.ModelTag = "tamComm"
        self.tam.dcm_BS = list(_IDENTITY_3)

        self.ssp = sunSafePoint.sunSafePoint()
        self.ssp.ModelTag = "sunSafePoint"
        self.ssp.sHatBdyCmd = vehicle.sun_body_cmd.tolist()
        # Eclipse / CSS-dark: |s| below this -> sigma_BR = 0 and rate-damp to omega_RN_B.
        self.ssp.minUnitMag = _CSS_THRESH
        self.ssp.smallAngle = 0.1 * macros.D2R
        self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
        self.ssp.sunAxisSpinRate = 0.0

        self.hill = hillPoint.hillPoint()
        self.hill.ModelTag = "hillPoint"

        self.att_err = attTrackingError.attTrackingError()
        self.att_err.ModelTag = "attTrackingError"
        self.att_err.sigma_R0R = list(_NADIR_SIGMA_R0R)

        # CubeSat-scale MRP PD (Basilisk textbook gains assume a much larger I).
        self._k_acquire = 0.018
        self._p_acquire = 0.012
        self._k_hold = 0.028
        self._p_hold = 0.016
        self.mrp = mrpFeedback.mrpFeedback()
        self.mrp.ModelTag = "mrpFeedback"
        self.mrp.K = self._k_acquire
        self.mrp.P = self._p_acquire
        self.mrp.Ki = -1.0
        self.mrp.integralLimit = 0.1

        self.mtb_mm = mtbMomentumManagementSimple.mtbMomentumManagementSimple()
        self.mtb_mm.ModelTag = "mtbMomentumManagementSimple"
        self.mtb_mm.Kp = 0.0

        self.t2d = torque2Dipole.torque2Dipole()
        self.t2d.ModelTag = "torque2Dipole"

        self.dip_map = dipoleMapping.dipoleMapping()
        self.dip_map.ModelTag = "dipoleMapping"
        self.dip_map.steeringMatrix = list(_IDENTITY_3)

        self.mtb_ff = mtbFeedforward.mtbFeedforward()
        self.mtb_ff.ModelTag = "mtbFeedforward"

        self.rwm = rwMotorTorque.rwMotorTorque()
        self.rwm.ModelTag = "rwMotorTorque"
        self.rwm.controlAxes_B = list(_IDENTITY_3)

        self.css_cfg_msg = messaging.CSSConfigMsg()
        self.veh_msg = messaging.VehicleConfigMsg()
        self.rw_cfg_msg = messaging.RWArrayConfigMsg()
        self.mtb_cfg_msg = messaging.MTBArrayConfigMsg()
        self.zero_sun_msg = messaging.NavAttMsg().write(messaging.NavAttMsgPayload())

        css_cfg = messaging.CSSConfigMsgPayload()
        css_cfg.nCSS = len(CSS_FACES)
        units = []
        for hat in CSS_FACES:
            unit = messaging.CSSUnitConfigMsgPayload()
            unit.CBias = 1.0
            unit.nHat_B = np.asarray(hat, dtype=float).reshape(3).tolist()
            units.append(unit)
        css_cfg.cssVals = units
        self.css_cfg_msg.write(css_cfg)

        mtb_cfg = messaging.MTBArrayConfigMsgPayload()
        mtb_cfg.numMTB = 3
        mtb_cfg.GtMatrix_B = list(_IDENTITY_3)
        mtb_cfg.maxMtbDipoles = [float(vehicle.mtq_m_max)] * 3
        self.mtb_cfg_msg.write(mtb_cfg)

        veh = messaging.VehicleConfigMsgPayload()
        veh.ISCPntB_B = vehicle.inertia_b.flatten().tolist()
        veh.CoM_B = [0.0, 0.0, 0.0]
        veh.massSC = float(vehicle.mass_kg)
        self.veh_msg.write(veh)

        rw = messaging.RWArrayConfigMsgPayload()
        rw.numRW = 3
        gs = vehicle.rw_gs
        rw.GsMatrix_B = gs.flatten().tolist()
        rw.JsList = [vehicle.rw_inertia] * 3
        rw.uMax = [vehicle.rw_u_max] * 3
        self.rw_cfg_msg.write(rw)

        if links is None:
            self.att_nav_msg = messaging.NavAttMsg()
            self.trans_nav_msg = messaging.NavTransMsg()
            self.sun_msg = messaging.NavAttMsg()
            self.css_data_msg = messaging.CSSArraySensorMsg()
            self.tam_in_msg = messaging.TAMSensorMsg()
            self.rw_spd_msg = messaging.RWSpeedMsg()

            self.css_est.cssDataInMsg.subscribeTo(self.css_data_msg)
            self.tam.tamInMsg.subscribeTo(self.tam_in_msg)
            self.ssp.imuInMsg.subscribeTo(self.att_nav_msg)
            self.ssp.sunDirectionInMsg.subscribeTo(self.sun_msg)
            self.hill.transNavInMsg.subscribeTo(self.trans_nav_msg)
            self.att_err.attNavInMsg.subscribeTo(self.att_nav_msg)
            self.mrp.rwSpeedsInMsg.subscribeTo(self.rw_spd_msg)
            self.mtb_mm.rwSpeedsInMsg.subscribeTo(self.rw_spd_msg)
        else:
            self.att_nav_msg = links["att_nav"]
            self.trans_nav_msg = links["trans_nav"]
            self.sun_msg = None
            self.css_data_msg = links["css_data"]
            self.tam_in_msg = links["tam"]
            self.rw_spd_msg = links["rw_speed"]

            self.css_est.cssDataInMsg.subscribeTo(self.css_data_msg)
            self.tam.tamInMsg.subscribeTo(self.tam_in_msg)
            self.ssp.imuInMsg.subscribeTo(self.att_nav_msg)
            self.ssp.sunDirectionInMsg.subscribeTo(self.zero_sun_msg)
            self.hill.transNavInMsg.subscribeTo(self.trans_nav_msg)
            self.att_err.attNavInMsg.subscribeTo(self.att_nav_msg)
            self.mrp.rwSpeedsInMsg.subscribeTo(self.rw_spd_msg)
            self.mtb_mm.rwSpeedsInMsg.subscribeTo(self.rw_spd_msg)
            if "rw_cmd_in" in links:
                links["rw_cmd_in"].subscribeTo(self.rwm.rwMotorTorqueOutMsg)
            # Otherwise the plant relays the motor command itself (wheel unwind).
            links["mtb_cmd_in"].subscribeTo(self.dip_map.dipoleRequestMtbOutMsg)

        self.css_est.cssConfigInMsg.subscribeTo(self.css_cfg_msg)
        self.att_err.attRefInMsg.subscribeTo(self.hill.attRefOutMsg)
        self.mrp.guidInMsg.subscribeTo(self.ssp.attGuidanceOutMsg)
        self.mrp.vehConfigInMsg.subscribeTo(self.veh_msg)
        self.mrp.rwParamsInMsg.subscribeTo(self.rw_cfg_msg)
        self.mtb_mm.rwParamsInMsg.subscribeTo(self.rw_cfg_msg)
        self.t2d.tauRequestInMsg.subscribeTo(self.mtb_mm.tauMtbRequestOutMsg)
        self.t2d.tamSensorBodyInMsg.subscribeTo(self.tam.tamOutMsg)
        self.dip_map.dipoleRequestBodyInMsg.subscribeTo(self.t2d.dipoleRequestOutMsg)
        self.dip_map.mtbArrayConfigParamsInMsg.subscribeTo(self.mtb_cfg_msg)
        self.mtb_ff.vehControlInMsg.subscribeTo(self.mrp.cmdTorqueOutMsg)
        self.mtb_ff.dipoleRequestMtbInMsg.subscribeTo(self.dip_map.dipoleRequestMtbOutMsg)
        self.mtb_ff.tamSensorBodyInMsg.subscribeTo(self.tam.tamOutMsg)
        self.mtb_ff.mtbArrayConfigParamsInMsg.subscribeTo(self.mtb_cfg_msg)
        self.rwm.vehControlInMsg.subscribeTo(self.mtb_ff.vehControlOutMsg)
        self.rwm.rwParamsInMsg.subscribeTo(self.rw_cfg_msg)

        sim.AddModelToTask("fswPreTask", self.css_est)
        sim.AddModelToTask("fswPreTask", self.tam)
        sim.AddModelToTask("sspTask", self.ssp)
        sim.AddModelToTask("nadirTask", self.hill)
        sim.AddModelToTask("nadirTask", self.att_err)
        sim.AddModelToTask("fswPostTask", self.mrp)
        sim.AddModelToTask("fswPostTask", self.mtb_mm)
        sim.AddModelToTask("fswPostTask", self.t2d)
        sim.AddModelToTask("fswPostTask", self.dip_map)
        sim.AddModelToTask("fswPostTask", self.mtb_ff)
        sim.AddModelToTask("fswPostTask", self.rwm)

        self.sun_angle_err = 0.0
        self.sigma_br = np.zeros(3)
        self.sun_hat_wls = np.zeros(3)
        self.dumping = False
        self.mtq_dipole = np.zeros(3)
        self._active_mode: Mode | None = None

        if self._standalone:
            self.sim.InitializeSimulation()
            self.post_init()

    @classmethod
    def attach(
        cls,
        vehicle: CubeSat2U,
        sim: Any,
        dt_s: float,
        links: dict[str, Any],
    ) -> BasiliskFswController:
        """Attach FSW tasks directly onto an existing Basilisk SimBaseClass."""
        return cls(vehicle, dt_s=dt_s, sim=sim, links=links)

    def post_init(self) -> None:
        self._active_mode = Mode.DETUMBLE

    def reset(self) -> None:
        self.dumping = False
        self.mtq_dipole[:] = 0.0
        self.mtb_mm.Kp = 0.0
        self.sun_angle_err = 0.0
        self.sigma_br[:] = 0.0
        self.sun_hat_wls[:] = 0.0
        self._active_mode = None

    def _update_dump(self, rw_omega: np.ndarray) -> None:
        wmax = self.vehicle.rw_rpm_max * 2.0 * np.pi / 60.0
        frac = np.abs(np.asarray(rw_omega, dtype=float).reshape(3)) / max(wmax, 1e-12)
        mx = float(np.max(frac))
        if self.dumping:
            self.dumping = mx > self.vehicle.mtq_dump_off
        else:
            self.dumping = mx > self.vehicle.mtq_dump_on
        self.mtb_mm.Kp = float(self.vehicle.mtq_k_dump) if self.dumping else 0.0

    def _configure_mode(self, mode: Mode, omega_cmd: np.ndarray) -> None:
        if mode is Mode.NADIR:
            if self._active_mode is not Mode.NADIR:
                self.mrp.guidInMsg.subscribeTo(self.att_err.attGuidOutMsg)
            self.mrp.K = self._k_acquire
            self.mrp.P = self._p_acquire
            self._active_mode = mode
            return

        if self._active_mode is Mode.NADIR or self._active_mode is None:
            self.mrp.guidInMsg.subscribeTo(self.ssp.attGuidanceOutMsg)

        if mode is Mode.DETUMBLE:
            if not self._standalone and self._active_mode is not Mode.DETUMBLE:
                self.ssp.sunDirectionInMsg.subscribeTo(self.zero_sun_msg)
            self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
            self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            self.mrp.K = self._k_acquire
            self.mrp.P = self._p_acquire
        elif mode is Mode.RATE_HOLD:
            if not self._standalone and self._active_mode is not Mode.RATE_HOLD:
                self.ssp.sunDirectionInMsg.subscribeTo(self.zero_sun_msg)
            self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
            self.ssp.omega_RN_B = omega_cmd.tolist()
            self.mrp.K = self._k_acquire
            self.mrp.P = self._p_hold
        elif mode is Mode.SUN_HOLD:
            if not self._standalone and self._active_mode is not Mode.SUN_HOLD:
                self.ssp.sunDirectionInMsg.subscribeTo(self.css_est.navStateOutMsg)
            self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
            self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            self.mrp.K = self._k_hold
            self.mrp.P = self._p_hold
        elif mode is Mode.SUN_POINT:
            if not self._standalone and self._active_mode is not Mode.SUN_POINT:
                self.ssp.sunDirectionInMsg.subscribeTo(self.css_est.navStateOutMsg)
            self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
            self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            self.mrp.K = self._k_acquire
            self.mrp.P = self._p_acquire
        else:
            _never: Mode = mode
            raise ValueError(f"unhandled mode {_never}")
        self._active_mode = mode

    def prepare(
        self,
        mode: Mode,
        rw_omega: np.ndarray,
        omega_cmd: np.ndarray | None = None,
    ) -> None:
        """Configure mode guidance, gains, and MTQ dump hysteresis before stepping."""
        cmd = np.zeros(3) if omega_cmd is None else np.asarray(omega_cmd, dtype=float).reshape(3)
        self._configure_mode(mode, cmd)
        self._update_dump(rw_omega)

    def sync_outputs(self, mode: Mode) -> None:
        """Cache FSW telemetry outputs after the simulation advances."""
        self.sun_angle_err = float(self.ssp.sunAngleErr)
        guid = (
            self.att_err.attGuidOutMsg.read()
            if mode is Mode.NADIR
            else self.ssp.attGuidanceOutMsg.read()
        )
        self.sigma_br = np.array(list(guid.sigma_BR)[:3], dtype=float)
        nav = self.css_est.navStateOutMsg.read()
        self.sun_hat_wls = np.array(list(nav.vehSunPntBdy)[:3], dtype=float)

        dip = self.dip_map.dipoleRequestMtbOutMsg.read()
        self.mtq_dipole = np.array(list(dip.mtbDipoleCmds)[:3], dtype=float)
        if not self.dumping:
            self.mtq_dipole[:] = 0.0

    def compute(
        self,
        mode: Mode,
        sensors: SensorSample,
        rw_omega: np.ndarray,
        ref: object | None = None,
    ) -> np.ndarray:
        """Standalone FSW step (when not attached to a BasiliskPlant)."""
        if not self._standalone:
            raise RuntimeError("compute() is only for standalone FSW instances")
        messaging = self._messaging
        omega = np.asarray(sensors.omega_b, dtype=float).reshape(3)
        css = np.asarray(sensors.css, dtype=float).reshape(-1)
        b_b = np.asarray(sensors.b_b, dtype=float).reshape(3)

        css_data = messaging.CSSArraySensorMsgPayload()
        cos_value = [0.0] * 32
        ncss = min(len(css), 32)
        cos_value[:ncss] = [float(c) for c in css[:ncss]]
        css_data.CosValue = cos_value
        self.css_data_msg.write(css_data)

        tam = messaging.TAMSensorMsgPayload()
        tam.tam_S = b_b.tolist()
        self.tam_in_msg.write(tam)

        att = messaging.NavAttMsgPayload()
        att.sigma_BN = [0.0, 0.0, 0.0]
        att.omega_BN_B = omega.tolist()
        att.vehSunPntBdy = np.asarray(sensors.sun_b, dtype=float).reshape(3).tolist()
        self.att_nav_msg.write(att)

        trans = messaging.NavTransMsgPayload()
        trans.r_BN_N = np.asarray(sensors.r_eci, dtype=float).reshape(3).tolist()
        trans.v_BN_N = np.asarray(sensors.v_eci, dtype=float).reshape(3).tolist()
        self.trans_nav_msg.write(trans)

        assert self.sun_msg is not None
        sun = messaging.NavAttMsgPayload()
        sun.omega_BN_B = omega.tolist()
        if mode in (Mode.DETUMBLE, Mode.RATE_HOLD):
            sun.vehSunPntBdy = [0.0, 0.0, 0.0]
        elif mode is Mode.NADIR:
            sun.vehSunPntBdy = normalize(sensors.nadir_b).tolist()
        else:
            sun.vehSunPntBdy = np.asarray(sensors.sun_b, dtype=float).reshape(3).tolist()
        self.sun_msg.write(sun)

        spd = messaging.RWSpeedMsgPayload()
        spd.wheelSpeeds = np.asarray(rw_omega, dtype=float).reshape(3).tolist()
        self.rw_spd_msg.write(spd)

        cmd = getattr(ref, "omega_cmd", None)
        omega_cmd = np.zeros(3) if cmd is None else np.asarray(cmd, dtype=float).reshape(3)
        self.prepare(mode, rw_omega, omega_cmd)

        now = self.sim.TotalSim.CurrentNanos
        self.sim.ConfigureStopTime(now + self.dt_ns)
        self.sim.ExecuteSimulation()

        self.sync_outputs(mode)
        mot = self.rwm.rwMotorTorqueOutMsg.read()
        u = np.array(list(mot.motorTorque)[:3], dtype=float)
        return np.clip(u, -self.vehicle.rw_u_max, self.vehicle.rw_u_max)
