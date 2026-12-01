"""Basilisk FSW-only: sunSafePoint + mrpFeedback + rwMotorTorque.

Isaac/PhysX (or the in-repo 6DOF) owns dynamics. This module never imports
Basilisk spacecraft / MuJoCo / hub dynamics.
"""

from __future__ import annotations

import numpy as np

from adcs_sim.constants import CubeSat2U, Mode
from adcs_sim.math_so3 import normalize
from adcs_sim.sensors import SensorSample


class BasiliskFswController:
    name = "bsk"

    def __init__(self, vehicle: CubeSat2U, dt_s: float = 0.1):
        from Basilisk.architecture import messaging
        from Basilisk.fswAlgorithms import mrpFeedback, rwMotorTorque, sunSafePoint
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

        self.ssp = sunSafePoint.sunSafePoint()
        self.ssp.ModelTag = "sunSafePoint"
        self.ssp.sHatBdyCmd = vehicle.sun_body_cmd.tolist()
        self.ssp.minUnitMag = 0.05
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

        self.rwm = rwMotorTorque.rwMotorTorque()
        self.rwm.ModelTag = "rwMotorTorque"
        self.rwm.controlAxes_B = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]

        self.imu_msg = messaging.NavAttMsg()
        self.sun_msg = messaging.NavAttMsg()
        self.veh_msg = messaging.VehicleConfigMsg()
        self.rw_cfg_msg = messaging.RWArrayConfigMsg()
        self.rw_spd_msg = messaging.RWSpeedMsg()

        self.ssp.imuInMsg.subscribeTo(self.imu_msg)
        self.ssp.sunDirectionInMsg.subscribeTo(self.sun_msg)
        self.mrp.guidInMsg.subscribeTo(self.ssp.attGuidanceOutMsg)
        self.mrp.vehConfigInMsg.subscribeTo(self.veh_msg)
        self.mrp.rwParamsInMsg.subscribeTo(self.rw_cfg_msg)
        self.mrp.rwSpeedsInMsg.subscribeTo(self.rw_spd_msg)
        self.rwm.vehControlInMsg.subscribeTo(self.mrp.cmdTorqueOutMsg)
        self.rwm.rwParamsInMsg.subscribeTo(self.rw_cfg_msg)

        self.sim.AddModelToTask("fswTask", self.ssp)
        self.sim.AddModelToTask("fswTask", self.mrp)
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

    def reset(self) -> None:
        return

    def compute(
        self,
        mode: Mode,
        sensors: SensorSample,
        rw_omega: np.ndarray,
        ref: object | None = None,
    ) -> np.ndarray:
        messaging = self._messaging
        imu = messaging.NavAttMsgPayload()
        # sunSafePoint builds σ_BR from the commanded body vector vs measured.
        imu.sigma_BN = [0.0, 0.0, 0.0]
        imu.omega_BN_B = np.asarray(sensors.omega_b, dtype=float).reshape(3).tolist()
        imu.vehSunPntBdy = np.asarray(sensors.sun_b, dtype=float).reshape(3).tolist()
        self.imu_msg.write(imu)

        cmd = getattr(ref, "omega_cmd", None)
        omega_cmd = np.zeros(3) if cmd is None else np.asarray(cmd, dtype=float).reshape(3)
        sun = messaging.NavAttMsgPayload()
        if mode is Mode.DETUMBLE:
            # Zero pointing error → sunSafePoint + mrpFeedback become rate damping.
            sun.vehSunPntBdy = self.vehicle.sun_body_cmd.tolist()
            self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
            self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            self.mrp.K = self._k_acquire
            self.mrp.P = self._p_acquire
        elif mode is Mode.RATE_HOLD:
            sun.vehSunPntBdy = self.vehicle.sun_body_cmd.tolist()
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
            if not sensors.sun_valid:
                sun.vehSunPntBdy = self.vehicle.sun_body_cmd.tolist()
                self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
                self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            else:
                sun.vehSunPntBdy = np.asarray(sensors.sun_b, dtype=float).reshape(3).tolist()
                self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
                self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            self.mrp.K = self._k_hold
            self.mrp.P = self._p_hold
        elif mode is Mode.SUN_POINT:
            if not sensors.sun_valid:
                # CSS dark → zero pointing error, rate-damp like detumble.
                sun.vehSunPntBdy = self.vehicle.sun_body_cmd.tolist()
                self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
                self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            else:
                sun.vehSunPntBdy = np.asarray(sensors.sun_b, dtype=float).reshape(3).tolist()
                self.ssp.sHatBdyCmd = self.vehicle.sun_body_cmd.tolist()
                self.ssp.omega_RN_B = [0.0, 0.0, 0.0]
            self.mrp.K = self._k_acquire
            self.mrp.P = self._p_acquire
        else:
            raise ValueError(f"unhandled mode {mode}")
        sun.omega_BN_B = imu.omega_BN_B
        self.sun_msg.write(sun)

        spd = messaging.RWSpeedMsgPayload()
        spd.wheelSpeeds = np.asarray(rw_omega, dtype=float).reshape(3).tolist()
        self.rw_spd_msg.write(spd)

        now = self.sim.TotalSim.CurrentNanos
        self.sim.ConfigureStopTime(now + self.dt_ns)
        self.sim.ExecuteSimulation()

        self.sun_angle_err = float(self.ssp.sunAngleErr)
        mot = self.rwm.rwMotorTorqueOutMsg.read()
        u = np.array(list(mot.motorTorque)[:3], dtype=float)
        return np.clip(u, -self.vehicle.rw_u_max, self.vehicle.rw_u_max)
