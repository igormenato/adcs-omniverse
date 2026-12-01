import * as THREE from "three";
import { CSS2DRenderer, CSS2DObject } from "three/addons/renderers/CSS2DRenderer.js";

const CALLOUT_SPECS = [
  { id: "imu", pt: "IMU", en: "6DOF gyro · accel", pos: [0.12, 0.08, 0.04], hero: true },
  { id: "rwx", pt: "RW X", en: "Reaction wheel", pos: [0.14, 0, 0.02], hero: true },
  { id: "rwy", pt: "RW Y", en: "Reaction wheel", pos: [0, 0.14, 0.02], hero: true },
  { id: "rwz", pt: "RW Z", en: "Reaction wheel", pos: [0.02, 0.08, 0.12], hero: true },
  { id: "mtq", pt: "MTQ", en: "Magnetorquer ×3 (visual)", pos: [-0.14, 0.1, 0.06], hero: true },
  { id: "sun", pt: "CSS", en: "Sun sensors +Z", pos: [0, 0.06, 0.16], hero: false },
  { id: "gps", pt: "GPS", en: "GNSS patch", pos: [0, -0.12, -0.14], hero: false },
];

function labelEl(pt, en, hero) {
  const d = document.createElement("div");
  d.className = hero ? "callout callout-hero" : "callout";
  d.innerHTML = `<strong>${pt}</strong><span>${en}</span>`;
  return d;
}

function coilRod(material) {
  const g = new THREE.Group();
  const core = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.048, 10), material);
  const wrap = new THREE.Mesh(new THREE.TorusGeometry(0.011, 0.0025, 8, 18), material);
  wrap.rotation.y = Math.PI / 2;
  g.add(core, wrap);
  return g;
}

function wheelSparkRing(radius = 0.022, count = 14) {
  const pos = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const a = (i / count) * Math.PI * 2;
    pos[i * 3] = Math.cos(a) * radius;
    pos[i * 3 + 1] = Math.sin(a) * radius * 0.35;
    pos[i * 3 + 2] = 0;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const pts = new THREE.Points(
    g,
    new THREE.PointsMaterial({
      color: 0x7df9ff,
      size: 0.006,
      sizeAttenuation: true,
      transparent: true,
      opacity: 0.35,
      depthTest: true,
      depthWrite: false,
    })
  );
  pts.renderOrder = 2;
  pts.visible = false;
  pts.frustumCulled = false;
  return pts;
}

const RW_ACCENTS = [
  new THREE.Vector3(0.06, 0, 0),
  new THREE.Vector3(0, 0.06, 0),
  new THREE.Vector3(0, 0, 0.04),
];

export function createVisualFx({ viewport, scene, camera, sat, earth }) {
  document.body.classList.add("potato-mode");

  const labelRenderer = new CSS2DRenderer();
  labelRenderer.setSize(innerWidth, innerHeight);
  labelRenderer.domElement.className = "callout-layer";
  viewport.appendChild(labelRenderer.domElement);

  const callouts = new THREE.Group();
  callouts.renderOrder = 10;
  sat.add(callouts);
  for (const spec of CALLOUT_SPECS) {
    const obj = new CSS2DObject(labelEl(spec.pt, spec.en, spec.hero));
    obj.position.set(...spec.pos);
    callouts.add(obj);
  }

  const mtqMat = new THREE.MeshStandardMaterial({
    color: 0xc77dff,
    emissive: 0x6622aa,
    emissiveIntensity: 0.45,
    metalness: 0.85,
    roughness: 0.18,
  });
  const mtqRoot = new THREE.Group();
  const mtqCoils = [];
  const mtqPlaces = [
    { pos: [0.052, 0.02, 0.04], rot: [0, 0, Math.PI / 2] },
    { pos: [0.02, 0.052, 0.04], rot: [Math.PI / 2, 0, 0] },
    { pos: [0.052, 0.052, 0.02], rot: [0, 0, 0] },
  ];
  for (const p of mtqPlaces) {
    const c = coilRod(mtqMat.clone());
    c.position.set(...p.pos);
    c.rotation.set(...p.rot);
    mtqRoot.add(c);
    mtqCoils.push(c);
  }
  sat.add(mtqRoot);

  const accentRoot = new THREE.Group();
  sat.add(accentRoot);
  const wheelSparks = [];
  for (const pos of RW_ACCENTS) {
    const ring = wheelSparkRing();
    const anchor = new THREE.Group();
    anchor.position.copy(pos);
    anchor.add(ring);
    accentRoot.add(anchor);
    wheelSparks.push({ anchor, ring });
  }

  const debris = (() => {
    const n = 320;
    const pos = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const r = 28 + Math.random() * 55;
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
    return new THREE.Points(
      g,
      new THREE.PointsMaterial({ color: 0x99bbee, size: 0.028, transparent: true, opacity: 0.22, depthWrite: false })
    );
  })();
  scene.add(debris);

  const rim = new THREE.Mesh(
    new THREE.SphereGeometry(16.08, 48, 32),
    new THREE.MeshBasicMaterial({ color: 0x3d8cff, transparent: true, opacity: 0.12, side: THREE.BackSide, blending: THREE.AdditiveBlending })
  );
  earth.add(rim);

  let clock = 0;
  let shake = 0;
  let camBase = null;
  let flightMesh = null;

  function onResize(w, h) {
    labelRenderer.setSize(w, h);
  }

  function onFlightMesh(root) {
    flightMesh = root;
    root.traverse((o) => {
      if (o.isMesh) {
        o.renderOrder = 0;
        if (o.material) {
          o.material.depthTest = true;
          o.material.depthWrite = true;
        }
      }
    });
    window.__ADCS_MESH_READY__ = true;
  }

  function update(state, dt) {
    clock += dt;
    const b = state?.b_b || [0, 0, 0];
    const bMag = Math.hypot(b[0], b[1], b[2]) || 1e-6;
    const detumble = state?.mode === "DETUMBLE";
    const mtqDrive = detumble ? 0.55 + 0.25 * Math.sin(clock * 6) : 0.12 + 0.08 * Math.sin(clock * 2);
    const emissive = Math.min(1.8, bMag * 0.9 * mtqDrive + (state?.user_active ? 0.25 : 0));
    for (const c of mtqCoils) {
      const mat = c.children[0].material;
      mat.emissiveIntensity = emissive;
      mat.emissive.setHex(detumble ? 0xaa44ff : 0x442266);
    }

    const rpm = state?.rw_rpm || [0, 0, 0];
    const spin = Math.min(1, (Math.abs(rpm[0]) + Math.abs(rpm[1]) + Math.abs(rpm[2])) / 9000);
    for (let i = 0; i < wheelSparks.length; i++) {
      const { ring, anchor } = wheelSparks[i];
      ring.visible = spin > 0.04;
      ring.material.opacity = 0.12 + spin * 0.45;
      anchor.rotation.z += dt * (2.5 + spin * 8) * (i % 2 === 0 ? 1 : -1);
    }

    earth.rotation.y += dt * 0.035;
    rim.material.opacity = 0.1 + 0.04 * Math.sin(clock * 0.8);
    debris.rotation.y += dt * 0.003;

    if (state?.user_active) shake = Math.min(1, shake + dt * 4);
    else shake = Math.max(0, shake - dt * 2.5);
    if (shake > 0.01) {
      if (!camBase) camBase = camera.position.clone();
      const s = shake * 0.012;
      camera.position.x = camBase.x + (Math.random() - 0.5) * s;
      camera.position.y = camBase.y + (Math.random() - 0.5) * s;
    } else if (camBase) {
      camera.position.copy(camBase);
      camBase = null;
    }

    const hot = state?.rw_any_sat || state?.user_active;
    document.body.classList.toggle("fx-hit", !!hot);
    document.body.classList.toggle("fx-mtq", detumble && bMag > 0.2);
    document.body.classList.toggle("fx-mesh", !!flightMesh);
  }

  function render() {
    labelRenderer.render(scene, camera);
  }

  return { onResize, update, render, onFlightMesh, mtqRoot, accentRoot };
}