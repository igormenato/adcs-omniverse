import * as THREE from "three";
import { CSS2DRenderer, CSS2DObject } from "three/addons/renderers/CSS2DRenderer.js";

const CALLOUT_SPECS = [
  { id: "imu", pt: "IMU", en: "IMU 6DOF", pos: [0, 0, 0.02], color: "#66ffff" },
  { id: "sun", pt: "Sensores solares", en: "Sun sensors", pos: [0, 0, 0.112], color: "#ffd43b" },
  { id: "gps", pt: "GPS", en: "GNSS patch", pos: [0, -0.048, -0.11], color: "#80ed99" },
  { id: "rwx", pt: "RW X", en: "RW X", pos: [0.072, 0, 0], color: "#ff6b6b" },
  { id: "rwy", pt: "RW Y", en: "RW Y", pos: [0, 0.072, 0], color: "#51cf66" },
  { id: "rwz", pt: "RW Z", en: "RW Z", pos: [0, 0, 0.06], color: "#74c0fc" },
  { id: "mtqx", pt: "MTQ X", en: "MTQ coil X", pos: [0.058, 0, 0.058], color: "#e599f7" },
  { id: "mtqy", pt: "MTQ Y", en: "MTQ coil Y", pos: [0, 0.058, 0.058], color: "#c4a0ff" },
  { id: "mtqz", pt: "MTQ Z", en: "MTQ coil Z", pos: [0.058, 0.058, 0], color: "#ff922b" },
];

function labelEl(pt, en, color) {
  const d = document.createElement("div");
  d.className = "callout";
  d.innerHTML = `<strong style="color:${color}">${pt}</strong><span>${en}</span>`;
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

export function createVisualFx({ viewport, scene, camera, sat, renderer, earth }) {
  document.body.classList.add("potato-mode");

  const labelRenderer = new CSS2DRenderer();
  labelRenderer.setSize(innerWidth, innerHeight);
  labelRenderer.domElement.className = "callout-layer";
  viewport.appendChild(labelRenderer.domElement);

  const callouts = new THREE.Group();
  sat.add(callouts);
  const calloutObjs = {};
  for (const spec of CALLOUT_SPECS) {
    const obj = new CSS2DObject(labelEl(spec.pt, spec.en, spec.color));
    obj.position.set(...spec.pos);
    callouts.add(obj);
    calloutObjs[spec.id] = obj;
  }

  const mtqMat = new THREE.MeshStandardMaterial({
    color: 0xc77dff,
    emissive: 0x6622aa,
    emissiveIntensity: 0.55,
    metalness: 0.85,
    roughness: 0.18,
  });
  const mtqRoot = new THREE.Group();
  const mtqCoils = [];
  const mtqPlaces = [
    { axis: "x", pos: [0.052, 0.02, 0.04], rot: [0, 0, Math.PI / 2] },
    { axis: "y", pos: [0.02, 0.052, 0.04], rot: [Math.PI / 2, 0, 0] },
    { axis: "z", pos: [0.052, 0.052, 0.02], rot: [0, 0, 0] },
  ];
  for (const p of mtqPlaces) {
    const c = coilRod(mtqMat.clone());
    c.position.set(...p.pos);
    c.rotation.set(...p.rot);
    mtqRoot.add(c);
    mtqCoils.push(c);
  }
  sat.add(mtqRoot);

  const mtqGlow = new THREE.PointLight(0xcc66ff, 0.0, 0.35, 2);
  mtqGlow.position.set(0, 0, 0.04);
  sat.add(mtqGlow);

  const sparkGeo = new THREE.BufferGeometry();
  const sparkCount = 280;
  const sparkPos = new Float32Array(sparkCount * 3);
  const sparkVel = new Float32Array(sparkCount * 3);
  for (let i = 0; i < sparkCount; i++) {
    sparkPos[i * 3] = (Math.random() - 0.5) * 0.14;
    sparkPos[i * 3 + 1] = (Math.random() - 0.5) * 0.14;
    sparkPos[i * 3 + 2] = (Math.random() - 0.5) * 0.22;
    sparkVel[i * 3] = (Math.random() - 0.5) * 0.02;
    sparkVel[i * 3 + 1] = (Math.random() - 0.5) * 0.02;
    sparkVel[i * 3 + 2] = (Math.random() - 0.5) * 0.02;
  }
  sparkGeo.setAttribute("position", new THREE.BufferAttribute(sparkPos, 3));
  const sparks = new THREE.Points(
    sparkGeo,
    new THREE.PointsMaterial({ color: 0x88eeff, size: 0.018, transparent: true, opacity: 0.7, depthWrite: false })
  );
  sat.add(sparks);

  const debris = (() => {
    const n = 900;
    const pos = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 70;
      pos[i * 3 + 1] = (Math.random() - 0.5) * 50;
      pos[i * 3 + 2] = (Math.random() - 0.5) * 70;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return new THREE.Points(
      g,
      new THREE.PointsMaterial({ color: 0xaad4ff, size: 0.055, transparent: true, opacity: 0.45 })
    );
  })();
  scene.add(debris);

  const rim = new THREE.Mesh(
    new THREE.SphereGeometry(16.08, 48, 32),
    new THREE.MeshBasicMaterial({ color: 0x3d8cff, transparent: true, opacity: 0.14, side: THREE.BackSide, blending: THREE.AdditiveBlending })
  );
  earth.add(rim);

  let clock = 0;
  let shake = 0;
  let camBase = null;

  function onResize(w, h) {
    labelRenderer.setSize(w, h);
  }

  function update(state, dt) {
    clock += dt;
    const b = state?.b_b || [0, 0, 0];
    const bMag = Math.hypot(b[0], b[1], b[2]) || 1e-6;
    const detumble = state?.mode === "DETUMBLE";
    const mtqDrive = detumble ? 0.65 + 0.35 * Math.sin(clock * 6) : 0.15 + 0.1 * Math.sin(clock * 2);
    const emissive = Math.min(2.8, bMag * 1.4 * mtqDrive + (state?.user_active ? 0.4 : 0));
    for (const c of mtqCoils) {
      const mat = c.children[0].material;
      mat.emissiveIntensity = emissive;
      mat.emissive.setHex(detumble ? 0xaa44ff : 0x442266);
    }
    mtqGlow.intensity = emissive * 0.35;

    const rpm = state?.rw_rpm || [0, 0, 0];
    const spin = Math.min(1, (Math.abs(rpm[0]) + Math.abs(rpm[1]) + Math.abs(rpm[2])) / 9000);
    sparks.material.opacity = 0.25 + spin * 0.55;
    const arr = sparkGeo.attributes.position.array;
    for (let i = 0; i < sparkCount; i++) {
      arr[i * 3] += sparkVel[i * 3] * (0.4 + spin);
      arr[i * 3 + 1] += sparkVel[i * 3 + 1] * (0.4 + spin);
      arr[i * 3 + 2] += sparkVel[i * 3 + 2] * (0.4 + spin);
      if (Math.abs(arr[i * 3]) > 0.1) sparkVel[i * 3] *= -1;
      if (Math.abs(arr[i * 3 + 1]) > 0.1) sparkVel[i * 3 + 1] *= -1;
      if (Math.abs(arr[i * 3 + 2]) > 0.12) sparkVel[i * 3 + 2] *= -1;
    }
    sparkGeo.attributes.position.needsUpdate = true;

    earth.rotation.y += dt * 0.035;
    rim.material.opacity = 0.1 + 0.05 * Math.sin(clock * 0.8);
    debris.rotation.y += dt * 0.004;

    if (state?.user_active) shake = Math.min(1, shake + dt * 4);
    else shake = Math.max(0, shake - dt * 2.5);
    if (shake > 0.01) {
      if (!camBase) camBase = camera.position.clone();
      const s = shake * 0.018;
      camera.position.x = camBase.x + (Math.random() - 0.5) * s;
      camera.position.y = camBase.y + (Math.random() - 0.5) * s;
    } else if (camBase) {
      camera.position.copy(camBase);
      camBase = null;
    }

    const hot = state?.rw_any_sat || state?.user_active;
    document.body.classList.toggle("fx-hit", !!hot);
    document.body.classList.toggle("fx-mtq", detumble && bMag > 0.2);
  }

  function render() {
    labelRenderer.render(scene, camera);
  }

  return { onResize, update, render, callouts, mtqRoot };
}