"""USD scene: LEO Earth backdrop + identifiable 2U CubeSat + HUD vectors."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade

from adcs_sim.math_so3 import look_rotation, normalize
from adcs_sim.mesh import center_offset, find_cubesat_mesh, scale_to_2u
from adcs_sim.scene_vis import (
    EARTH_DISTANCE_VIS,
    EARTH_RADIUS_VIS,
    SUN_RADIUS_VIS,
    sun_visual_pos,
)
from adcs_sim.textures import find_earth_texture

REPO_ROOT = Path(__file__).resolve().parents[1]
EARTH_TEX = find_earth_texture(REPO_ROOT)

ARROW_LEN = {"body": 0.42, "sun": 0.55, "b": 0.50, "omega": 0.48, "user": 0.62}
SUN_LIGHT_INTENSITY = 4200.0
DOME_STARLIGHT = 28.0


def _preview_surface(stage, path: str, color, roughness=0.4, metallic=0.1, emissive=None):
    mat = UsdShade.Material.Define(stage, path)
    shader = UsdShade.Shader.Define(stage, path + "/Shader")
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(
        tuple(float(c) for c in color)
    )
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(roughness)
    shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metallic)
    if emissive is not None:
        shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(
            tuple(float(c) for c in emissive)
        )
    mat.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
    return mat


def _bind(prim, mat):
    UsdShade.MaterialBindingAPI(prim).Bind(mat)


def _cube(stage, path, size, color, roughness=0.35, metallic=0.15):
    cube = UsdGeom.Cube.Define(stage, path)
    cube.CreateSizeAttr(1.0)
    UsdGeom.Xformable(cube.GetPrim()).AddScaleOp().Set(Gf.Vec3d(*size))
    mat = _preview_surface(stage, path + "/Mat", color, roughness, metallic)
    _bind(cube.GetPrim(), mat)
    return cube


def _cylinder(stage, path, radius, height, color, axis="Z"):
    cyl = UsdGeom.Cylinder.Define(stage, path)
    cyl.CreateRadiusAttr(radius)
    cyl.CreateHeightAttr(height)
    cyl.CreateAxisAttr(axis)
    mat = _preview_surface(stage, path + "/Mat", color, 0.25, 0.4)
    _bind(cyl.GetPrim(), mat)
    return cyl


def _make_arrow(stage, path, color, length=0.5, radius=0.012):
    xf = UsdGeom.Xform.Define(stage, path)
    shaft_h = length * 0.72
    head_h = length * 0.28
    shaft = UsdGeom.Cylinder.Define(stage, path + "/Shaft")
    shaft.CreateRadiusAttr(radius)
    shaft.CreateHeightAttr(shaft_h)
    shaft.CreateAxisAttr("Z")
    UsdGeom.Xformable(shaft.GetPrim()).AddTranslateOp().Set(Gf.Vec3d(0, 0, shaft_h * 0.5))
    cone = UsdGeom.Cone.Define(stage, path + "/Head")
    cone.CreateRadiusAttr(radius * 2.4)
    cone.CreateHeightAttr(head_h)
    cone.CreateAxisAttr("Z")
    UsdGeom.Xformable(cone.GetPrim()).AddTranslateOp().Set(Gf.Vec3d(0, 0, shaft_h + head_h * 0.5))
    mat = _preview_surface(
        stage,
        path + "/Mat",
        color,
        0.2,
        0.05,
        emissive=tuple(c * 0.35 for c in color),
    )
    _bind(shaft.GetPrim(), mat)
    _bind(cone.GetPrim(), mat)
    return xf


def _mat4_from_rot(rot: np.ndarray) -> Gf.Matrix4d:
    """rot columns are body axes mapped into parent; we want Z along the vector."""
    m = Gf.Matrix4d(
        float(rot[0, 0]),
        float(rot[0, 1]),
        float(rot[0, 2]),
        0.0,
        float(rot[1, 0]),
        float(rot[1, 1]),
        float(rot[1, 2]),
        0.0,
        float(rot[2, 0]),
        float(rot[2, 1]),
        float(rot[2, 2]),
        0.0,
        0.0,
        0.0,
        0.0,
        1.0,
    )
    return m


def _build_placeholder_2u(stage, root: str) -> None:
    """Simple identifiable 2U (10×10×20 cm) used when assets/cubesat.* is missing."""
    _cube(stage, f"{root}/Body", (0.10, 0.10, 0.20), (0.16, 0.18, 0.21), 0.4, 0.35)
    _cube(stage, f"{root}/PanelYp", (0.086, 0.004, 0.184), (0.05, 0.12, 0.38), 0.2, 0.55)
    UsdGeom.Xformable(stage.GetPrimAtPath(f"{root}/PanelYp")).AddTranslateOp().Set(
        Gf.Vec3d(0, 0.054, 0)
    )
    _cube(stage, f"{root}/PanelYm", (0.086, 0.004, 0.184), (0.05, 0.12, 0.38), 0.2, 0.55)
    UsdGeom.Xformable(stage.GetPrimAtPath(f"{root}/PanelYm")).AddTranslateOp().Set(
        Gf.Vec3d(0, -0.054, 0)
    )
    _cube(stage, f"{root}/SunFace", (0.078, 0.078, 0.006), (0.83, 0.62, 0.18), 0.18, 0.7)
    UsdGeom.Xformable(stage.GetPrimAtPath(f"{root}/SunFace")).AddTranslateOp().Set(
        Gf.Vec3d(0, 0, 0.103)
    )
    _cylinder(stage, f"{root}/Antenna", 0.003, 0.12, (0.85, 0.85, 0.88), "Z")
    UsdGeom.Xformable(stage.GetPrimAtPath(f"{root}/Antenna")).AddTranslateOp().Set(
        Gf.Vec3d(0, 0, -0.16)
    )
    for name, axis, offset in (
        ("RWx", "X", Gf.Vec3d(0.06, 0, 0)),
        ("RWy", "Y", Gf.Vec3d(0, 0.06, 0)),
        ("RWz", "Z", Gf.Vec3d(0, 0, 0.04)),
    ):
        path = f"{root}/{name}"
        _cylinder(stage, path, 0.018, 0.008, (0.75, 0.55, 0.15), axis)
        UsdGeom.Xformable(stage.GetPrimAtPath(path)).AddTranslateOp().Set(offset)

    mtq_mat = _preview_surface(
        stage, f"{root}/MTQ/Mat", (0.72, 0.35, 0.95), 0.15, 0.75, emissive=(0.55, 0.1, 0.85)
    )
    for name, axis, offset in (
        ("CoilX", "X", Gf.Vec3d(0.052, 0.02, 0.04)),
        ("CoilY", "Y", Gf.Vec3d(0.02, 0.052, 0.04)),
        ("CoilZ", "Z", Gf.Vec3d(0.052, 0.052, 0.02)),
    ):
        path = f"{root}/MTQ/{name}"
        _cylinder(stage, path, 0.006, 0.048, (0.72, 0.35, 0.95), axis)
        _bind(stage.GetPrimAtPath(path), mtq_mat)
        UsdGeom.Xformable(stage.GetPrimAtPath(path)).AddTranslateOp().Set(offset)

    markers = (
        ("IMU", (0, 0, 0.02), (0.25, 0.95, 0.95)),
        ("SunSensors", (0, 0, 0.112), (1.0, 0.85, 0.2)),
        ("GPS", (0, -0.048, -0.11), (0.35, 0.92, 0.45)),
    )
    for label, offset, color in markers:
        path = f"{root}/Callout/{label}"
        sph = UsdGeom.Sphere.Define(stage, path)
        sph.CreateRadiusAttr(0.0045)
        mat = _preview_surface(
            stage, path + "/Mat", color, 0.1, 0.05, emissive=tuple(c * 0.65 for c in color)
        )
        _bind(sph.GetPrim(), mat)
        UsdGeom.Xformable(sph.GetPrim()).AddTranslateOp().Set(Gf.Vec3d(*offset))


def _prim_bbox_minmax(stage, prim) -> tuple[np.ndarray, np.ndarray] | None:
    try:
        cache = UsdGeom.BBoxCache(
            Usd.TimeCode.Default(), [UsdGeom.Tokens.default_, UsdGeom.Tokens.render]
        )
        bound = cache.ComputeWorldBound(prim)
        rng = bound.GetBox() if hasattr(bound, "GetBox") else bound.ComputeAlignedBox()
        mn, mx = rng.GetMin(), rng.GetMax()
        lo = np.array([mn[0], mn[1], mn[2]], dtype=float)
        hi = np.array([mx[0], mx[1], mx[2]], dtype=float)
        if not np.all(np.isfinite(hi - lo)) or np.max(hi - lo) < 1e-12:
            return None
        return lo, hi
    except Exception as exc:
        print(f"[adcs] bbox mesh falhou ({exc})")
        return None


def _attach_flight_mesh(stage, prim_path: str) -> bool:
    mesh = find_cubesat_mesh()
    if mesh is None:
        print("[adcs] sem assets/cubesat.* — usando placeholder 2U. Ver assets/CUBESAT.md")
        return False
    prim = stage.DefinePrim(prim_path, "Xform")
    ok = False
    try:
        # Isaac-only import: available after SimulationApp, not on the fallback Python.
        from isaacsim.core.utils.stage import add_reference_to_stage

        add_reference_to_stage(usd_path=str(mesh), prim_path=prim_path)
        ok = True
    except Exception:
        try:
            from omni.isaac.core.utils.stage import add_reference_to_stage as add_ref_old

            add_ref_old(usd_path=str(mesh), prim_path=prim_path)
            ok = True
        except Exception:
            try:
                prim.GetReferences().AddReference(str(mesh))
                ok = True
            except Exception as exc:
                print(f"[adcs] não consegui referenciar {mesh.name}: {exc}")
                print("[adcs] Exporte USD (preferido) ou ative o importer glTF/OBJ/FBX do Kit.")
                return False
    if not ok:
        return False
    xf = UsdGeom.Xformable(prim)
    bbox = _prim_bbox_minmax(stage, prim)
    scale = 1.0
    offset = np.zeros(3)
    if bbox is not None:
        scale = scale_to_2u(*bbox)
        offset = -center_offset(*bbox) * scale
        print(f"[adcs] mesh {mesh.name}  escala 2U={scale:.6g}  (AABB → 10×10×20 cm)")
    elif mesh.suffix.lower() not in {".usd", ".usda", ".usdc"}:
        print(
            f"[adcs] mesh {mesh.name} carregado; se parecer em mm, a escala auto aplica no próximo bbox."
        )
    xf.ClearXformOpOrder()
    xf.AddTranslateOp().Set(Gf.Vec3d(float(offset[0]), float(offset[1]), float(offset[2])))
    xf.AddScaleOp().Set(Gf.Vec3d(scale, scale, scale))
    return True


def _enable_shadows(light) -> None:
    prim = light.GetPrim()
    try:
        UsdLux.ShadowAPI.Apply(prim)
        UsdLux.ShadowAPI(prim).CreateEnableAttr(True)
    except Exception:
        pass
    for name in ("createCastShadowsAttr", "CreateCastShadowsAttr"):
        fn = getattr(light, name, None) or getattr(prim, name, None)
        if callable(fn):
            try:
                fn(True)
            except Exception:
                pass


def _build_stars(stage, path: str = "/World/Stars", n: int = 2400) -> None:
    rng = np.random.default_rng(11)
    pts = []
    widths = []
    colors = []
    for _ in range(n):
        u, v = float(rng.random()), float(rng.random())
        radius = 55.0 + 75.0 * float(rng.random())
        th = 2.0 * np.pi * u
        ph = float(np.arccos(2.0 * v - 1.0))
        pts.append(
            Gf.Vec3f(
                radius * np.sin(ph) * np.cos(th),
                radius * np.sin(ph) * np.sin(th),
                radius * np.cos(ph),
            )
        )
        widths.append(0.07 + 0.20 * float(rng.random()))
        tint = float(rng.random())
        colors.append(Gf.Vec3f(0.72 + 0.28 * tint, 0.80 + 0.18 * tint, 1.0))
    stars = UsdGeom.Points.Define(stage, path)
    stars.CreatePointsAttr(pts)
    stars.CreateWidthsAttr(widths)
    stars.CreateDisplayColorAttr(colors)


def _build_sun_disk(stage, path: str = "/World/SunBody") -> UsdGeom.Xform:
    xf = UsdGeom.Xform.Define(stage, path)
    core = UsdGeom.Sphere.Define(stage, path + "/Disk")
    core.CreateRadiusAttr(SUN_RADIUS_VIS)
    core_mat = _preview_surface(
        stage,
        path + "/Disk/Mat",
        (1.0, 0.93, 0.62),
        1.0,
        0.0,
        emissive=(1.0, 0.94, 0.70),
    )
    _bind(core.GetPrim(), core_mat)

    corona = UsdGeom.Sphere.Define(stage, path + "/Corona")
    corona.CreateRadiusAttr(SUN_RADIUS_VIS * 2.55)
    corona_mat = _preview_surface(
        stage,
        path + "/Corona/Mat",
        (1.0, 0.55, 0.12),
        1.0,
        0.0,
        emissive=(0.55, 0.22, 0.04),
    )
    _bind(corona.GetPrim(), corona_mat)

    halo = UsdGeom.Sphere.Define(stage, path + "/Halo")
    halo.CreateRadiusAttr(SUN_RADIUS_VIS * 4.8)
    halo_mat = _preview_surface(
        stage,
        path + "/Halo/Mat",
        (1.0, 0.45, 0.08),
        1.0,
        0.0,
        emissive=(0.18, 0.07, 0.01),
    )
    _bind(halo.GetPrim(), halo_mat)

    glow = UsdLux.SphereLight.Define(stage, path + "/Glow")
    glow.CreateRadiusAttr(SUN_RADIUS_VIS * 1.05)
    glow.CreateIntensityAttr(22000.0)
    glow.CreateColorAttr(Gf.Vec3f(1.0, 0.93, 0.72))
    try:
        glow.CreateSpecularAttr(1.0)
    except Exception:
        pass
    return xf


def _orient_arrow(xf: UsdGeom.Xform, vec_b: np.ndarray) -> None:
    mag = float(np.linalg.norm(vec_b))
    prim = xf.GetPrim()
    if mag < 1e-8:
        UsdGeom.Imageable(prim).MakeInvisible()
        return
    UsdGeom.Imageable(prim).MakeVisible()
    rot = look_rotation(np.asarray(vec_b, dtype=float))
    xf.ClearXformOpOrder()
    xf.AddTransformOp().Set(_mat4_from_rot(rot))


def build_world(stage) -> dict:
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.Xform.Define(stage, "/World")

    _build_stars(stage)
    sun_disk = _build_sun_disk(stage)

    dome = UsdLux.DomeLight.Define(stage, "/World/Sky")
    dome.CreateIntensityAttr(DOME_STARLIGHT)
    dome.CreateColorAttr(Gf.Vec3f(0.18, 0.22, 0.38))
    sun = UsdLux.DistantLight.Define(stage, "/World/Sun")
    sun.CreateIntensityAttr(SUN_LIGHT_INTENSITY)
    sun.CreateAngleAttr(0.53)
    sun.CreateColorAttr(Gf.Vec3f(1.0, 0.96, 0.88))
    _enable_shadows(sun)

    earth_xf = UsdGeom.Xform.Define(stage, "/World/Earth")
    earth = UsdGeom.Sphere.Define(stage, "/World/Earth/Body")
    earth.CreateRadiusAttr(EARTH_RADIUS_VIS)
    mat = UsdShade.Material.Define(stage, "/World/Earth/Mat")
    shader = UsdShade.Shader.Define(stage, "/World/Earth/Mat/Shader")
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.48)
    shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.0)
    shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set((0.01, 0.02, 0.04))
    if EARTH_TEX is not None:
        tex = UsdShade.Shader.Define(stage, "/World/Earth/Mat/Tex")
        tex.CreateIdAttr("UsdUVTexture")
        tex.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(str(EARTH_TEX))
        tex.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
        shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(
            tex.ConnectableAPI(), "rgb"
        )
    else:
        shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set((0.07, 0.22, 0.55))
    mat.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
    _bind(earth.GetPrim(), mat)

    atmo = UsdGeom.Sphere.Define(stage, "/World/Earth/Atmosphere")
    atmo.CreateRadiusAttr(EARTH_RADIUS_VIS * 1.018)
    atmo_mat = _preview_surface(
        stage,
        "/World/Earth/Atmosphere/Mat",
        (0.35, 0.55, 0.95),
        0.2,
        0.0,
        emissive=(0.03, 0.08, 0.18),
    )
    _bind(atmo.GetPrim(), atmo_mat)

    sat = UsdGeom.Xform.Define(stage, "/World/CubeSat")
    used_cad = _attach_flight_mesh(stage, "/World/CubeSat/Mesh")
    if not used_cad:
        _build_placeholder_2u(stage, "/World/CubeSat")

    arrows = {
        "x": _make_arrow(stage, "/World/CubeSat/AxisX", (0.95, 0.22, 0.18), ARROW_LEN["body"]),
        "y": _make_arrow(stage, "/World/CubeSat/AxisY", (0.25, 0.85, 0.30), ARROW_LEN["body"]),
        "z": _make_arrow(stage, "/World/CubeSat/AxisZ", (0.25, 0.55, 0.98), ARROW_LEN["body"]),
        "sun": _make_arrow(
            stage, "/World/CubeSat/SunVec", (1.0, 0.85, 0.2), ARROW_LEN["sun"], 0.014
        ),
        "b": _make_arrow(stage, "/World/CubeSat/BVec", (0.85, 0.35, 0.95), ARROW_LEN["b"], 0.013),
        "omega": _make_arrow(
            stage, "/World/CubeSat/OmegaVec", (0.2, 0.95, 0.95), ARROW_LEN["omega"], 0.013
        ),
        "user": _make_arrow(
            stage, "/World/CubeSat/UserTau", (1.0, 0.45, 0.08), ARROW_LEN["user"], 0.016
        ),
    }
    return {
        "sat": sat,
        "earth": earth_xf,
        "sun_light": sun,
        "sun_disk": sun_disk,
        "arrows": arrows,
    }


def update_scene(
    handles: dict, q, r_eci, sun_eci, sun_b, b_b, omega_b, tau_user, eclipse: float = 0.0
) -> None:
    w, x, y, z = [float(v) for v in q]
    sat = UsdGeom.Xformable(handles["sat"].GetPrim())
    sat.ClearXformOpOrder()
    sat.AddOrientOp().Set(Gf.Quatd(w, x, y, z))

    r_eci = np.asarray(r_eci, dtype=float).reshape(3)
    rhat = normalize(r_eci)
    earth_pos = -rhat * EARTH_DISTANCE_VIS
    earth = UsdGeom.Xformable(handles["earth"].GetPrim())
    earth.ClearXformOpOrder()
    earth.AddTranslateOp().Set(
        Gf.Vec3d(float(earth_pos[0]), float(earth_pos[1]), float(earth_pos[2]))
    )

    s_hat = normalize(np.asarray(sun_eci, dtype=float).reshape(3))
    sun_pos = sun_visual_pos(s_hat)
    disk = UsdGeom.Xformable(handles["sun_disk"].GetPrim())
    disk.ClearXformOpOrder()
    disk.AddTranslateOp().Set(Gf.Vec3d(float(sun_pos[0]), float(sun_pos[1]), float(sun_pos[2])))

    # DistantLight emits along local −Z; +Z of the prim = sun_hat so rays hit the origin.
    light = UsdGeom.Xformable(handles["sun_light"].GetPrim())
    light.ClearXformOpOrder()
    light.AddTransformOp().Set(_mat4_from_rot(look_rotation(s_hat)))
    ecl = float(np.clip(eclipse, 0.0, 1.0))
    handles["sun_light"].CreateIntensityAttr(SUN_LIGHT_INTENSITY * (1.0 - 0.92 * ecl))

    arrows = handles["arrows"]
    _orient_arrow(arrows["x"], np.array([1.0, 0.0, 0.0]))
    _orient_arrow(arrows["y"], np.array([0.0, 1.0, 0.0]))
    _orient_arrow(arrows["z"], np.array([0.0, 0.0, 1.0]))
    _orient_arrow(arrows["sun"], np.asarray(sun_b, dtype=float))
    _orient_arrow(arrows["b"], np.asarray(b_b, dtype=float))
    _orient_arrow(arrows["omega"], np.asarray(omega_b, dtype=float))
    _orient_arrow(arrows["user"], np.asarray(tau_user, dtype=float))
