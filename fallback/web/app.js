import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { KTX2Loader } from "three/addons/loaders/KTX2Loader.js";
import { OBJLoader } from "three/addons/loaders/OBJLoader.js";
import { FBXLoader } from "three/addons/loaders/FBXLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { createVisualFx } from "./visual_fx.js";

const meshoptReady = MeshoptDecoder.ready;

const EARTH_R = 16;
const EARTH_D = 20.5;

const viewport = document.getElementById("viewport");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.22;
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
scene.background = new THREE.Color(0x02040a);
scene.fog = new THREE.FogExp2(0x02040a, 0.012);

const PRESETS = {
  chase: { eye: [1.15, 0.72, 0.55], target: [0, 0, 0] },
  profile: { eye: [0.05, 1.55, 0.18], target: [0, 0, 0] },
  limb: { eye: [1.55, -2.15, 1.05], target: [0, -3.2, 0] },
  sun: { eye: [-1.40, 0.42, 0.48], target: [0, 0, 0] },
  wide: { eye: [2.55, 1.85, 1.45], target: [0, 0, 0] },
};
const PRESET_KEYS = { "7": "chase", "8": "profile", "9": "limb", "0": "wide" };
let cameraPreset = "chase";

const camera = new THREE.PerspectiveCamera(48, innerWidth / innerHeight, 0.05, 200);
camera.position.set(1.15, 0.72, 0.55);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.target.set(0, 0, 0);
controls.minDistance = 0.45;
controls.maxDistance = 12;

function applyPreset(id, announce = true) {
  const p = PRESETS[id];
  if (!p) return;
  cameraPreset = id;
  camera.position.set(...p.eye);
  controls.target.set(...p.target);
  controls.update();
  document.querySelectorAll("button[data-cam]").forEach((b) => {
    b.classList.toggle("on", b.dataset.cam === id);
  });
  if (announce) postInput({ type: "camera", preset: id });
}

scene.add(new THREE.AmbientLight(0x6f8cbc, 0.35));
const sunLight = new THREE.DirectionalLight(0xfff1d0, 2.4);
sunLight.position.set(8, 3, 4);
scene.add(sunLight);
scene.add(new THREE.HemisphereLight(0x9ecbff, 0x0b1020, 0.35));

function starfield() {
  const n = 1800;
  const pos = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    const r = 40 + Math.random() * 80;
    const u = Math.random();
    const v = Math.random();
    const th = 2 * Math.PI * u;
    const ph = Math.acos(2 * v - 1);
    pos[i * 3] = r * Math.sin(ph) * Math.cos(th);
    pos[i * 3 + 1] = r * Math.sin(ph) * Math.sin(th);
    pos[i * 3 + 2] = r * Math.cos(ph);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  return new THREE.Points(g, new THREE.PointsMaterial({ color: 0xccddff, size: 0.12 }));
}
scene.add(starfield());

const texLoader = new THREE.TextureLoader();
const earthTex = texLoader.load("/assets/textures/earth_atmos_2048.jpg");
earthTex.colorSpace = THREE.SRGBColorSpace;
const earthMat = new THREE.MeshPhongMaterial({
  map: earthTex,
  specular: 0x335577,
  shininess: 8,
  emissive: 0x031018,
  emissiveIntensity: 0.25,
});
const earth = new THREE.Mesh(new THREE.SphereGeometry(EARTH_R, 64, 48), earthMat);
const atmo = new THREE.Mesh(
  new THREE.SphereGeometry(EARTH_R * 1.02, 48, 32),
  new THREE.MeshBasicMaterial({ color: 0x4d88ff, transparent: true, opacity: 0.08, side: THREE.BackSide })
);
const earthGroup = new THREE.Group();
earthGroup.add(earth, atmo);
scene.add(earthGroup);

function box(w, h, d, mat) {
  return new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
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
ant.rotation.x = Math.PI / 2; ant.position.z = -0.16; placeholder.add(ant);
sat.add(placeholder);
function rwDisk(axis, pos) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.008, 24), rwMat);
  if (axis === "x") m.rotation.z = Math.PI / 2;
  if (axis === "z") m.rotation.x = Math.PI / 2;
  m.position.copy(pos);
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
  el("t").textContent = `${s.t.toFixed(1)} s`;
  el("engine").textContent = s.engine_label || s.engine;
  el("omega").textContent = `${fmt(s.omega_dps)} °/s`;
  el("wnorm").textContent = `${s.omega_norm_dps.toFixed(1)} °/s`;
  el("wcmd").textContent = `${fmt(s.omega_cmd_dps || [0, 0, 0])} °/s`;
  el("sun").textContent = `${s.sun_err_deg.toFixed(1)} °`;
  el("nadir").textContent = `${(s.nadir_err_deg || 0).toFixed(1)} °`;
  el("tau").textContent = `${fmt((s.tau_user || [0, 0, 0]).map((x) => x * 1e3))} mN·m`;
  el("held").textContent = (s.held_axes && s.held_axes.length) ? s.held_axes.join("  ") : "—";
  if (el("mtq")) {
    const m = s.mtq_am2 || [0, 0, 0];
    el("mtq").textContent = `${fmt(m, 2)} A·m²${s.mtq_dumping ? "  DUMP" : ""}`;
  }
  el("level").textContent = LEVEL_PT[s.torque_level] || s.torque_level || "—";
  el("noise").textContent = s.sensor_noise ? "ON" : "OFF";
  el("cam").textContent = CAM_PT[s.camera] || s.camera || cameraPreset;
  if (s.camera && s.camera !== cameraPreset) applyPreset(s.camera, false);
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
    b.classList.toggle("on", b.dataset.cam === (s.camera || cameraPreset));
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
  } else if (s.rw_any_sat) {
    banner.className = "sat";
    el("bannerPt").textContent = "RODA SATURADA — MTQ dump de momento no campo B";
    el("bannerEn").textContent = "WHEEL SATURATED — MTQ dumping momentum into B";
  } else {
    banner.className = "ok";
    el("bannerPt").textContent = "LEO ~500 km · 3 RW · MTQ dump no campo B";
    el("bannerEn").textContent = "LEO ~500 km · 3 RW · MTQ momentum dump into B";
  }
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
  if ("dshrnaiwp[]-=cx".includes(k)) {
    postInput({ type: "key", key: k, pressed: true });
    return;
  }
  if (k === "escape") {
    postInput({ type: "reset" });
    applyPreset("chase", false);
    return;
  }
  if (PRESET_KEYS[k]) applyPreset(PRESET_KEYS[k]);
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
  btn.addEventListener("click", () => applyPreset(btn.dataset.cam));
});
document.querySelectorAll("button[data-level]").forEach((btn) => {
  btn.addEventListener("click", () => postInput({ type: "torque_level", level: btn.dataset.level }));
});
el("tumble").addEventListener("click", () => postInput({ type: "tumble" }));
el("pulse").addEventListener("click", () => postInput({ type: "pulse", axis: 1, sign: 1 }));
el("noiseBtn").addEventListener("click", () => postInput({ type: "noise" }));
el("pauseBtn").addEventListener("click", () => postInput({ type: "pause" }));
el("rwBtn").addEventListener("click", () => postInput({ type: "wheels_reset" }));
el("resetBtn").addEventListener("click", () => {
  postInput({ type: "reset" });
  applyPreset("chase", false);
});

window.addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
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
  controls.update();
  renderer.render(scene, camera);
  visualFx.render();
})();
