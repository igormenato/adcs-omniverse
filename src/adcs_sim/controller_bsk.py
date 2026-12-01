"""Basilisk FSW-only: CSS WLS, sunSafePoint MRP, RW torque, MTQ dump on B.

Isaac/PhysX (or the in-repo 6DOF) owns dynamics and the noisy IMU/CSS plant.
This module never imports Basilisk spacecraft / MuJoCo / hub dynamics.
"""

from __future__ import annotations

import numpy as np

from adcs_sim.constants import CubeSat2U, Mode
from adcs_sim.math_so3 import normalize
from adcs_sim.sensors import CSS_FACES, SensorSample

_CSS_THRESH = 0.15
_IDENTITY_3 = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]


class BasiliskFswController:
    """Flight software stack. Dynamics stay outside Basilisk."""

    name = "bsk"
    owns_mtq = True

    def __init__(self, vehicle: CubeSat2U, dt_s: float = 0.1):
        from Basilisk.architecture import messaging
        from Basilisk.fswAlgorithms import (
            cssWlsEst,
            dipoleMapping,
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

        self.sim = SimulationBaseClass.SimBaseClass()
        if hasattr(self.sim, "SetProgressBar"):
            self.sim.SetProgressBar(False)
        fsw = self.sim.CreateNewProcess("fsw")
        fsw.addTask(self.sim.CreateNewTask("fswTask", self.dt_ns))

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
        # Eclipse / CSS-dark: |s| below this → σ_BR = 0 and rate-damp to omega_RN_B.
        self.ssp.minUnitMag = _CSS_THRESH
        self.ssp.smallAngle = 0.1 * macros.D2R
        self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
        self.ssp.sunAxisSpinRate = 0.0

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

        self.imu_msg = messaging.NavAttMsg()
        self.sun_msg = messaging.NavAttMsg()
        self.css_data_msg = messaging.CSSArraySensorMsg()
        self.css_cfg_msg = messaging.CSSConfigMsg()
        self.tam_in_msg = messaging.TAMSensorMsg()
        self.veh_msg = messaging.VehicleConfigMsg()
        self.rw_cfg_msg = messaging.RWArrayConfigMsg()
        self.rw_spd_msg = messaging.RWSpeedMsg()
        self.mtb_cfg_msg = messaging.MTBArrayConfigMsg()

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

        self.css_est.cssDataInMsg.subscribeTo(self.css_data_msg)
        self.css_est.cssConfigInMsg.subscribeTo(self.css_cfg_msg)
        self.tam.tamInMsg.subscribeTo(self.tam_in_msg)
        self.ssp.imuInMsg.subscribeTo(self.imu_msg)
        self.ssp.sunDirectionInMsg.subscribeTo(self.sun_msg)
        self.mrp.guidInMsg.subscribeTo(self.ssp.attGuidanceOutMsg)
        self.mrp.vehConfigInMsg.subscribeTo(self.veh_msg)
        self.mrp.rwParamsInMsg.subscribeTo(self.rw_cfg_msg)
        self.mrp.rwSpeedsInMsg.subscribeTo(self.rw_spd_msg)
        self.mtb_mm.rwParamsInMsg.subscribeTo(self.rw_cfg_msg)
        self.mtb_mm.rwSpeedsInMsg.subscribeTo(self.rw_spd_msg)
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

        self.sim.AddModelToTask("fswTask", self.css_est)
        self.sim.AddModelToTask("fswTask", self.tam)
        self.sim.AddModelToTask("fswTask", self.ssp)
        self.sim.AddModelToTask("fswTask", self.mrp)
        self.sim.AddModelToTask("fswTask", self.mtb_mm)
        self.sim.AddModelToTask("fswTask", self.t2d)
        self.sim.AddModelToTask("fswTask", self.dip_map)
        self.sim.AddModelToTask("fswTask", self.mtb_ff)
        self.sim.AddModelToTask("fswTask", self.rwm)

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

        self.sim.InitializeSimulation()
        self.sun_angle_err = 0.0
        self.sigma_br = np.zeros(3)
        self.sun_hat_wls = np.zeros(3)
        self.dumping = False
        self.mtq_dipole = np.zeros(3)

    def reset(self) -> None:
        self.dumping = False
        self.mtq_dipole[:] = 0.0
        self.mtb_mm.Kp = 0.0
        self.sun_angle_err = 0.0
        self.sigma_br[:] = 0.0
        self.sun_hat_wls[:] = 0.0

    def _update_dump(self, rw_omega: np.ndarray) -> None:
        wmax = self.vehicle.rw_rpm_max * 2.0 * np.pi / 60.0
        frac = np.abs(np.asarray(rw_omega, dtype=float).reshape(3)) / max(wmax, 1e-12)
        mx = float(np.max(frac))
        if self.dumping:
            self.dumping = mx > self.vehicle.mtq_dump_off
        else:
            self.dumping = mx > self.vehicle.mtq_dump_on
        self.mtb_mm.Kp = float(self.vehicle.mtq_k_dump) if self.dumping else 0.0

    def compute(
        self,
        mode: Mode,
        sensors: SensorSample,
        rw_omega: np.ndarray,
        ref: object | None = None,
    ) -> np.ndarray:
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

        imu = messaging.NavAttMsgPayload()
        imu.sigma_BN = [0.0, 0.0, 0.0]
        imu.omega_BN_B = omega.tolist()
        imu.vehSunPntBdy = np.asarray(sensors.sun_b, dtype=float).reshape(3).tolist()
        self.imu_msg.write(imu)

        cmd = getattr(ref, "omega_cmd", None)
        omega_cmd = np.zeros(3) if cmd is None else np.asarray(cmd, dtype=float).reshape(3)
        sun = messaging.NavAttMsgPayload()
        sun.omega_BN_B = omega.tolist()

        if mode is Mode.DETUMBLE:
            # No sun vector → sunSafePoint zeros σ_BR and rate-damps to omega_RN_B.
            sun.vehSunPntBdy = [0.0, 0.0, 0.0]
            self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
            self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            self.mrp.K = self._k_acquire
            self.mrp.P = self._p_acquire
        elif mode is Mode.RATE_HOLD:
            sun.vehSunPntBdy = [0.0, 0.0, 0.0]
            self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
            self.ssp.omega_RN_B = omega_cmd.tolist()
            self.mrp.K = self._k_acquire
            self.mrp.P = self._p_hold
        elif mode is Mode.NADIR:
            sun.vehSunPntBdy = normalize(sensors.nadir_b).tolist()
            self.ssp.sHatBdyCmd = self.vehicle.nadir_body_cmd.tolist()
            self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            self.mrp.K = self._k_acquire
            self.mrp.P = self._p_acquire
        elif mode is Mode.SUN_HOLD:
            # Pass the measured sun (zeros in umbra). Do not fake s = sHatBdyCmd.
            sun.vehSunPntBdy = np.asarray(sensors.sun_b, dtype=float).reshape(3).tolist()
            self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
            self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            self.mrp.K = self._k_hold
            self.mrp.P = self._p_hold
        elif mode is Mode.SUN_POINT:
            sun.vehSunPntBdy = np.asarray(sensors.sun_b, dtype=float).reshape(3).tolist()
            self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
            self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            self.mrp.K = self._k_acquire
            self.mrp.P = self._p_acquire
        else:
            _never: Mode = mode
            raise ValueError(f"unhandled mode {_never}")
        self.sun_msg.write(sun)

        spd = messaging.RWSpeedMsgPayload()
        spd.wheelSpeeds = np.asarray(rw_omega, dtype=float).reshape(3).tolist()
        self.rw_spd_msg.write(spd)
        self._update_dump(rw_omega)

        now = self.sim.TotalSim.CurrentNanos
        self.sim.ConfigureStopTime(now + self.dt_ns)
        self.sim.ExecuteSimulation()

        self.sun_angle_err = float(self.ssp.sunAngleErr)
        guid = self.ssp.attGuidanceOutMsg.read()
        self.sigma_br = np.array(list(guid.sigma_BR)[:3], dtype=float)
        nav = self.css_est.navStateOutMsg.read()
        self.sun_hat_wls = np.array(list(nav.vehSunPntBdy)[:3], dtype=float)

        dip = self.dip_map.dipoleRequestMtbOutMsg.read()
        self.mtq_dipole = np.array(list(dip.mtbDipoleCmds)[:3], dtype=float)
        if not self.dumping:
            self.mtq_dipole[:] = 0.0

        mot = self.rwm.rwMotorTorqueOutMsg.read()
        u = np.array(list(mot.motorTorque)[:3], dtype=float)
        return np.clip(u, -self.vehicle.rw_u_max, self.vehicle.rw_u_max)
