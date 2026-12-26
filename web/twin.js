// orb-1 digital twin: the Blender model, posed by the same numbers the simulation produced.
// Explode it, isolate a part design, read how it is made. Units are millimetres.
import * as THREE from "three";
import { GLTFLoader } from "./vendor/GLTFLoader.js";
import { OrbitControls } from "./vendor/OrbitControls.js";
import { RoomEnvironment } from "./vendor/RoomEnvironment.js";
import { Exploder, Labels, Picker } from "./vendor/explode.js";

const $ = (s, el = document) => el.querySelector(s);
if (new URLSearchParams(location.search).has("solo")) document.body.classList.add("solo");   // the twin on its own, full window
const wrap = $("#twin .stage"), canvas = $("#twin canvas");
const B = (x, y, z) => new THREE.Vector3(x, z, -y);          // Blender (x fwd, y left, z up) -> three (y up)
const rad = THREE.MathUtils.degToRad;

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.92;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene();
const PAPER = new THREE.Color("#cfcec9");
scene.background = PAPER;
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.03).texture;
const camera = new THREE.PerspectiveCamera(32, 1, 10, 20000);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true; controls.maxDistance = 6000; controls.minDistance = 150; controls.maxPolarAngle = Math.PI * 0.56;
const key = new THREE.DirectionalLight(0xffffff, 2.2);
key.position.set(500, 900, 600); key.castShadow = true; key.shadow.mapSize.set(2048, 2048);
Object.assign(key.shadow.camera, { left: -900, right: 900, top: 900, bottom: -900, near: 10, far: 3000 });
key.shadow.bias = -0.0004; key.shadow.normalBias = 1.5;
scene.add(key, key.target, new THREE.HemisphereLight(0xffffff, 0xb8b6ae, 0.5));

// floor: shadow catcher + a quiet grid so travel reads
const floor = new THREE.Mesh(new THREE.PlaneGeometry(20000, 20000), new THREE.ShadowMaterial({ opacity: 0.22 }));
floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
const grid = new THREE.GridHelper(20000, 80, 0xa9a8a2, 0xbdbcb6); grid.position.y = 0.2; scene.add(grid);

const MAT = {
  shell: () => new THREE.MeshPhysicalMaterial({ color: "#6f6d40", roughness: 0.42, clearcoat: 0.5, clearcoatRoughness: 0.35 }),
  pod: () => new THREE.MeshPhysicalMaterial({ color: "#5d5b36", roughness: 0.5, clearcoat: 0.3, clearcoatRoughness: 0.4 }),
  frame: () => new THREE.MeshStandardMaterial({ color: "#b9bcc0", roughness: 0.55 }),
  tire: () => new THREE.MeshStandardMaterial({ color: "#17181a", roughness: 0.85 }),
  tread: () => new THREE.MeshStandardMaterial({ color: "#7a7c80", roughness: 0.9 }),
  gear: () => new THREE.MeshStandardMaterial({ color: "#e08a1e", roughness: 0.5 }),
  accent: () => new THREE.MeshPhysicalMaterial({ color: "#ff4f12", roughness: 0.4, clearcoat: 0.6 }),
  servo: () => new THREE.MeshStandardMaterial({ color: "#1b1c1f", roughness: 0.5 }),
  horn: () => new THREE.MeshStandardMaterial({ color: "#c9cace", roughness: 0.35, metalness: 0.9 }),
  steel: () => new THREE.MeshStandardMaterial({ color: "#8c9096", roughness: 0.4, metalness: 0.9 }),
  battery: () => new THREE.MeshStandardMaterial({ color: "#2a4fa8", roughness: 0.5 }),
  pcb: () => new THREE.MeshStandardMaterial({ color: "#136b3a", roughness: 0.6 }),
  slip: () => new THREE.MeshStandardMaterial({ color: "#c9a13a", roughness: 0.35, metalness: 0.8 }),
  visor: () => new THREE.MeshPhysicalMaterial({ color: "#08080a", roughness: 0.15, clearcoat: 1 }),
  dark: () => new THREE.MeshStandardMaterial({ color: "#2c2c1c", roughness: 0.5 }),
  ink: () => new THREE.MeshStandardMaterial({ color: "#1b1c16", roughness: 0.8, side: THREE.DoubleSide }),
  microservo: () => new THREE.MeshStandardMaterial({ color: "#1b3a7a", roughness: 0.45 }),
  eyeglow: () => new THREE.MeshStandardMaterial({ color: "#ff6a1a", emissive: "#ff5a12", emissiveIntensity: 1.2 }),
  pla: () => new THREE.MeshStandardMaterial({ color: "#a0a0a0", roughness: 0.6 }),
};
const SHELLS = new Set(["petal", "badge", "pod", "tire", "tread", "shield"]);

// explode layout in Blender axes (mm): s = side (+1 left), f = front (+1) / rear (-1). Stage 0 leaves first.
const EX = {
  petal: (s, f) => [0, [f * 120, s * 520, 20]],
  marking: (s, f) => [0, [f * 120, s * 520, 20]],
  badge: (s, f) => [0, [f * 165, s * 590, 55]],
  spar: (s, f) => [1, [f * 62, s * 415, -10]],
  lift_servo: (s, f) => [1, [f * 44, s * 330, -4]],
  lift_horn: (s, f) => [1, [f * 22, s * 330, -4]],
  yoke: (s, f) => [1, [f * 44, s * 272, 30]],
  yaw_servo: (s, f) => [1, [f * 44, s * 216, 64]],
  yaw_horn: (s, f) => [1, [f * 44, s * 216, 92]],
  yaw_idler: (s, f) => [1, [f * 44, s * 216, 36]],
  thigh: (s, f) => [1, [f * 100, s * 445, -45]],
  shin: (s, f) => [1, [f * 100, s * 475, 25]],
  shield: (s, f) => [1, [f * 80, s * 300, 45]],
  head: (s) => [1, [45, s * 330, 150]],
  visor: (s) => [1, [80, s * 330, 150]],
  eye: (s) => [1, [102, s * 330, 150]],
  neck: (s) => [1, [25, s * 300, 118]],
  headservo: (s) => [1, [60, s * 216, 135]],
  headmount: (s) => [2, [40, s * 150, 112]],
  headcowl: (s) => [2, [75, s * 165, 150]],
  sternum: (s) => [2, [0, s * 190, 60]],
  tailweight: (s) => [2, [-40, s * 150, 70]],
  pod: (s) => [2, [0, s * 112, 0]],
  tire: (s) => [2, [0, s * 50, 0]],
  tread: (s) => [2, [0, s * 50, 105]],
  slipring: (s) => [2, [0, s * 64, 0]],
  drive_servo: (s) => [3, [s * 128, 0, -58]],
  drive_horn: (s) => [3, [s * 128, s * 14, -58]],
  pinion: (s) => [3, [s * 128, s * 34, -58]],
  keel: (s) => [3, [0, s * 16, -104]],
  battery: () => [3, [0, 0, -196]],
  tray: () => [3, [0, 0, -150]],
  controller: () => [3, [0, 0, 128]],
  imu: () => [3, [-70, 40, 60]],
  hub: (s) => [3, [0, s * 62, 0]], bms: () => [3, [80, 40, 60]], powerboard: () => [3, [-120, 40, 30]],
  switch: () => [3, [0, 0, 150]], switchtab: () => [3, [0, 0, 185]], jack: (s) => [2, [-70, s * 150, 80]], ubec: (s) => [2, [-30, s * 150, 110]],
  bearing: (s) => [3, [0, s * 10, 0]],
  bearing_bolt: () => [3, [0, 0, 0]],
  spine: () => [3, [0, 0, 0]],
};
function exKey(name, type) {
  if (type === "servo_leg") return name.startsWith("yaw") ? "yaw_servo" : "lift_servo";
  if (type === "servo_drive") return "drive_servo";
  if (type === "horn") return name.startsWith("yaw") ? "yaw_horn" : name.startsWith("lift") ? "lift_horn" : "drive_horn";
  if (type === "idler") return "yaw_idler";
  return type;
}

const [gltf, data, motion] = await Promise.all([
  new GLTFLoader().loadAsync("models/orbot.glb"),
  fetch("data/parts.json").then((r) => r.json()),
  fetch("data/motion.json").then((r) => r.json()),
]);
const root = gltf.scene.getObjectByName("orbot");
scene.add(gltf.scene);
root.rotation.order = "YZX";
const node = (n) => gltf.scene.getObjectByName(n);
const info = Object.fromEntries(data.parts.map((p) => [p.id, p]));
const parts = [];
gltf.scene.traverse((o) => {
  if (!o.isMesh || !info[o.name]) return;
  const p = info[o.name];
  const matName = o.material.name; o.material = (MAT[matName] || MAT.pla)(); o.userData.matName = matName;
  o.castShadow = true; o.receiveShadow = true;
  const s = p.center[1] >= 0 ? 1 : -1, f = p.center[0] >= 0 ? 1 : -1;
  const side = p.id.endsWith("_R") || p.id.includes("_R_") ? -1 : p.id.endsWith("_L") || p.id.includes("_L_") ? 1 : s;
  const [stage, off] = EX[exKey(p.id, p.type)](p.group === "body" ? side : s, f);
  o.userData = { ...o.userData, matName, type: p.type, stage, explode: B(...off).toArray(), shell: SHELLS.has(p.type) };
  parts.push(o);
});
const exploder = new Exploder(root, { parts });

// ---- pose: same sign rules as orbot_build.set_pose / set_roll
const LEGS = data.joints.legs;
function setPose(pose) {
  for (const [nm, [sx, sy]] of Object.entries(LEGS)) {
    const [yaw, lift] = pose[nm] || [0, 0];
    node("yaw_" + nm).rotation.y = rad(-sx * sy * yaw);
    node("lift_" + nm).rotation.x = rad(-sy * lift);
  }
  const h = (pose.head || [0, 0])[0];             // 0 stowed .. head_swing out and closed
  node("swing_L").rotation.y = rad(-h); node("swing_R").rotation.y = rad(h);
}
function setRoll(l, r) { node("half_L").rotation.z = -l; node("half_R").rotation.z = -r; }
const lerp = (a, b, t) => a + (b - a) * t;
const CLOSED = motion.poses.closed;
function applyFrame(i) {
  const F = motion.frames, i0 = Math.max(0, Math.min(F.length - 1, Math.floor(i))), i1 = Math.min(F.length - 1, i0 + 1), t = i - i0;
  const a = F[i0], b = F[i1];
  const pa = a.pose || CLOSED, pb = b.pose || CLOSED, pose = {};
  for (const k in LEGS) pose[k] = [lerp(pa[k][0], pb[k][0], t), lerp(pa[k][1], pb[k][1], t)];
  pose.head = [lerp((pa.head || [0])[0], (pb.head || [0])[0], t), 0];
  setPose(pose); setRoll(lerp(a.hl, b.hl, t), lerp(a.hr, b.hr, t));
  const old = root.position.clone();
  root.position.copy(B(lerp(a.x, b.x, t), lerp(a.y, b.y, t), lerp(a.z, b.z, t)));
  root.rotation.set(0, lerp(a.yaw, b.yaw, t), -lerp(a.pitch, b.pitch, t));
  follow(old);
  return a;
}
function follow(old) {            // the camera rides along with the robot
  const d = root.position.clone().sub(old); d.y = 0;
  camera.position.add(d); controls.target.add(d); key.position.add(d); key.target.position.add(d);
}

// ---- visibility state: isolate one design, or x-ray the shells
let selected = null, xray = false, ghostAll = false;
function paint() {
  for (const o of parts) {
    const m = o.material, t = o.userData.type;
    let op = 1;
    if (selected) op = t === selected ? 1 : 0.055;
    else if (xray && o.userData.shell) op = 0.13;
    if (o.userData.matName === "eyeglow" && !selected) { m.emissive.set("#ff5a12"); m.emissiveIntensity = 1.2; }
    else { m.emissive.set(selected && t === selected ? "#ff4f12" : "#000000"); m.emissiveIntensity = 0.85; }
    m.transparent = op < 1; m.opacity = op; m.depthWrite = op >= 1; o.castShadow = op >= 1; m.needsUpdate = true;
  }
}
const card = $("#twin .card");
function select(type, fromList = false) {
  selected = type; paint(); userCam = false;
  document.querySelectorAll("#parts tr[data-type]").forEach((r) => r.classList.toggle("on", r.dataset.type === type));
  for (const it of labels.items) it.focus = it.type === type;
  if (!type) { card.hidden = true; return; }
  const e = data.types[type];
  const files = (e.files || []).map((f) => `<a href="${f}" download>${f.split("/").pop()}</a>`).join(" ");
  card.hidden = false;
  card.innerHTML = `<button class="x" aria-label="close">close</button>
    <p class="cls ${e.cls}">${{ print: "printed", buy: "bought", cut: "laser cut" }[e.cls]}</p>
    <h3>${e.label}</h3>
    <dl><dt>quantity</dt><dd>${e.qty}</dd><dt>made by</dt><dd>${e.process}</dd><dt>material</dt><dd>${e.material}</dd>
    <dt>size</dt><dd>${e.dims.map((d) => +d.toFixed(1)).join(" × ")} mm</dd>
    <dt>mass</dt><dd>${e.mass_note || (e.each_g >= 10 ? Math.round(e.each_g) : e.each_g) + " g each"}</dd></dl>
    <p>${e.note}</p>${files ? `<p class="files">draft stl: ${files}</p>` : ""}`;
  $(".x", card).onclick = () => select(null);
  if (fromList) $("#twin").scrollIntoView({ behavior: "smooth", block: "start" });
}

// ---- labels: one per design, on a left / front instance
const labels = new Labels($("#twin .labels"), camera, canvas, { margin: 18, gap: 4 });
const PREF = ["head_L", "visor_L", "neck_L", "head_cowl_L", "sternum_R", "head_servo_L", "spar_thigh_FL", "spar_shin_FL", "shield_FL", "tail_weight_R", "petal_FL", "badge_FL", "spar_FL", "yoke_FL", "lift_servo_FL", "yaw_servo_FL", "yaw_servo_FL_horn", "yaw_servo_FL_idler", "pod_R", "tire_R", "tread_R",
  "slipring_R", "drive_servo_R", "pinion_R", "keel_R", "battery", "tray", "controller", "imu", "bearing_135_R", "bearing_bolt_135", "spine"];
const SHORT = { servo_leg: "leg servo", servo_drive: "drive servo", horn: "servo horn", idler: "idler horn", bearing_bolt: "bearing axle", pod: "half shell",
  tire: "tyre ring", tread: "tread band", petal: "petal", badge: "ring inlay", spar: "leg spar", yoke: "yaw yoke", spine: "spine plate", tray: "battery tray", pinion: "drive pinion",
  head: "half head", visor: "visor", neck: "neck arm", headservo: "head servo", thigh: "thigh panel", shin: "shin panel", shield: "shoulder shield", tailweight: "tail weight", headmount: "servo shelf", eye: "eye", headcowl: "servo cowl", sternum: "sternum", marking: "marking",
  imu: "accelerometer", hub: "axle hub", bms: "battery protection", powerboard: "power switch board", switch: "slide switch", switchtab: "switch tab", jack: "charge socket", ubec: "5 V regulator", bearing: "bearing", battery: "battery", controller: "controller", keel: "steel keel", slipring: "slip ring" };
for (const n of PREF) {
  const o = node(n); if (!o) continue;
  const it = labels.add(o, n.startsWith("lift_servo") ? "lift servo" : n.startsWith("yaw_servo_FL") && n.length === 12 ? "yaw servo" : SHORT[o.userData.type]);
  it.type = o.userData.type;
  o.geometry.computeBoundingBox(); o.geometry.boundingBox.getCenter(it.anchor);
}
let showLabels = false;
$("#twin .labels").style.opacity = 0;

// ---- picking (ignore the click that ends an orbit drag)
let down = [0, 0];
canvas.addEventListener("pointerdown", (e) => (down = [e.clientX, e.clientY]));
let lastUp = [0, 0];
canvas.addEventListener("pointerup", (e) => (lastUp = [e.clientX, e.clientY]));
new Picker(canvas, camera, parts, {
  onPick: (p) => { if (Math.hypot(lastUp[0] - down[0], lastUp[1] - down[1]) > 5) return; select(p ? (p.userData.type === selected ? null : p.userData.type) : null); },
  onHover: (p) => { $("#twin .hover").textContent = p ? data.types[p.userData.type].label : ""; },
});

// ---- colourways
const WAYS = {
  droid: { dark: "#26272a", shell: "#e9e7e1", pod: "#d6d4cd", accent: "#ff5a12", tread: "#8a8c90", frame: "#b4b7bb" },
  olive: { dark: "#2c2c1c", shell: "#6f6d40", pod: "#5d5b36", accent: "#ff4f12", tread: "#7a7c80", frame: "#b9bcc0" },
  armour: { dark: "#3a120e", shell: "#e8791f", pod: "#a3221a", accent: "#f7c61c", tread: "#8a8c90", frame: "#c9ccd0" },
  cyan: { dark: "#26272a", shell: "#e9e7e1", pod: "#27b4e4", accent: "#ff5a12", tread: "#8a8c90", frame: "#b4b7bb" },
};
function setWay(w) {
  for (const o of parts) { const c = WAYS[w][o.userData.matName]; if (c) o.material.color.set(c); }
  document.querySelectorAll("#twin [data-way]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.way === w));
}
document.querySelectorAll("#twin [data-way]").forEach((b) => (b.onclick = () => setWay(b.dataset.way)));
setWay(new URLSearchParams(location.search).get("way") || "olive");

// ---- controls
const ui = { explode: $("#explode"), scrub: $("#scrub"), play: $("#play"), phase: $("#twin .phase"), read: $("#twin .read") };
let frame = 0, playing = true, exT = 0, exGoal = 0, userCam = false;
controls.addEventListener("start", () => (userCam = true));
ui.scrub.max = motion.frames.length - 1;
ui.scrub.oninput = () => { frame = +ui.scrub.value; playing = false; ui.play.textContent = "play"; setExplode(0); };
ui.play.onclick = () => { playing = !playing; ui.play.textContent = playing ? "pause" : "play"; if (playing) setExplode(0); };
ui.explode.oninput = () => setExplode(+ui.explode.value);
function setExplode(v) {
  exGoal = v; ui.explode.value = v;
  if (v > 0) { playing = false; ui.play.textContent = "play"; }
  const want = v > 0.02;
  if (want !== showLabels) { showLabels = want; $("#twin .labels").style.opacity = want ? 1 : 0; }
}
$("#xray").onclick = (e) => { xray = !xray; e.target.setAttribute("aria-pressed", xray); paint(); };
$("#apart").onclick = () => { userCam = false; setExplode(exGoal > 0.5 ? 0 : 1); };
const JUMP = { ball: 0, roll: null, park: null, unfold: null, walk: null, fold: null };
{ const F = motion.frames;
  JUMP.roll = F.findIndex((f) => f.ph === "drive");
  JUMP.park = F.findIndex((f) => f.ph === "brake");
  JUMP.unfold = motion.n_roll;
  JUMP.walk = F.findIndex((f) => f.label && f.label.startsWith("lift"));
  JUMP.fold = F.findIndex((f) => f.label === "crouch"); }
document.querySelectorAll("#twin [data-jump]").forEach((b) => (b.onclick = () => { frame = JUMP[b.dataset.jump]; playing = true; ui.play.textContent = "pause"; setExplode(0); }));
const PH = { rest: "at rest", spin: "spin on the spot", drive: "rolling", brake: "braking", align: "lining up the legs", legs: "legs" };
const LEGL = { "head out": "head out", "head in": "head in", bloom: "petals open", spread: "legs swing out", stand: "stand up", "shift body": "shift weight", crouch: "sit down", gather: "legs swing in", closed: "close up" };

// ---- camera fit
function fit(dist) {
  const dir = new THREE.Vector3(0.9, 0.42, 1).normalize();
  const c = root.position.clone(); c.y = 150;
  controls.target.copy(c); camera.position.copy(c).addScaledVector(dir, dist);
}
function size() {
  const w = wrap.clientWidth, h = wrap.clientHeight;
  renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
}
new ResizeObserver(size).observe(wrap); size();
applyFrame(0); fit(1250); userCam = false;
let last = performance.now(), baseDist = 1250;
const DIR_A = new THREE.Vector3(0.9, 0.42, 1).normalize(), DIR_E = new THREE.Vector3(1, 0.36, 0.3).normalize(), camDir = new THREE.Vector3();
const q = new URLSearchParams(location.search);
if (q.has("explode")) { setExplode(+q.get("explode") || 1); exT = exGoal; baseDist = 1250 + exT * 1150; }
if (q.has("frame")) { frame = +q.get("frame"); playing = false; ui.scrub.value = frame; ui.play.textContent = "play"; }
if (q.has("part")) select(q.get("part"));
if (q.has("xray")) { xray = true; paint(); }

function tick(now) {
  const dt = Math.min(0.1, (now - last) / 1000); last = now;
  const visible = wrap.getBoundingClientRect().bottom > 0 && wrap.getBoundingClientRect().top < innerHeight;
  if (visible) {
    exT += (exGoal - exT) * Math.min(1, dt * 5);
    if (Math.abs(exGoal - exT) < 0.0005) exT = exGoal;
    if (exT > 0.001) {
      // taken apart: closed, upright, at rest where it stands
      const old = root.position.clone();
      setPose(CLOSED); setRoll(0, 0); root.rotation.set(0, root.rotation.y, 0); root.position.y = data.joints.R + exT * 190;
      follow(old);
      ui.phase.textContent = selected ? data.types[selected].label.toLowerCase() : "taken apart"; ui.read.textContent = `${data.facts.parts} parts · ${data.facts.designs} designs`;
    } else {
      if (playing) { frame += dt * motion.fps; if (frame >= motion.frames.length - 1) frame = 0; ui.scrub.value = frame; }
      const f = applyFrame(frame);
      ui.phase.textContent = f.ph === "legs" ? (LEGL[f.label] || "step: " + f.label.split(" ").pop()) : PH[f.ph];
      ui.read.textContent = f.ph === "legs" ? `standing ${Math.round(f.z - data.joints.R)} mm clear` : `${f.v.toFixed(2)} m/s · core swing ${f.phi > 0 ? "+" : ""}${f.phi.toFixed(0)}°`;
    }
    exploder.set(exT);
    if (!userCam) {                               // pull back and swing side-on as it comes apart; close in on a picked design
      let want = 1250 + exT * 1150; const tgt = root.position.clone(); tgt.y = lerp(150, root.position.y - 20, exT);
      if (selected && exT > 0.5) {
        const first = node(data.types[selected].ids[0]), box = new THREE.Box3().setFromObject(first);   // close in on one of them
        box.getCenter(tgt); want = Math.max(430, box.getSize(new THREE.Vector3()).length() * 3.2);
      }
      const k = Math.min(1, dt * 4);
      baseDist += (want - baseDist) * k; controls.target.lerp(tgt, k);
      camDir.lerpVectors(DIR_A, DIR_E, exT).normalize();
      camera.position.copy(controls.target).addScaledVector(camDir, baseDist);
    }
    controls.update();
    renderer.render(scene, camera);
    labels.update();
  }
  requestAnimationFrame(tick);
}
paint();
requestAnimationFrame(tick);

// ---- parts list
const fmt = (g) => (g >= 100 ? Math.round(g) : +g.toFixed(1));
const CLS = { print: "printed parts", cut: "cut parts", buy: "bought parts" };
const tb = $("#parts tbody.list"); let html = "";
for (const cls of ["print", "cut", "buy"]) {
  html += `<tr class="head"><td colspan="6">${CLS[cls]}</td></tr>`;
  for (const [t, e] of Object.entries(data.types)) if (e.cls === cls) {
    const m = e.mass_note ? "" : fmt(e.each_g * e.qty) + " g";
    html += `<tr data-type="${t}" tabindex="0"><td class="q">${e.qty}</td><td><b>${e.label}</b><span>${e.note}</span></td><td>${e.process}</td><td>${e.material}</td><td class="n">${e.dims.map((d) => Math.round(d)).join(" × ")}</td><td class="n">${m}</td></tr>`;
  }
}
tb.innerHTML = html;
tb.querySelectorAll("tr[data-type]").forEach((r) => { r.onclick = () => { setExplode(1); select(r.dataset.type, true); }; r.onkeydown = (e) => { if (e.key === "Enter") r.onclick(); }; });
$("#parts tbody.fast").innerHTML = data.fasteners.map((f) => `<tr><td class="q">${f.qty}</td><td><b>${f.spec}</b></td><td colspan="4">${f.joint}</td></tr>`).join("");
$("#parts .total").textContent = `${data.facts.parts} modelled parts in ${data.facts.designs} designs, about ${(data.facts.mass_g / 1000).toFixed(2)} kg with fasteners and wiring.`;
document.documentElement.dataset.twin = "ready";

// Scrolling the page must not get caught by the twin: the wheel zooms only after a click on the panel, and lets go again
// when the pointer leaves it, on Escape, or on a click elsewhere.
{
  const hint = document.createElement("p");
  hint.className = "zoomhint"; wrap.appendChild(hint);
  const arm = (on) => { controls.enableZoom = on; wrap.classList.toggle("armed", on); hint.textContent = on ? "scroll to zoom. move away to scroll the page." : "click to zoom. drag to turn."; };
  arm(document.body.classList.contains("solo"));
  canvas.addEventListener("pointerup", () => arm(true));
  if (!document.body.classList.contains("solo")) {
    wrap.addEventListener("pointerleave", () => arm(false));
    addEventListener("keydown", (e) => { if (e.key === "Escape") arm(false); });
    addEventListener("pointerdown", (e) => { if (!wrap.contains(e.target)) arm(false); });
  }
}
