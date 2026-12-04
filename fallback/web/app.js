import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { KTX2Loader } from "three/addons/loaders/KTX2Loader.js";
import { OBJLoader } from "three/addons/loaders/OBJLoader.js";
import { FBXLoader } from "three/addons/loaders/FBXLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { Lensflare, LensflareElement } from "three/addons/objects/Lensflare.js";
import { createVisualFx } from "./visual_fx.js";

const meshoptReady = MeshoptDecoder.ready;

// Keep in sync with adcs_sim.scene_vis (viewport scale only).
const EARTH_R = 16;
const EARTH_D = 20.5;
const SUN_D = 42;
const SUN_R = 1.35;
const R_EARTH_KM = 6371;

const viewport = document.getElementById("viewport");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
viewport.appendChild(renderer.domElement);

const ktx2Loader = new KTX2Loader()
  .setTranscoderPath("https://unpkg.com/three@0.160.0/examples/jsm/libs/basis/")
  .detectSupport(renderer);

function gltfLoader() {
  const loader = new GLTFLoader();
  loader.setKTX2Loader(ktx2Loader);
  loader.setMeshoptDecoder(MeshoptDecoder);
  return loader;
}

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x000208);

const PRESETS = {
  chase: { eye: [1.15, 0.72, 0.55], target: [0, 0, 0] },
  profile: { eye: [0.05, 1.55, 0.18], target: [0, 0, 0] },
  limb: { eye: [1.55, -2.15, 1.05], target: [0, -3.2, 0] },
  sun: { eye: [-1.40, 0.42, 0.48], target: [0, 0, 0] },
  wide: { eye: [2.55, 1.85, 1.45], target: [0, 0, 0] },
};
const PRESET_KEYS = { "7": "chase", "8": "profile", "9": "limb", "0": "wide" };
let cameraPreset = "chase";
let lastSunHat = null;
let lastEclipse = 0;
let autoSunFramed = false;
let pendingCam = null;

const camera = new THREE.PerspectiveCamera(48, innerWidth / innerHeight, 0.05, 400);
camera.position.set(1.15, 0.72, 0.55);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.target.set(0, 0, 0);
controls.minDistance = 0.45;
controls.maxDistance = 18;
let orbiting = false;
let userOrbited = false;
controls.addEventListener("start", () => {
  orbiting = true;
  userOrbited = true;
});
controls.addEventListener("end", () => { orbiting = false; });

function sunDiskFrame(sunHat) {
  // Keep in sync with adcs_sim.camera.sun_disk_frame
  const s = sunHat.clone().normalize();
  const side = new THREE.Vector3().crossVectors(s, new THREE.Vector3(0, 0, 1));
  if (side.lengthSq() < 1e-3) side.crossVectors(s, new THREE.Vector3(0, 1, 0));
  side.normalize();
  const up = new THREE.Vector3().crossVectors(side, s).normalize();
  const eye = new THREE.Vector3()
    .addScaledVector(s, -1.15)
    .addScaledVector(side, 0.32)
    .addScaledVector(up, 0.18);
  const target = s.clone().multiplyScalar(2.5);
  return { eye, target };
}

function applyPreset(id, announce = true) {
  const p = PRESETS[id];
  if (!p) return;
  cameraPreset = id;
  let eye = p.eye;
  let target = p.target;
  if (id === "sun" && lastSunHat) {
    const f = sunDiskFrame(lastSunHat);
    eye = f.eye.toArray();
    target = f.target.toArray();
  }
  camera.position.set(...eye);
  controls.target.set(...target);
  userOrbited = false;
  controls.update();
  document.querySelectorAll("button[data-cam]").forEach((b) => {
    b.classList.toggle("on", b.dataset.cam === id);
  });
  pendingCam = announce ? id : null;
  if (announce) postInput({ type: "camera", preset: id });
}

scene.add(new THREE.AmbientLight(0x1a2744, 0.07));
const sunLight = new THREE.DirectionalLight(0xfff1d0, 3.15);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 0.2;
sunLight.shadow.camera.far = 8;
sunLight.shadow.camera.left = -0.55;
sunLight.shadow.camera.right = 0.55;
sunLight.shadow.camera.top = 0.55;
sunLight.shadow.camera.bottom = -0.55;
sunLight.shadow.bias = -0.00025;
sunLight.position.set(8, 3, 4);
scene.add(sunLight);
scene.add(sunLight.target);
scene.add(new THREE.HemisphereLight(0x6a88bb, 0x060810, 0.09));
const earthShine = new THREE.DirectionalLight(0x3a6ea8, 0.12);
earthShine.position.set(-6, -2, -3);
scene.add(earthShine);
const rimLight = new THREE.DirectionalLight(0x9bb8e0, 0.32);
rimLight.position.set(-4, 1, 2);
scene.add(rimLight);

function glowTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  const grd = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  grd.addColorStop(0, "rgba(255,250,220,1)");
  grd.addColorStop(0.18, "rgba(255,210,90,0.9)");
  grd.addColorStop(0.45, "rgba(255,140,40,0.35)");
  grd.addColorStop(1, "rgba(255,80,0,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, 256, 256);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function starfield() {
  const n = 3200;
  const pos = new Float32Array(n * 3);
  const col = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    const r = 50 + Math.random() * 90;
    const u = Math.random();
    const v = Math.random();
    const th = 2 * Math.PI * u;
    const ph = Math.acos(2 * v - 1);
    pos[i * 3] = r * Math.sin(ph) * Math.cos(th);
    pos[i * 3 + 1] = r * Math.sin(ph) * Math.sin(th);
    pos[i * 3 + 2] = r * Math.cos(ph);
    const t = Math.random();
    col[i * 3] = 0.72 + 0.28 * t;
    col[i * 3 + 1] = 0.80 + 0.18 * t;
    col[i * 3 + 2] = 1.0;
  }
  const geom = new THREE.BufferGeometry();
  geom.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geom.setAttribute("color", new THREE.BufferAttribute(col, 3));
  return new THREE.Points(
    geom,
    new THREE.PointsMaterial({
      vertexColors: true,
      size: 0.09,
      sizeAttenuation: true,
      transparent: true,
      opacity: 0.88,
      depthWrite: false,
    })
  );
}
scene.add(starfield());

const sunGroup = new THREE.Group();
sunGroup.add(new THREE.Mesh(
  new THREE.SphereGeometry(SUN_R, 32, 24),
  new THREE.MeshBasicMaterial({ color: 0xffc14a })
));
sunGroup.add(new THREE.Mesh(
  new THREE.SphereGeometry(SUN_R * 0.72, 32, 24),
  new THREE.MeshBasicMaterial({ color: 0xfff6d2 })
));
const coronaSpr = new THREE.Sprite(
  new THREE.SpriteMaterial({
    map: glowTexture(),
    color: 0xffcc66,
    blending: THREE.AdditiveBlending,
    transparent: true,
    depthWrite: false,
  })
);
coronaSpr.scale.set(SUN_R * 3.2, SUN_R * 3.2, 1);
sunGroup.add(coronaSpr);
const haloSpr = new THREE.Sprite(
  new THREE.SpriteMaterial({
    map: glowTexture(),
    color: 0xff7a18,
    blending: THREE.AdditiveBlending,
    transparent: true,
    opacity: 0.4,
    depthWrite: false,
  })
);
haloSpr.scale.set(SUN_R * 7.2, SUN_R * 7.2, 1);
sunGroup.add(haloSpr);
sunGroup.position.set(SUN_D, 0, 0);
scene.add(sunGroup);

const flareLoader = new THREE.TextureLoader();
flareLoader.setCrossOrigin("anonymous");
const lensflare = new Lensflare();
const FLARE = "/assets/textures";
flareLoader.load(`${FLARE}/lensflare0.png`, (tex) => {
  lensflare.addElement(new LensflareElement(tex, 220, 0, new THREE.Color(0xfff1c0)));
});
flareLoader.load(`${FLARE}/lensflare2.png`, (tex) => {
  lensflare.addElement(new LensflareElement(tex, 70, 0.18, new THREE.Color(0xffaa55)));
  lensflare.addElement(new LensflareElement(tex, 120, 0.32, new THREE.Color(0x88aaff)));
  lensflare.addElement(new LensflareElement(tex, 80, 0.55, new THREE.Color(0xffeeaa)));
  lensflare.addElement(new LensflareElement(tex, 40, 0.78, new THREE.Color(0xffcc88)));
});
sunLight.add(lensflare);

const texLoader = new THREE.TextureLoader();
// Stable URL resolved by serve.py to the sharpest local Earth texture.
const earthTex = texLoader.load("/assets/textures/earth.jpg");
earthTex.colorSpace = THREE.SRGBColorSpace;
const earthMat = new THREE.MeshPhongMaterial({
  map: earthTex,
  specular: 0x224466,
  shininess: 14,
  emissive: 0x02060c,
  emissiveIntensity: 0.12,
});
const earth = new THREE.Mesh(new THREE.SphereGeometry(EARTH_R, 64, 48), earthMat);
earth.castShadow = false;
earth.receiveShadow = false;
const atmo = new THREE.Mesh(
  new THREE.SphereGeometry(EARTH_R * 1.02, 48, 32),
  new THREE.MeshBasicMaterial({ color: 0x4d88ff, transparent: true, opacity: 0.11, side: THREE.BackSide, depthWrite: false })
);
const earthGroup = new THREE.Group();
earthGroup.add(earth, atmo);
scene.add(earthGroup);

function enableShadows(obj) {
  obj.traverse((n) => {
    if (n.isMesh) {
      n.castShadow = true;
      n.receiveShadow = true;
    }
  });
}

function box(w, h, d, mat) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
}
const bodyMat = new THREE.MeshStandardMaterial({ color: 0x2a3038, metalness: 0.45, roughness: 0.4 });
const panelMat = new THREE.MeshStandardMaterial({ color: 0x0d2a66, metalness: 0.6, roughness: 0.22 });
const goldMat = new THREE.MeshStandardMaterial({ color: 0xd4a017, metalness: 0.8, roughness: 0.18 });
const antMat = new THREE.MeshStandardMaterial({ color: 0xd0d4da, metalness: 0.7, roughness: 0.25 });
const rwMat = new THREE.MeshStandardMaterial({ color: 0xb8860b, metalness: 0.7, roughness: 0.3 });

const sat = new THREE.Group();
const placeholder = new THREE.Group();
placeholder.add(box(0.10, 0.10, 0.20, bodyMat));
const pY = box(0.086, 0.004, 0.184, panelMat); pY.position.y = 0.054; placeholder.add(pY);
const pYm = box(0.086, 0.004, 0.184, panelMat); pYm.position.y = -0.054; placeholder.add(pYm);
const sunFace = box(0.078, 0.078, 0.006, goldMat); sunFace.position.z = 0.103; placeholder.add(sunFace);
const ant = new THREE.Mesh(new THREE.CylinderGeometry(0.003, 0.003, 0.12, 8), antMat);
ant.rotation.x = Math.PI / 2; ant.position.z = -0.16;
ant.castShadow = true; ant.receiveShadow = true;
placeholder.add(ant);
sat.add(placeholder);
function rwDisk(axis, pos) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.008, 24), rwMat);
  if (axis === "x") m.rotation.z = Math.PI / 2;
  if (axis === "z") m.rotation.x = Math.PI / 2;
  m.position.copy(pos);
  m.castShadow = true;
  m.receiveShadow = true;
  placeholder.add(m);
  return m;
}
const wheels = [rwDisk("x", new THREE.Vector3(0.06, 0, 0)), rwDisk("y", new THREE.Vector3(0, 0.06, 0)), rwDisk("z", new THREE.Vector3(0, 0, 0.04))];
scene.add(sat);

const visualFx = createVisualFx({ viewport, scene, camera, sat, earth });

function scaleObjectTo2U(obj) {
  const box3 = new THREE.Box3().setFromObject(obj);
  const size = new THREE.Vector3();
  box3.getSize(size);
  const longest = Math.max(size.x, size.y, size.z);
  let scale = 1;
  if (longest > 40) scale = 0.001;
  else if (longest > 2) scale = 0.01;
  const longestM = longest * scale;
  if (longestM > 0.20 * 1.35) scale *= 0.20 / longestM;
  obj.scale.multiplyScalar(scale);
  box3.setFromObject(obj);
  const center = new THREE.Vector3();
  box3.getCenter(center);
  obj.position.sub(center);
}

function countMeshTris(root) {
  let tris = 0;
  root.traverse((o) => {
    if (!o.isMesh || !o.geometry) return;
    const g = o.geometry;
    if (g.index) tris += g.index.count / 3;
    else if (g.attributes.position) tris += g.attributes.position.count / 3;
  });
  return tris;
}

function useFlightMesh(root) {
  const tris = countMeshTris(root);
  if (tris < 200) {
    console.warn(`[adcs] mesh suspeita (${tris} tris); mantendo placeholder`);
    return false;
  }
  placeholder.visible = false;
  scaleObjectTo2U(root);
  enableShadows(root);
  sat.add(root);
  visualFx.onFlightMesh(root);
  window.__ADCS_MESH_TRIS__ = tris;
  return true;
}

async function tryLoadFlightMesh() {
  let info = null;
  try {
    const r = await fetch("/api/mesh", { cache: "no-store" });
    if (r.ok) info = await r.json();
  } catch (_) { return; }
  if (!info || !info.url) return;
  const ext = (info.suffix || "").toLowerCase();
  if ([".usd", ".usda", ".usdc"].includes(ext)) {
    console.info("USD só no Isaac Sim; para o HUD web exporte assets/cubesat.glb");
    return;
  }
  const onErr = (e) => console.warn("[adcs] mesh load failed", e);
  if (ext === ".glb" || ext === ".gltf") {
    try {
      await meshoptReady;
    } catch (e) {
      console.warn("[adcs] meshopt decoder not ready", e);
      return;
    }
    gltfLoader().load(
      info.url,
      (g) => {
        if (!useFlightMesh(g.scene)) placeholder.visible = true;
      },
      undefined,
      onErr
    );
    return;
  }
  if (ext === ".obj") new OBJLoader().load(info.url, (root) => useFlightMesh(root), undefined, onErr);
  else if (ext === ".fbx") new FBXLoader().load(info.url, (root) => useFlightMesh(root), undefined, onErr);
}
tryLoadFlightMesh();

function arrow(color, len = 0.45) {
  const g = new THREE.Group();
  const mat = new THREE.MeshBasicMaterial({ color, depthTest: true });
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, len * 0.72, 8), mat);
  shaft.position.y = len * 0.36;
  const head = new THREE.Mesh(new THREE.ConeGeometry(0.018, len * 0.28, 10), mat);
  head.position.y = len * 0.86;
  g.add(shaft, head);
  g.visible = false;
  sat.add(g);
  return g;
}
const arrows = {
  x: arrow(0xff6b6b, 0.42),
  y: arrow(0x51cf66, 0.42),
  z: arrow(0x74c0fc, 0.42),
  sun: arrow(0xffd43b, 0.55),
  b: arrow(0xe599f7, 0.5),
  omega: arrow(0x66ffff, 0.48),
  user: arrow(0xff922b, 0.62),
};
arrows.x.visible = arrows.y.visible = arrows.z.visible = true;
arrows.x.rotation.set(0, 0, -Math.PI / 2);
arrows.z.rotation.set(Math.PI / 2, 0, 0);

function pointArrow(obj, vec) {
  const v = new THREE.Vector3(vec[0], vec[1], vec[2]);
  const n = v.length();
  if (n < 1e-6) { obj.visible = false; return; }
  obj.visible = true;
  obj.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.normalize());
}

function fmt(v, d = 1) {
  const a = v || [0, 0, 0];
  return `[${a[0].toFixed(d)} ${a[1].toFixed(d)} ${a[2].toFixed(d)}]`;
}

function sunEciFromState(s) {
  if (s.sun_eci && s.sun_eci.length === 3) {
    const v = new THREE.Vector3(s.sun_eci[0], s.sun_eci[1], s.sun_eci[2]);
    if (v.lengthSq() > 1e-8) return v.normalize();
  }
  const q = new THREE.Quaternion(s.q[1], s.q[2], s.q[3], s.q[0]);
  return new THREE.Vector3(s.sun_b[0], s.sun_b[1], s.sun_b[2]).applyQuaternion(q).normalize();
}

function eclipseFromState(s, sunHat) {
  if (typeof s.eclipse === "number") return Math.max(0, Math.min(1, s.eclipse));
  const r = s.r_eci_km;
  if (!r) return 0;
  const rv = new THREE.Vector3(r[0], r[1], r[2]);
  const along = rv.dot(sunHat);
  if (along >= 0) return 0;
  const perp = rv.clone().addScaledVector(sunHat, -along);
  const d = perp.length();
  if (d >= R_EARTH_KM) return 0;
  const edge = 50;
  if (d <= R_EARTH_KM - edge) return 1;
  return (R_EARTH_KM - d) / edge;
}

function placeSun(sunHat, eclipse) {
  lastSunHat = sunHat.clone();
  lastEclipse = eclipse;
  sunGroup.position.copy(sunHat).multiplyScalar(SUN_D);
  sunLight.position.copy(sunHat).multiplyScalar(6);
  sunLight.target.position.set(0, 0, 0);
  const lit = 1 - 0.92 * eclipse;
  sunLight.intensity = 3.15 * lit;
  coronaSpr.material.opacity = 0.95 * lit;
  haloSpr.material.opacity = 0.4 * lit;
  lensflare.visible = eclipse < 0.85;
  earthShine.position.copy(earthGroup.position).normalize().multiplyScalar(8);
  earthShine.intensity = 0.18 + 0.22 * eclipse;
  rimLight.position.copy(sunHat).multiplyScalar(-5);
  rimLight.intensity = 0.22 + 0.28 * (1 - lit);
  renderer.toneMappingExposure = 1.12 * (0.55 + 0.45 * lit);
}

const el = (id) => document.getElementById(id);
let last = null;

let inputQueue = Promise.resolve();
function postInput(payload) {
  inputQueue = inputQueue.then(async () => {
    try {
      await fetch("/api/input", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    } catch (_) { /* playback-only */ }
  });
  return inputQueue;
}

const MODE_CLASS = {
  DETUMBLE: "detumble",
  SUN_POINT: "sun",
  SUN_HOLD: "hold",
  RATE_HOLD: "rate",
  NADIR: "nadir",
};
const KEYS_CLASS = "D S A modo · 1–3 T distúrbio · C 7–0 câmera · Esc reset · M mais";
const KEYS_MORE = "D S H R N A modo · 1–6 T distúrbio · E eclipse · L aula · [ ] nível · I ruído · C 7–0 câmera · P pausa · W RW · Esc reset · M mais";
const LEVEL_PT = { light: "Leve · Light", med: "Médio · Medium", hard: "Forte · Hard" };
const CAM_PT = {
  chase: "Perseguição · Chase",
  profile: "Perfil · Profile",
  limb: "Limbo · Limb",
  sun: "Sol · Sun",
  wide: "Aberta · Wide",
};

function setGauge(id, frac, rpm, sat) {
  const bar = el("bar" + id);
  const lab = el("rpm" + id);
  const row = bar.closest(".g");
  const f = Math.max(0, Math.min(1, frac || 0));
  bar.style.width = `${(f * 100).toFixed(0)}%`;
  lab.textContent = `${(rpm || 0).toFixed(0)}`;
  row.classList.toggle("sat", !!sat);
}

function applyState(s) {
  last = s;
  sat.quaternion.set(s.q[1], s.q[2], s.q[3], s.q[0]);
  const r = s.r_eci_km;
  const rl = Math.hypot(r[0], r[1], r[2]) || 1;
  earthGroup.position.set(-r[0] / rl * EARTH_D, -r[1] / rl * EARTH_D, -r[2] / rl * EARTH_D);
  const sunHat = sunEciFromState(s);
  placeSun(sunHat, eclipseFromState(s, sunHat));
  pointArrow(arrows.sun, s.sun_b);
  pointArrow(arrows.b, s.b_b);
  pointArrow(arrows.omega, s.omega_dps);
  pointArrow(arrows.user, s.tau_user);
  wheels[0].rotation.x += (s.rw_rpm[0] || 0) * 0.0004;
  wheels[1].rotation.y += (s.rw_rpm[1] || 0) * 0.0004;
  wheels[2].rotation.z += (s.rw_rpm[2] || 0) * 0.0004;

  const modeEl = el("mode");
  modeEl.textContent = s.mode_label || s.mode;
  const cls = s.user_active ? "hit" : (MODE_CLASS[s.mode] || "detumble");
  modeEl.className = "mode " + cls;
  el("src").textContent = s.source_label || s.mode_source || "auto";
  el("pauseBadge").classList.toggle("hidden", !s.paused);
  const ecl = typeof s.eclipse === "number" ? s.eclipse : 0;
  const sunValid = s.sun_valid !== false && ecl < 0.5;
  el("eclBadge").classList.toggle("hidden", ecl < 0.5);
  el("t").textContent = `${s.t.toFixed(1)} s`;
  el("engine").textContent = s.engine_label || s.engine;
  el("omega").textContent = `${fmt(s.omega_dps)} °/s`;
  el("wnorm").textContent = s.omega_norm_dps.toFixed(1);
  el("wcmd").textContent = `${fmt(s.omega_cmd_dps || [0, 0, 0])} °/s`;
  el("sun").textContent = sunValid ? s.sun_err_deg.toFixed(1) : "—";
  el("sunUnit").textContent = sunValid ? "°" : "CSS";
  el("nadir").textContent = `${(s.nadir_err_deg || 0).toFixed(1)} °`;
  el("css").textContent = sunValid ? "OK" : "DARK";
  document.body.classList.toggle("is-hit", !!s.user_active);
  document.body.classList.toggle("is-sat", !!s.rw_any_sat);
  document.body.classList.toggle("is-paused", !!s.paused);
  document.body.classList.toggle("is-eclipse", ecl >= 0.5);
  el("tau").textContent = `${fmt((s.tau_user || [0, 0, 0]).map((x) => x * 1e3))} mN·m`;
  el("held").textContent = (s.held_axes && s.held_axes.length) ? s.held_axes.join("  ") : "—";
  if (el("mtq")) {
    const m = s.mtq_am2 || [0, 0, 0];
    el("mtq").textContent = `${fmt(m, 2)} A·m²${s.mtq_dumping ? "  DUMP" : ""}`;
  }
  el("level").textContent = LEVEL_PT[s.torque_level] || s.torque_level || "—";
  el("noise").textContent = s.sensor_noise ? "ON" : "OFF";
  el("cam").textContent = CAM_PT[cameraPreset] || cameraPreset;
  if (s.camera && s.camera === pendingCam) pendingCam = null;
  if (s.camera && s.camera !== cameraPreset && pendingCam === null) {
    applyPreset(s.camera, false);
  }
  if (s.mode === "SUN_POINT" || s.mode === "SUN_HOLD") {
    if (!autoSunFramed && cameraPreset === "chase") {
      applyPreset("sun", true);
      autoSunFramed = true;
    }
  } else {
    autoSunFramed = false;
  }
  el("noiseBtn").classList.toggle("on", !!s.sensor_noise);
  el("pauseBtn").classList.toggle("on", !!s.paused);
  document.querySelectorAll("button[data-mode]").forEach((b) => {
    b.classList.toggle("on", b.dataset.mode === s.mode);
  });
  document.querySelectorAll("button[data-auto]").forEach((b) => {
    b.classList.toggle("on", s.mode_source === "auto");
  });
  document.querySelectorAll("button[data-level]").forEach((b) => {
    b.classList.toggle("on", b.dataset.level === s.torque_level);
  });
  document.querySelectorAll("button[data-cam]").forEach((b) => {
    b.classList.toggle("on", b.dataset.cam === cameraPreset);
  });

  const frac = s.rw_frac || [0, 0, 0];
  const satF = s.rw_sat || [false, false, false];
  setGauge("x", frac[0], s.rw_rpm[0], satF[0]);
  setGauge("y", frac[1], s.rw_rpm[1], satF[1]);
  setGauge("z", frac[2], s.rw_rpm[2], satF[2]);
  const satTag = el("satTag");
  satTag.textContent = s.rw_any_sat ? "SAT" : "OK";
  satTag.className = "pill" + (s.rw_any_sat ? " bad" : "");

  const banner = el("banner");
  if (s.paused) {
    banner.className = "pause";
    el("bannerPt").textContent = "PAUSADO — física congelada (P continua)";
    el("bannerEn").textContent = "PAUSED — physics frozen (P resumes)";
  } else if (s.user_active) {
    banner.className = s.rw_any_sat || s.mtq_dumping ? "sat" : "hit";
    const extra = (s.rw_any_sat ? "  ·  RW SAT" : "") + (s.mtq_dumping ? "  ·  MTQ dump" : "");
    el("bannerPt").textContent = "DISTÚRBIO APLICADO — o ADCS está rejeitando o torque" + extra;
    el("bannerEn").textContent = "DISTURBANCE ON — ADCS is rejecting the torque" + extra;
  } else if (s.mtq_dumping) {
    banner.className = "sat";
    el("bannerPt").textContent = "MTQ DESAT — coils descarregam as rodas no B (Esc = reset)";
    el("bannerEn").textContent = "MTQ DESAT — coils dumping wheels into B (Esc = reset)";
  } else if (ecl >= 0.5) {
    banner.className = "ecl";
    el("bannerPt").textContent = "ECLIPSE — CSS apagados; FSW segura a taxa";
    el("bannerEn").textContent = "ECLIPSE — CSS dark; FSW holds rate";
  } else if (s.rw_any_sat) {
    banner.className = "sat";
    el("bannerPt").textContent = "RODA SATURADA — MTQ dump de momento no campo B";
    el("bannerEn").textContent = "WHEEL SATURATED — MTQ dumping momentum into B";
  } else {
    banner.className = "ok";
    el("bannerPt").textContent = "LEO ~500 km · 3 RW · MTQ dump no campo B";
    el("bannerEn").textContent = "LEO ~500 km · 3 RW · MTQ momentum dump into B";
  }

  const script = el("script");
  if (s.lesson_on && s.lesson_pt) {
    script.classList.remove("off");
    el("scriptIdx").textContent = `${s.lesson_index}/${s.lesson_total || 6}`;
    el("scriptClock").textContent = s.lesson_clock || "0:00";
    el("scriptPt").textContent = s.lesson_pt;
    el("scriptEn").textContent = s.lesson_en || "";
  } else {
    script.classList.add("off");
  }
  el("eclBtn").classList.toggle("on", ecl >= 0.5);
  el("lessonBtn").classList.toggle("on", !!s.lesson_on);
}

async function poll() {
  try {
    const r = await fetch("/api/state", { cache: "no-store" });
    if (r.ok) applyState(await r.json());
  } catch (_) {}
}

const held = new Set();
const REPEAT = new Set(["1", "2", "3", "4", "5", "6"]);
window.addEventListener("keydown", (e) => {
  if (e.repeat) return;
  const k = e.key.toLowerCase();
  if (REPEAT.has(k)) {
    if (held.has(k)) return;
    held.add(k);
    postInput({ type: "key", key: k, pressed: true });
    e.preventDefault();
    return;
  }
  if (k === "t") { postInput({ type: "tumble" }); return; }
  if (k === "m") {
    toggleMais();
    e.preventDefault();
    return;
  }
  if ("dshrnaiwp[]-=cxel".includes(k)) {
    postInput({ type: "key", key: k, pressed: true });
    return;
  }
  if (k === "escape") {
    postInput({ type: "reset" });
    autoSunFramed = false;
    applyPreset("chase", false);
    return;
  }
  if (PRESET_KEYS[k]) {
    autoSunFramed = true;
    applyPreset(PRESET_KEYS[k]);
  }
});
function releaseTorqueKeys() {
  for (const k of [...held]) {
    held.delete(k);
    postInput({ type: "key", key: k, pressed: false });
  }
  postInput({ type: "release" });
}
window.addEventListener("keyup", (e) => {
  const k = e.key.toLowerCase();
  if (REPEAT.has(k)) {
    held.delete(k);
    postInput({ type: "key", key: k, pressed: false });
  }
});
window.addEventListener("blur", releaseTorqueKeys);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) releaseTorqueKeys();
});
document.querySelectorAll("button[data-axis]").forEach((btn) => {
  const axis = Number(btn.dataset.axis);
  const sign = Number(btn.dataset.sign);
  const down = () => { btn.classList.add("held"); postInput({ type: "axis", axis, sign }); };
  const up = () => { btn.classList.remove("held"); postInput({ type: "axis", axis, sign: 0 }); };
  btn.addEventListener("mousedown", down);
  btn.addEventListener("mouseup", up);
  btn.addEventListener("mouseleave", up);
  btn.addEventListener("touchstart", (e) => { e.preventDefault(); down(); });
  btn.addEventListener("touchend", up);
});
document.querySelectorAll("button[data-mode]").forEach((btn) => {
  btn.addEventListener("click", () => postInput({ type: "mode", mode: btn.dataset.mode }));
});
document.querySelectorAll("button[data-auto]").forEach((btn) => {
  btn.addEventListener("click", () => postInput({ type: "auto" }));
});
document.querySelectorAll("button[data-cam]").forEach((btn) => {
  btn.addEventListener("click", () => {
    autoSunFramed = true;
    applyPreset(btn.dataset.cam);
  });
});
document.querySelectorAll("button[data-level]").forEach((btn) => {
  btn.addEventListener("click", () => postInput({ type: "torque_level", level: btn.dataset.level }));
});
function setMais(on) {
  document.body.classList.toggle("hud-more", on);
  const btn = el("maisBtn");
  if (btn) {
    btn.classList.toggle("on", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  }
  const keys = el("keys");
  if (keys) keys.textContent = on ? KEYS_MORE : KEYS_CLASS;
}
function toggleMais() {
  setMais(!document.body.classList.contains("hud-more"));
}

el("tumble").addEventListener("click", () => postInput({ type: "tumble" }));
el("pulse").addEventListener("click", () => postInput({ type: "pulse", axis: 1, sign: 1 }));
el("maisBtn").addEventListener("click", toggleMais);
el("noiseBtn").addEventListener("click", () => postInput({ type: "noise" }));
el("pauseBtn").addEventListener("click", () => postInput({ type: "pause" }));
el("rwBtn").addEventListener("click", () => postInput({ type: "wheels_reset" }));
el("eclBtn").addEventListener("click", () => postInput({ type: "eclipse" }));
el("lessonBtn").addEventListener("click", () => postInput({ type: "lesson" }));
el("resetBtn").addEventListener("click", () => {
  postInput({ type: "reset" });
  autoSunFramed = false;
  applyPreset("chase", false);
});

const raycaster = new THREE.Raycaster();
const pointerNdc = new THREE.Vector2();
let draggingSat = false;
let dragOrigin = null;
let lastDragPost = 0;

function pointerNdcFromEvent(e) {
  pointerNdc.x = (e.clientX / innerWidth) * 2 - 1;
  pointerNdc.y = -(e.clientY / innerHeight) * 2 + 1;
}

function hitSat(e) {
  pointerNdcFromEvent(e);
  raycaster.setFromCamera(pointerNdc, camera);
  return raycaster.intersectObject(sat, true).length > 0;
}

function bodyTorqueFromDrag(dxPx, dyPx) {
  const scale = 1 / 140;
  const camRight = new THREE.Vector3();
  const camUp = new THREE.Vector3();
  const camFwd = new THREE.Vector3();
  camera.matrixWorld.extractBasis(camRight, camUp, camFwd);
  const tw = camUp.clone().multiplyScalar(dxPx * scale)
    .addScaledVector(camRight, -dyPx * scale);
  const qInv = sat.quaternion.clone().invert();
  tw.applyQuaternion(qInv);
  const n = tw.length();
  if (n > 1) tw.multiplyScalar(1 / n);
  return [tw.x, tw.y, tw.z];
}

function updateSatCursor(e) {
  const hit = hitSat(e);
  const torqueHover = hit && e.shiftKey && !draggingSat;
  document.body.classList.toggle("is-grab", hit && !draggingSat && !e.shiftKey);
  document.body.classList.toggle("is-torque", torqueHover);
}

function endSatDrag() {
  if (!draggingSat) return;
  draggingSat = false;
  dragOrigin = null;
  controls.enabled = true;
  document.body.classList.remove("is-drag");
  document.body.classList.remove("is-torque");
  postInput({ type: "drag", pressed: false });
}

// Bare left-drag orbits (OrbitControls). Shift+left-drag on the bus applies τ.
renderer.domElement.addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  if (!e.shiftKey) {
    if (hitSat(e)) controls.target.set(0, 0, 0);
    return;
  }
  if (!hitSat(e)) return;
  e.preventDefault();
  e.stopImmediatePropagation();
  draggingSat = true;
  dragOrigin = { x: e.clientX, y: e.clientY };
  controls.enabled = false;
  document.body.classList.remove("is-grab");
  document.body.classList.add("is-drag");
  renderer.domElement.setPointerCapture(e.pointerId);
  postInput({ type: "drag", body: bodyTorqueFromDrag(0, 12), pressed: true });
}, true);

renderer.domElement.addEventListener("pointermove", (e) => {
  if (draggingSat && !e.shiftKey) {
    endSatDrag();
    updateSatCursor(e);
    return;
  }
  if (draggingSat && dragOrigin) {
    const now = performance.now();
    if (now - lastDragPost < 40) return;
    lastDragPost = now;
    postInput({
      type: "drag",
      body: bodyTorqueFromDrag(e.clientX - dragOrigin.x, dragOrigin.y - e.clientY),
      pressed: true,
    });
    return;
  }
  updateSatCursor(e);
});

renderer.domElement.addEventListener("pointerup", endSatDrag);
renderer.domElement.addEventListener("pointercancel", endSatDrag);
window.addEventListener("blur", endSatDrag);
window.addEventListener("keyup", (e) => {
  if (e.key === "Shift") endSatDrag();
});

const bloomPass = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.22, 0.38, 0.93);
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
composer.addPass(bloomPass);
composer.addPass(new OutputPass());

function updateGlare() {
  const glare = el("glare");
  if (!glare || !lastSunHat) return;
  const sunPos = lastSunHat.clone().multiplyScalar(SUN_D);
  const ndc = sunPos.clone().project(camera);
  const onScreen = ndc.z < 1 && Math.abs(ndc.x) < 1.35 && Math.abs(ndc.y) < 1.35;
  const camDir = new THREE.Vector3();
  camera.getWorldDirection(camDir);
  const toSun = sunPos.clone().sub(camera.position).normalize();
  const align = Math.max(0, camDir.dot(toSun));
  const occ = lastEclipse > 0.65 ? 0 : 1 - lastEclipse;
  const ga = onScreen ? Math.pow(align, 8) * 0.9 * occ : 0;
  glare.style.setProperty("--gx", `${(ndc.x * 0.5 + 0.5) * 100}%`);
  glare.style.setProperty("--gy", `${(-ndc.y * 0.5 + 0.5) * 100}%`);
  glare.style.setProperty("--ga", ga.toFixed(3));
  bloomPass.strength = 0.18 + 0.72 * Math.pow(align, 10) * occ;
  lensflare.visible = onScreen && lastEclipse < 0.85;
}

window.addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  composer.setSize(innerWidth, innerHeight);
  bloomPass.setSize(innerWidth, innerHeight);
  visualFx.onResize(innerWidth, innerHeight);
});

applyPreset("chase", false);
setInterval(poll, 50);
poll();

let prevT = performance.now();
(function loop(now) {
  requestAnimationFrame(loop);
  const t = now ?? performance.now();
  const dt = Math.min(0.05, (t - prevT) / 1000);
  prevT = t;
  visualFx.update(last, dt);
  if (cameraPreset === "sun" && lastSunHat && !orbiting && !userOrbited) {
    const f = sunDiskFrame(lastSunHat);
    camera.position.lerp(f.eye, 0.08);
    controls.target.lerp(f.target, 0.08);
  }
  controls.update();
  updateGlare();
  composer.render();
  visualFx.render();
})();
