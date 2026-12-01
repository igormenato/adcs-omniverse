import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { KTX2Loader } from "three/addons/loaders/KTX2Loader.js";
import { OBJLoader } from "three/addons/loaders/OBJLoader.js";
import { FBXLoader } from "three/addons/loaders/FBXLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";

const EARTH_R = 16;
const EARTH_D = 20.5;

const viewport = document.getElementById("viewport");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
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

const camera = new THREE.PerspectiveCamera(48, innerWidth / innerHeight, 0.05, 200);
camera.position.set(1.25, 0.85, 0.7);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.target.set(0, 0, 0);
controls.minDistance = 0.45;
controls.maxDistance = 8;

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
  const onOk = (root) => {
    placeholder.visible = false;
    scaleObjectTo2U(root);
    sat.add(root);
  };
  const onErr = (e) => console.warn("mesh", e);
  if (ext === ".glb" || ext === ".gltf") gltfLoader().load(info.url, (g) => onOk(g.scene), undefined, onErr);
  else if (ext === ".obj") new OBJLoader().load(info.url, onOk, undefined, onErr);
  else if (ext === ".fbx") new FBXLoader().load(info.url, onOk, undefined, onErr);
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
  return `[${v[0].toFixed(d)} ${v[1].toFixed(d)} ${v[2].toFixed(d)}]`;
}

const el = (id) => document.getElementById(id);
let last = null;

async function postInput(payload) {
  try {
    await fetch("/api/input", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  } catch (_) { /* playback-only */ }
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

  const mode = s.mode === "DETUMBLE" ? "DETUMBLING" : "APONTAMENTO SOLAR";
  const modeEl = el("mode");
  modeEl.textContent = mode;
  modeEl.className = "mode " + (s.user_active ? "hit" : s.mode === "DETUMBLE" ? "detumble" : "sun");
  el("t").textContent = `${s.t.toFixed(1)} s`;
  el("engine").textContent = s.engine_label || s.engine;
  el("omega").textContent = `${fmt(s.omega_dps)} °/s`;
  el("wnorm").textContent = `${s.omega_norm_dps.toFixed(1)} °/s`;
  el("rpm").textContent = `${fmt(s.rw_rpm, 0)} RPM`;
  el("sun").textContent = `${s.sun_err_deg.toFixed(1)} °`;
  el("tau").textContent = `${fmt(s.tau_user.map((x) => x * 1e3))} mN·m`;
  const banner = el("banner");
  banner.className = s.user_active ? "hit" : "ok";
  banner.textContent = s.user_active
    ? "DISTÚRBIO APLICADO — o ADCS está rejeitando o torque"
    : "LEO ~500 km · 3 rodas de reação · sem magnetorquers";
}

async function poll() {
  try {
    const r = await fetch("/api/state", { cache: "no-store" });
    if (r.ok) applyState(await r.json());
  } catch (_) {}
}

const held = new Set();
function sendKey(key, pressed) {
  postInput({ type: "key", key, pressed });
}
window.addEventListener("keydown", (e) => {
  const k = e.key.toLowerCase();
  if (held.has(k)) return;
  if ("123456".includes(k)) { held.add(k); sendKey(k, true); }
  if (k === "t") postInput({ type: "tumble" });
});
window.addEventListener("keyup", (e) => {
  const k = e.key.toLowerCase();
  if ("123456".includes(k)) { held.delete(k); sendKey(k, false); }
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
el("tumble").addEventListener("click", () => postInput({ type: "tumble" }));

window.addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

setInterval(poll, 50);
poll();

(function loop() {
  requestAnimationFrame(loop);
  controls.update();
  renderer.render(scene, camera);
})();
