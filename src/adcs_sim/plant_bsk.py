"""Basilisk plant: 6DOF Spacecraft, gravity gradient, RWs, MTQs, environment & sensors.

FSW lives in ``controller_bsk.py`` and attaches onto the same ``SimBaseClass``
so sensors, FSW, and effectors communicate directly via Basilisk messages.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from Basilisk.architecture import messaging
from Basilisk.simulation import (
    GravityGradientEffector,
    MtbEffector,
    coarseSunSensor,
    eclipse,
    extForceTorque,
    magneticFieldCenteredDipole,
    magnetometer,
    reactionWheelStateEffector,
    simpleNav,
    spacecraft,
    svIntegrators,
)
from Basilisk.utilities import (
    SimulationBaseClass,
    macros,
    simIncludeGravBody,
    simIncludeRW,
    simSetPlanetEnvironment,
)

from adcs_sim.constants import CubeSat2U, DemoConfig
from adcs_sim.controller_bsk import BasiliskFswController
from adcs_sim.environment import sun_eci as teaching_sun_eci
from adcs_sim.math_so3 import normalize, quat_from_mrp, quat_to_mrp, rotate_n_to_b
from adcs_sim.orbit import rv_eci
from adcs_sim.sensors import CSS_FACES, SensorSample

_AU = 1.496e11
_IDENTITY_3 = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]


@dataclass
class PlantState:
    q: np.ndarray
    omega: np.ndarray
    r_eci: np.ndarray
    v_eci: np.ndarray
    b_eci: np.ndarray
    sun_eci: np.ndarray
    eclipse: float
    rw_speed: np.ndarray
    rw_u: np.ndarray
    tau_rw: np.ndarray
    tau_mtq: np.ndarray
    tau_user: np.ndarray
    m: np.ndarray


class BasiliskPlant:
    """Unified Basilisk simulation of CubeSat 6DOF, effectors, environment, sensors & FSW."""

    def __init__(
        self,
        vehicle: CubeSat2U,
        cfg: DemoConfig,
        *,
        q0: np.ndarray | None = None,
        omega0: np.ndarray | None = None,
        with_fsw: bool = True,
        with_env_torques: bool = True,
    ):
        self.vehicle = vehicle
        self.cfg = cfg
        self.dt = 1.0 / cfg.physics_hz
        self.dt_ns = macros.sec2nano(self.dt)
        self._with_fsw = with_fsw
        self._with_env_torques = with_env_torques
        self._q0 = (
            np.array([1.0, 0.0, 0.0, 0.0]) if q0 is None else np.asarray(q0, dtype=float).reshape(4)
        )
        self._omega0 = np.zeros(3) if omega0 is None else np.asarray(omega0, dtype=float).reshape(3)
        self._initial_rv: tuple[np.ndarray, np.ndarray] | None = None
        self.sensor_noise_enabled = bool(cfg.sensor_noise)
        self._build()

    def _build(self) -> None:
        sim = SimulationBaseClass.SimBaseClass()
        if hasattr(sim, "SetProgressBar"):
            sim.SetProgressBar(False)
        proc = sim.CreateNewProcess("dyn", 20)
        proc.addTask(sim.CreateNewTask("dynTask", self.dt_ns), 20)
        self.sim = sim

        # --- spacecraft: Earth gravity + RK4 ---
        sc = spacecraft.Spacecraft()
        sc.ModelTag = "cubesat"
        sc.hub.mHub = self.vehicle.mass_kg
        sc.hub.IHubPntBc_B = self.vehicle.inertia_b.tolist()
        if self._initial_rv is None:
            r0, v0 = rv_eci(0.0, self.cfg.altitude_m, self.cfg.inclination_deg)
        else:
            r0, v0 = self._initial_rv
        sc.hub.r_CN_NInit = [[float(x)] for x in r0]
        sc.hub.v_CN_NInit = [[float(x)] for x in v0]
        sc.hub.sigma_BNInit = quat_to_mrp(self._q0).tolist()
        sc.hub.omega_BN_BInit = self._omega0.tolist()

        grav = simIncludeGravBody.gravBodyFactory()
        earth = grav.createEarth()
        earth.isCentralBody = True
        grav.addBodiesTo(sc)
        sc.setIntegrator(svIntegrators.svIntegratorRK4(sc))
        sim.AddModelToTask("dynTask", sc)
        self.sc = sc

        # --- gravity-gradient torque ---
        self.gg = None
        if self._with_env_torques:
            gg = GravityGradientEffector.GravityGradientEffector()
            gg.ModelTag = "gravityGradient"
            gg.addPlanetName(earth.planetName)
            sc.addDynamicEffector(gg)
            sim.AddModelToTask("dynTask", gg)
            self.gg = gg

        # --- reaction wheels ---
        rwf = simIncludeRW.rwFactory()
        for label, axis in (("RWX", [1, 0, 0]), ("RWY", [0, 1, 0]), ("RWZ", [0, 0, 1])):
            rwf.create(
                "custom",
                axis,
                label=label,
                Js=self.vehicle.rw_inertia,
                u_max=self.vehicle.rw_u_max,
                Omega_max=self.vehicle.rw_rpm_max,
            )
        rws = reactionWheelStateEffector.ReactionWheelStateEffector()
        rws.ModelTag = "rwArray"
        rwf.addToSpacecraft("rwArray", rws, sc)
        sim.AddModelToTask("dynTask", rws)
        self.rws = rws

        # --- planet states (Earth at origin; sun from teaching model) ---
        earth_p = messaging.SpicePlanetStateMsgPayload()
        earth_p.PlanetName = "earth"
        earth_p.PositionVector = [0.0, 0.0, 0.0]
        earth_p.J20002Pfix = np.eye(3).tolist()
        self.earth_msg = messaging.SpicePlanetStateMsg().write(earth_p)
        self.sun_msg = messaging.SpicePlanetStateMsg()
        self._write_sun(teaching_sun_eci(0.0))

        # --- centered magnetic dipole ---
        mag = magneticFieldCenteredDipole.MagneticFieldCenteredDipole()
        mag.ModelTag = "magField"
        simSetPlanetEnvironment.centeredDipoleMagField(mag, "earth")
        mag.planetPosInMsg.subscribeTo(self.earth_msg)
        mag.addSpacecraftToModel(sc.scStateOutMsg)
        sim.AddModelToTask("dynTask", mag)
        self.mag = mag

        # --- control magnetorquers ---
        mtb_cfg = messaging.MTBArrayConfigMsgPayload()
        mtb_cfg.numMTB = 3
        mtb_cfg.GtMatrix_B = list(_IDENTITY_3)
        mtb_cfg.maxMtbDipoles = [float(self.vehicle.mtq_m_max)] * 3
        mtb_cfg_msg = messaging.MTBArrayConfigMsg().write(mtb_cfg)
        mtb = MtbEffector.MtbEffector()
        mtb.ModelTag = "mtq"
        mtb.mtbParamsInMsg.subscribeTo(mtb_cfg_msg)
        mtb.magInMsg.subscribeTo(mag.envOutMsgs[0])
        sc.addDynamicEffector(mtb)
        sim.AddModelToTask("dynTask", mtb)
        self.mtb = mtb

        # --- residual magnetic dipole as a constant-dipole MtbEffector ---
        self.res_mtb = None
        if self._with_env_torques:
            res_cfg = messaging.MTBArrayConfigMsgPayload()
            res_cfg.numMTB = 3
            res_cfg.GtMatrix_B = list(_IDENTITY_3)
            res_cfg.maxMtbDipoles = [10.0, 10.0, 10.0]
            res_cfg_msg = messaging.MTBArrayConfigMsg().write(res_cfg)
            res_cmd = messaging.MTBCmdMsgPayload()
            res_cmd.mtbDipoleCmds = self.vehicle.residual_dipole_b.tolist()
            res_cmd_msg = messaging.MTBCmdMsg().write(res_cmd)
            res_mtb = MtbEffector.MtbEffector()
            res_mtb.ModelTag = "residualDipole"
            res_mtb.mtbParamsInMsg.subscribeTo(res_cfg_msg)
            res_mtb.mtbCmdInMsg.subscribeTo(res_cmd_msg)
            res_mtb.magInMsg.subscribeTo(mag.envOutMsgs[0])
            sc.addDynamicEffector(res_mtb)
            sim.AddModelToTask("dynTask", res_mtb)
            self.res_mtb = res_mtb

        # --- user disturbance body torque ---
        self.tau_msg = messaging.CmdTorqueBodyMsg()
        self._write_tau_user(np.zeros(3))
        ext = extForceTorque.ExtForceTorque()
        ext.ModelTag = "userTorque"
        ext.cmdTorqueInMsg.subscribeTo(self.tau_msg)
        sc.addDynamicEffector(ext)
        sim.AddModelToTask("dynTask", ext)
        self.ext = ext

        # --- eclipse (conical shadow) ---
        ecl = eclipse.Eclipse()
        ecl.ModelTag = "eclipse"
        ecl.sunInMsg.subscribeTo(self.sun_msg)
        ecl.addPlanetToModel(self.earth_msg)
        ecl.addSpacecraftToModel(sc.scStateOutMsg)
        sim.AddModelToTask("dynTask", ecl)
        self.ecl = ecl

        # --- 6-face CSS constellation ---
        css_units: list[coarseSunSensor.CoarseSunSensor] = []
        for idx, hat in enumerate(CSS_FACES):
            unit = coarseSunSensor.CoarseSunSensor()
            unit.ModelTag = f"css_{idx}"
            unit.fov = np.pi / 2.0
            unit.nHat_B = np.asarray(hat, dtype=float).tolist()
            unit.scaleFactor = 1.0
            unit.maxOutput = 1.0
            unit.minOutput = 0.0
            unit.RNGSeed = self.cfg.seed + 10 + idx
            unit.stateInMsg.subscribeTo(sc.scStateOutMsg)
            unit.sunInMsg.subscribeTo(self.sun_msg)
            unit.sunEclipseInMsg.subscribeTo(ecl.eclipseOutMsgs[0])
            css_units.append(unit)
        self._css_units = css_units
        css_const = coarseSunSensor.CSSConstellation()
        css_const.ModelTag = "cssConst"
        css_const.sensorList = coarseSunSensor.CSSVector(css_units)
        sim.AddModelToTask("dynTask", css_const)
        self.css_const = css_const

        # --- magnetometer ---
        tam = magnetometer.Magnetometer()
        tam.ModelTag = "tam"
        tam.RNGSeed = self.cfg.seed + 2
        tam.stateInMsg.subscribeTo(sc.scStateOutMsg)
        tam.magInMsg.subscribeTo(mag.envOutMsgs[0])
        tam.senBias = [0.0, 0.0, 0.0]
        sim.AddModelToTask("dynTask", tam)
        self.tam = tam

        # --- GPS + attitude + gyro navigation sensor ---
        snav = simpleNav.SimpleNav()
        snav.ModelTag = "simpleNav"
        snav.RNGSeed = self.cfg.seed + 1
        snav.scStateInMsg.subscribeTo(sc.scStateOutMsg)
        snav.sunStateInMsg.subscribeTo(self.sun_msg)
        sim.AddModelToTask("dynTask", snav)
        self.snav = snav

        # --- FSW attached to the same SimBaseClass ---
        self.fsw: BasiliskFswController | None = None
        if self._with_fsw:
            links = {
                "css_data": css_const.constellationOutMsg,
                "tam": tam.tamDataOutMsg,
                "att_nav": snav.attOutMsg,
                "trans_nav": snav.transOutMsg,
                "rw_speed": rws.rwSpeedOutMsg,
                "mtb_cmd_in": mtb.mtbCmdInMsg,
            }
            # The RW command is relayed through our own message so a pegged
            # wheel can be unwound during an MTQ dump (see `_write_rw_cmd`).
            self.rw_cmd = messaging.ArrayMotorTorqueMsg()
            rws.rwMotorCmdInMsg.subscribeTo(self.rw_cmd)
            self.fsw = BasiliskFswController.attach(
                self.vehicle,
                sim,
                dt_s=1.0 / self.cfg.control_hz,
                links=links,
            )
        else:
            self._rw_cmd_stub = messaging.ArrayMotorTorqueMsg()
            self._mtb_cmd_stub = messaging.MTBCmdMsg()
            rws.rwMotorCmdInMsg.subscribeTo(self._rw_cmd_stub)
            mtb.mtbCmdInMsg.subscribeTo(self._mtb_cmd_stub)

        self._time_ns = 0
        self._apply_noise_config(self.sensor_noise_enabled, reset_nav=False)
        sim.InitializeSimulation()
        if self.fsw is not None:
            self.fsw.post_init()

    def _apply_noise_config(self, enabled: bool, *, reset_nav: bool) -> None:
        self.sensor_noise_enabled = bool(enabled)
        if enabled:
            p = np.zeros(18)
            p[0:3] = 8.0
            p[3:6] = 0.05
            p[6:9] = 0.002
            p[9:12] = np.deg2rad(0.05)
            wb = np.zeros(18)
            wb[0:3] = 32.0
            wb[3:6] = 0.2
            wb[6:9] = 0.01
            wb[9:12] = np.deg2rad(0.25)
            self.snav.PMatrix = np.diag(p).tolist()
            self.snav.walkBounds = wb.tolist()
            self.tam.senNoiseStd = [2e-7, 2e-7, 2e-7]
            for unit in self._css_units:
                unit.senNoiseStd = 0.02
        else:
            self.snav.PMatrix = np.zeros((18, 18)).tolist()
            self.snav.walkBounds = np.zeros(18).tolist()
            self.tam.senNoiseStd = [-1.0, -1.0, -1.0]
            for unit in self._css_units:
                unit.senNoiseStd = 0.0
        if reset_nav:
            self.snav.Reset(self._time_ns)

    def set_sensor_noise(self, enabled: bool) -> None:
        self._apply_noise_config(enabled, reset_nav=True)

    def _write_sun(self, sun_vec: np.ndarray) -> None:
        payload = messaging.SpicePlanetStateMsgPayload()
        payload.PlanetName = "sun"
        payload.PositionVector = (normalize(sun_vec) * _AU).tolist()
        payload.J20002Pfix = np.eye(3).tolist()
        self.sun_msg.write(payload)

    def _write_tau_user(self, tau_user: np.ndarray) -> None:
        tau = messaging.CmdTorqueBodyMsgPayload()
        tau.torqueRequestBody = np.asarray(tau_user, dtype=float).reshape(3).tolist()
        self.tau_msg.write(tau)

    def write_q(self, q: np.ndarray) -> None:
        sigma = quat_to_mrp(np.asarray(q, dtype=float).reshape(4))
        self.sc.dynManager.getStateObject("hubSigma").setState([[float(x)] for x in sigma])

    def write_omega(self, omega: np.ndarray) -> None:
        w = np.asarray(omega, dtype=float).reshape(3)
        self.sc.dynManager.getStateObject("hubOmega").setState([[float(x)] for x in w])

    def write_rv(self, r: np.ndarray, v: np.ndarray) -> None:
        r_a = np.asarray(r, dtype=float).reshape(3)
        v_a = np.asarray(v, dtype=float).reshape(3)
        self.sc.dynManager.getStateObject("hubPosition").setState([[float(x)] for x in r_a])
        self.sc.dynManager.getStateObject("hubVelocity").setState([[float(x)] for x in v_a])

    def write_rw_omega(self, rw_omega: np.ndarray) -> None:
        w = np.asarray(rw_omega, dtype=float).reshape(3)
        self.sc.dynManager.getStateObject(self.rws.nameOfReactionWheelOmegasState).setState(
            [[float(x)] for x in w]
        )

    def read_q(self) -> np.ndarray:
        sigma = np.asarray(
            self.sc.dynManager.getStateObject("hubSigma").getState(), dtype=float
        ).reshape(3)
        return quat_from_mrp(sigma)

    def read_omega(self) -> np.ndarray:
        return np.asarray(
            self.sc.dynManager.getStateObject("hubOmega").getState(), dtype=float
        ).reshape(3)

    def read_rw_omega(self) -> np.ndarray:
        return np.asarray(
            self.sc.dynManager.getStateObject(self.rws.nameOfReactionWheelOmegasState).getState(),
            dtype=float,
        ).reshape(3)

    def reset(
        self,
        q0: np.ndarray,
        omega0: np.ndarray,
        r0: np.ndarray | None = None,
        v0: np.ndarray | None = None,
    ) -> None:
        """Full reset to t=0 with fresh initial attitude/rates."""
        self._q0 = np.asarray(q0, dtype=float).reshape(4)
        self._omega0 = np.asarray(omega0, dtype=float).reshape(3)
        self._initial_rv = None if r0 is None or v0 is None else (r0, v0)
        self._build()

    def _write_rw_cmd(self) -> None:
        """Relay FSW motor torques, unwinding wheels that are on the mechanical stop.

        During a dump, τ_mtq = m×B already acts on the body. Feeding that same
        value as the motor command for a saturated wheel gives +τ_mtq on wheel
        momentum and −τ_mtq as the body reaction, so total momentum is conserved
        while the wheel unloads and the body sees no extra disturbance.
        """
        payload = messaging.ArrayMotorTorqueMsgPayload()
        u = np.zeros(32)
        if self.fsw is not None and self._time_ns > 0:
            u[:3] = np.asarray(
                self.fsw.rwm.rwMotorTorqueOutMsg.read().motorTorque, dtype=float
            ).reshape(-1)[:3]
            if self.fsw.dumping:
                wmax = self.vehicle.rw_rpm_max * 2.0 * np.pi / 60.0
                frac = np.abs(self.read_rw_omega()) / max(wmax, 1e-12)
                tau = np.asarray(self.mtb.torqueExternalPntB_B, dtype=float).reshape(3)
                u[:3] = np.where(frac >= self.vehicle.mtq_dump_off, tau, u[:3])
        payload.motorTorque = u.tolist()
        (self.rw_cmd if self.fsw is not None else self._rw_cmd_stub).write(payload)

    def step(
        self,
        *,
        tau_user: np.ndarray,
        sun_eci: np.ndarray,
        dt: float | None = None,
    ) -> None:
        self._write_sun(sun_eci)
        self._write_tau_user(tau_user)
        self._write_rw_cmd()
        step_ns = self.dt_ns if dt is None else macros.sec2nano(dt)
        self._time_ns += step_ns
        self.sim.ConfigureStopTime(self._time_ns)
        self.sim.ExecuteSimulation()

    def read(self) -> PlantState:
        sc = self.sc.scStateOutMsg.read()
        q = quat_from_mrp(np.asarray(sc.sigma_BN, dtype=float))
        omega = np.asarray(sc.omega_BN_B, dtype=float)
        r = np.asarray(sc.r_BN_N, dtype=float)
        v = np.asarray(sc.v_BN_N, dtype=float)
        b = np.asarray(self.mag.envOutMsgs[0].read().magField_N, dtype=float)
        sun = normalize(np.asarray(self.sun_msg.read().PositionVector, dtype=float))
        shadow = float(self.ecl.eclipseOutMsgs[0].read().shadowFactor)
        # Read the integrator state, not the effector output message: set_state()
        # writes there and the output is only refreshed on the next step.
        speeds = self.read_rw_omega()
        rw_u = np.array(
            [m.u_current for m in (msg.read() for msg in self.rws.rwOutMsgs)], dtype=float
        )
        tau_rw = -self.vehicle.rw_gs @ rw_u
        tau_mtq = np.asarray(self.mtb.torqueExternalPntB_B, dtype=float).reshape(3)
        tau_user = np.asarray(self.tau_msg.read().torqueRequestBody, dtype=float).reshape(3)
        m = self.fsw.mtq_dipole.copy() if self.fsw is not None else np.zeros(3)
        return PlantState(
            q=q,
            omega=omega,
            r_eci=r,
            v_eci=v,
            b_eci=b,
            sun_eci=sun,
            eclipse=float(np.clip(1.0 - shadow, 0.0, 1.0)),
            rw_speed=speeds,
            rw_u=rw_u,
            tau_rw=tau_rw,
            tau_mtq=tau_mtq,
            tau_user=tau_user,
            m=m,
        )

    def measure(self, state: PlantState) -> SensorSample:
        """Build SensorSample telemetry view from Basilisk sensor outputs."""
        att = self.snav.attOutMsg.read()
        tr = self.snav.transOutMsg.read()
        omega = np.asarray(att.omega_BN_B, dtype=float).reshape(3)
        r_nav = np.asarray(tr.r_BN_N, dtype=float).reshape(3)
        v_nav = np.asarray(tr.v_BN_N, dtype=float).reshape(3)
        b_b = np.asarray(self.tam.tamDataOutMsg.read().tam_S, dtype=float).reshape(3)
        css = np.asarray(self.css_const.constellationOutMsg.read().CosValue, dtype=float)[
            : len(CSS_FACES)
        ]
        if self.fsw is not None and self._time_ns > 0:
            sun_est = np.asarray(self.fsw.css_est.navStateOutMsg.read().vehSunPntBdy, dtype=float)
        else:
            # The estimate has no value before the first FSW step; stay CSS-dark.
            sun_est = np.zeros(3)
        ill = float(np.clip(1.0 - state.eclipse, 0.0, 1.0))
        sun_valid = bool(ill > 0.5 and float(np.linalg.norm(sun_est)) > 0.15)
        return SensorSample(
            omega_b=omega,
            b_b=b_b,
            sun_b=normalize(sun_est) if sun_valid else np.zeros(3),
            css=np.clip(css, 0.0, None),
            r_eci=r_nav,
            v_eci=v_nav,
            sun_valid=sun_valid,
            nadir_b=rotate_n_to_b(state.q, -normalize(r_nav)),
        )
