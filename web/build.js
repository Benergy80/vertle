// vertle. build guide: one 3D view that follows the step being read, plus the wiring diagram and wire list.
import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";
import { GLTFLoader } from "./vendor/GLTFLoader.js";
import { RoomEnvironment } from "./vendor/RoomEnvironment.js";

const $ = (s, el = document) => el.querySelector(s);
const B = (x, y, z) => new THREE.Vector3(x, z, -y);            // Blender (x forward, y left, z up) -> three

// ---------------------------------------------------------------- the steps
// add: which parts go on in this step. scope "half": bench work on one rolling half, shown without the core.
const LEFT = /(_L|_FL|_RL)(_|$)/;
const STEPS = [
  { t: "number and centre the servos", scope: "all", view: [0.9, -1, 0.55], add: (p) => /servo/.test(p.type) || p.id === "controller",
    parts: "10 bus servos, the driver board, the battery",
    do: ["Plug one servo at a time into the driver board and power the board from the battery.",
         "Give each servo its own number (table below) with Waveshare's servo tool, then send it to its middle position, 2048.",
         "Write the number on the case. A new servo is number 1, so two unnumbered servos on one bus will both answer.",
         "Drive servos: 1 left, 2 right, set to wheel mode. Left half legs: 11 front yaw, 12 front lift, 13 rear yaw, 14 rear lift. Right half: 21, 22, 23, 24."] },
  { t: "spine and bearings", scope: "core", view: [0.9, -1, 0.5], add: (p) => p.id === "spine" || /^bearing/.test(p.id),
    parts: "spine plate, 8 bearings 625-2RS, 4 screws M5 x 30 with nyloc nuts",
    do: ["Put one bearing on each side of each of the four ears of the spine and run an M5 screw through the pair.",
         "The two lower ears sit closer together than the two upper ones. That is on purpose: it is what makes the twist-lock in step 15 safe.",
         "Tighten the nyloc nut until the bearings stop rattling and still spin freely."] },
  { t: "drive servos and pinions", scope: "core", view: [1, -0.8, 0.4], add: (p) => /^drive_servo|^pinion/.test(p.id),
    parts: "2 ST3215-HS (numbers 1 and 2), 2 pinions, 8 screws M2 x 6 self-tapping, 8 horn screws M3 x 6",
    do: ["Lay each drive servo in its window in the spine, output shaft pointing out sideways, and fix it with four M2 screws into the case bosses.",
         "Screw a pinion to each servo horn with four M3 screws from the horn kit, then press the horn on the shaft and fit its centre screw. The pinion has 40 teeth, module 1.5; print it in PETG or nylon."] },
  { t: "battery tray, battery and keel", scope: "core", view: [0.8, -1, -0.2], add: (p) => /^tray$|^battery$|^keel/.test(p.id),
    parts: "tray, 3S battery, 6 steel plates 3 mm, 3 screws M4 x 30 with nyloc nuts",
    do: ["Stack three steel plates on each side of the spine at the bottom and clamp both stacks through the spine with three M4 screws.",
         "Slide the tray on under the spine and strap the battery into it. Leave the battery unplugged until step 6.",
         "The steel and the battery are what the drive servos push against: they must hang low."] },
  { t: "controller and accelerometer", scope: "core", view: [-0.5, 1, 0.7], add: (p) => p.id === "controller" || p.id === "imu",
    parts: "ESP32 servo driver board, MPU6050 board, 2 screws M2.5 x 6 with nuts, 4 jumper wires",
    do: ["Fix the driver board on top of the spine.",
         "Screw the accelerometer board flat to the spine, next to the axle, with its X arrow pointing forward.",
         "Solder four jumper wires from it to the four pins of the driver board's little display (power, ground, data, clock): wires J1 to J4. The display and the accelerometer share those two signal lines.",
         "Plug the two drive servos into the board's two bus sockets with the cables that came with them (B1, B2)."] },
  { t: "power: protection board, switch and finger tab", scope: "core", view: [-0.3, 1, 0.8], add: (p) => /^bms$|^powerboard$|^switch/.test(p.id),
    parts: "3S protection and balance board, electronic switch board, miniature slide switch, printed finger tab, 4 screws M2.5 x 6 with nuts",
    do: ["Screw the protection board and the electronic switch board flat to the spine, either side of the accelerometer.",
         "Push the slide switch into the notch at the very top of the spine rim and solder its two wires to the outside-switch pads of the switch board (P4).",
         "Press the printed tab onto the switch lever. It stands up in the gap between the tyres, 2.5 mm below the tread, where a fingertip can slide it. The core always hangs upright, so the tab is always at the top.",
         "Wire battery to protection board to switch board to the driver board's power plug (P1 to P3), and plug the battery's balance lead into the protection board. Leave the slide switch off."] },
  { t: "axle hubs and slip rings", scope: "core", view: [0.2, -1, 0.3], add: (p) => /^slipring|^axle_hub/.test(p.id),
    parts: "2 axle hubs, 2 capsule slip rings 12.5 mm 6 wire, 3 screws M3 x 45 with nyloc nuts, 2 set screws M3 x 6",
    do: ["Put one hub on each side of the spine, on the axle line, and clamp both with three long M3 screws that pass through the spine.",
         "Slide a slip ring into each hub, turning end pointing out, with its fixed leads coming out of the slot at the base of the hub. Pinch the ring with the set screw: just snug, the body is thin.",
         "Solder the fixed leads of each ring to a three-pin servo plug (S1 to S5) and plug it into the free socket of that side's drive servo.",
         "Join wire 6 of both rings to one jumper and plug it onto the signal pin of the driver board's RGB port (S6). Both heads move together, so they share one signal."] },
  { t: "half shell, tyre ring and tread", scope: "half", view: [0.5, 1, 0.3], add: (p) => /^pod_|^tire_|^tread_|^tail_weight|^sternum/.test(p.id),
    parts: "half shell, tyre ring, tread band, tail weight, sternum strip, 8 screws M3 x 16 with nuts, 1 screw M3 x 10",
    do: ["Build two halves, mirror images of each other. The view shows the left one from the outside.",
         "Drop eight M3 nuts into the pockets of the tyre ring, then screw the half shell's flange to it with eight M3 x 16 screws.",
         "The ring has 154 teeth inside and a lip with four gaps on its inner edge: that lip is the twist-lock.",
         "Stretch the tread band over the ring. The stripes point the same way on both halves when seen from the front, making a chevron.",
         "Screw the tail weight inside the rear of the fender."] },
  { t: "yaw servos", scope: "half", view: [0.5, 1, 0.3], add: (p) => /^yaw_servo/.test(p.id),
    parts: "2 ST3215 per half, 4 screws M2 x 8 self-tapping per half",
    do: ["Stand the two yaw servos in the pylon, shaft pointing down, and fix each with two M2 screws through the pylon's top plate.",
         "Front servo is 11 (21 on the right half), rear is 13 (23). Check the numbers you wrote on the cases."] },
  { t: "yokes, lift servos and spars", scope: "half", view: [0.5, 1, 0.3], add: (p) => /^yoke|^lift_servo|^spar_(FL|RL|FR|RR)$/.test(p.id),
    parts: "per leg: yoke, ST3215, spar, 8 horn screws M3 x 6, 2 screws M2 x 8",
    do: ["With the yaw servo at its middle position, screw the yoke to its horn with four M3 screws so the yoke points 30 degrees outward, the folded home angle.",
         "Slide the lift servo into the yoke and fix its case to the yoke ears with two M2 screws.",
         "With the lift servo at its middle position, screw the spar hub to the lift horn with four M3 screws, spar folded up against the shell."] },
  { t: "leg armour", scope: "half", view: [0.5, 1, 0.3], add: (p) => /^spar_thigh|^spar_shin|^shield/.test(p.id),
    parts: "per leg: thigh panel, shin panel, shoulder shield, 4 screws M2.5 x 8, 2 screws M3 x 8 with nuts",
    do: ["Screw the thigh and shin panels to the spar, two M2.5 screws each.",
         "Screw the shoulder shield to the web of the yoke with two M3 screws and nuts. It laps over the thigh panel like a pauldron and must not touch it through the whole lift."] },
  { t: "petals", scope: "half", view: [0.6, 1, -0.35], add: (p) => /^petal|^badge|^mark/.test(p.id),
    parts: "per leg: petal shell, ring inlay, 3 screws M3 x 10 countersunk with nuts",
    do: ["Drop three M3 nuts into the spar flange and screw the petal to it from outside with three countersunk screws.",
         "Press the orange ring inlay into the petal.",
         "Move the leg through its lift by hand: the petal must close flush into the half shell without rubbing."] },
  { t: "head", scope: "half", ghost: true, view: [1, 0.8, 0.5], add: (p) => /^head_|^neck|^visor|^eye/.test(p.id),
    parts: "per half: micro servo, shelf, cowl, neck, half head, visor, eye lens, LED, 2 screws M3 x 8 with nuts, 2 screws M2 x 8",
    do: ["Screw the shelf to the top front of the fender and the micro servo to the shelf.",
         "Push the LED into the eye lens from behind, run its two wires down the neck, and clip the visor and eye into the half head.",
         "Press the neck onto the micro servo horn with the head stowed, tucked back inside the ball (the shell is drawn see-through here), then fit the cowl over the servo.",
         "The head has two natural stops: stowed, the neck rests on the cowl; out, the two half heads meet on the centre line. Set the servo travel in software 3 degrees short of each so it never pushes against them."] },
  { t: "wire the half", scope: "half", view: [-0.5, 1, 0.5], add: (p) => /^ubec|^charge_jack/.test(p.id), glow: (p) => /servo/.test(p.type),
    parts: "3 servo cables, 5 V regulator, 220 ohm resistor, charge socket (left half only), 6 small cable ties",
    do: ["Chain the four leg servos with the cables that came with them: front yaw, front lift, rear yaw, rear lift (H1 to H3).",
         "Stick the 5 V regulator to the fender above the pylon, toward the rear. Its input taps 12 V and ground; its output feeds the micro servo and, through the resistor, the eye LED (H4 to H10).",
         "Left half only: push the charge socket's wires through the hole in the fender, upper rear, fix the socket there and join it to 12 V and ground (C1, C2).",
         "Leave a three-pin socket and one signal socket hanging at the centre of the half for the slip ring.",
         "Cable path: everything runs along the fender face and up the back wall of the pylon, tied at three points each side. Nothing may hang below the pylon, where the legs fold.",
         "The slip ring's turning leads come through the centre hole of the fender and are tied to the pylon: that tie is what turns the ring."] },
  { t: "join the halves to the core", scope: "all", view: [1, -0.9, 0.45], add: () => false, glow: (p) => /^pod_|^tire_/.test(p.id),
    parts: "the core, both halves",
    do: ["Feed the slip ring's turning leads through the centre hole of the fender and plug them in.",
         "Turn the half until the four gaps in its lip line up with the four bearings. Because the lower bearings sit closer together, this happens at one angle only: the mark on the lip goes to the top.",
         "Push the half on until the bearings are inside the groove and the teeth slide into the pinion, then turn it a quarter turn. It is now locked: at any other angle at least two bearings are behind the lip.",
         "Do the same on the other side.",
         "The firmware never parks a half at the release angle, and passes through it only while rolling. Not yet tested: how stiff the two halves are on four bearings each when the robot stands on its legs."] },
  { t: "first power-up", scope: "all", view: [1, -0.9, 0.45], add: () => false, glow: (p) => p.id === "controller" || p.id === "imu" || p.id === "battery",
    parts: "a stand that holds the ball off the table",
    do: ["First, with a meter: plug the charger into the charge socket with the slide switch on and check 12.6 V arrives at the protection board's output pads. Current has to pass backward through the driver board and the switch board; if either blocks it, run two extra wires from the slip ring plug straight to the protection board.",
         "On the stand, legs folded, slide the tab to on. Scan the bus: ten servos must answer, each with its own number.",
         "Read the accelerometer: tilt the core by hand and check forward and back read with opposite signs.",
         "Set the software limits before moving anything: yaw 0 to 48 degrees, lift 0 to 106 degrees, and no yaw below a lift of the interlock table in the README.",
         "Turn each half slowly. The core should hang still while the shell turns round it.",
         "To charge: stand the robot up, open the rear left petal by hand or by command, and plug a 12.6 V 3S charger (1 to 2 A) into the socket. The slide switch stays on while charging."] },
];

// ---------------------------------------------------------------- wires
const WIRES = [
  ["P1", "battery XT60", "protection board B+ and B-; balance lead to its balance plug", "red and black 16 AWG, plus the pack's own balance lead", "battery, protected"],
  ["P2", "protection board P+ and P-", "electronic switch board, input", "red and black, 16 AWG", "12 V, switched next"],
  ["P3", "electronic switch board, output", "driver board DC socket (5.5 x 2.1 mm plug)", "red and black, 18 AWG", "12 V for everything"],
  ["P4", "slide switch, 2 legs", "electronic switch board, outside-switch pads", "2 thin wires, 26 AWG", "on or off"],
  ["B1", "driver board, bus socket", "drive servo 1 (left)", "3-pin servo cable, in the servo box", "12 V, ground, bus data"],
  ["B2", "driver board, bus socket", "drive servo 2 (right)", "3-pin servo cable", "12 V, ground, bus data"],
  ["J1", "accelerometer VCC", "display pin VCC (3.3 V)", "jumper, red, soldered", "sensor power"],
  ["J2", "accelerometer GND", "display pin GND", "jumper, black, soldered", "sensor ground"],
  ["J3", "accelerometer SDA", "display pin SDA (GPIO 21)", "jumper, blue, soldered", "I2C data"],
  ["J4", "accelerometer SCL", "display pin SCL (GPIO 22)", "jumper, yellow, soldered", "I2C clock"],
  ["S1, S2", "drive servo's second socket, 12 V pin", "slip ring wires 1 and 2", "two ring wires in parallel", "12 V into the half, 2 A per wire"],
  ["S3, S4", "drive servo's second socket, ground pin", "slip ring wires 3 and 4", "two ring wires in parallel", "ground"],
  ["S5", "drive servo's second socket, data pin", "slip ring wire 5", "one ring wire", "servo bus"],
  ["S6", "driver board RGB port, signal pin (GPIO 23)", "wire 6 of both slip rings", "one jumper, white, split in two", "head servo signal, both heads"],
  ["H1", "slip ring, turning end (wires 1 to 5)", "front yaw servo", "3-pin plug soldered to the ring leads", "12 V, ground, bus data"],
  ["H2", "front yaw servo", "front lift servo", "3-pin servo cable", "bus chain"],
  ["H3", "front lift servo", "rear yaw servo, then rear lift servo", "2 servo cables, one may need a 20 cm extension", "bus chain"],
  ["H4, H5", "12 V and ground at the slip ring plug", "5 V regulator input", "2 short wires, 22 AWG", "regulator feed"],
  ["H6, H7", "5 V regulator output", "micro servo red and brown", "2 short wires", "head servo power"],
  ["H8", "slip ring wire 6", "micro servo orange", "1 wire", "head servo signal"],
  ["H9, H10", "5 V regulator output, through a 220 ohm resistor", "eye LED", "2 thin wires down the neck", "the eye is lit whenever the robot is on"],
  ["C1, C2", "charge socket (left half only)", "12 V and ground at the slip ring plug", "2 wires, 20 AWG", "12.6 V in, when charging"],
];
const tb = $("#wires tbody");
for (const w of WIRES) tb.insertAdjacentHTML("beforeend", "<tr>" + w.map((c, i) => `<td${i === 0 ? ' class="id"' : ""}>${c}</td>`).join("") + "</tr>");

// ---------------------------------------------------------------- wiring diagram (drawn here so both halves stay identical)
(function diagram() {
  const W = 1000, H = 600, o = [];
  const box = (x, y, w, h, label, sub, cls = "") => o.push(`<g class="bx ${cls}"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="5"/><text x="${x + w / 2}" y="${y + h / 2 - (sub ? 3 : -4)}">${label}</text>${sub ? `<text class="sub" x="${x + w / 2}" y="${y + h / 2 + 12}">${sub}</text>` : ""}</g>`);
  const wire = (pts, cls, label, lx, ly) => { o.push(`<polyline class="w ${cls}" points="${pts.map((p) => p.join(",")).join(" ")}"/>`); if (label) o.push(`<text class="wl" x="${lx}" y="${ly}">${label}</text>`); };
  o.push(`<rect class="zone" x="330" y="20" width="340" height="560" rx="8"/><text class="zt" x="500" y="42">core (hangs still)</text>`);
  box(440, 52, 120, 34, "battery", "3S, 11.1 V"); box(425, 100, 150, 32, "protection board", "3S, balance"); box(425, 146, 150, 32, "switch board", "+ slide switch at the rim");
  box(410, 196, 180, 62, "ESP32 servo driver", "bus, I2C, RGB port", "hot");
  box(440, 296, 120, 44, "accelerometer", "MPU6050", "hot");
  wire([[500, 86], [500, 100]], "pwr", "P1", 508, 97); wire([[500, 132], [500, 146]], "pwr", "P2", 508, 143); wire([[500, 178], [500, 196]], "pwr", "P3", 508, 191);
  wire([[470, 258], [470, 296]], "sig"); wire([[490, 258], [490, 296]], "sig"); wire([[510, 258], [510, 296]], "sig"); wire([[530, 258], [530, 296]], "sig", "J1 to J4", 540, 282);
  for (const s of [-1, 1]) {
    const L = s < 0, X = (x) => 500 + s * x, name = L ? "left" : "right", n = L ? 10 : 20;
    const bx = (x, w) => (s < 0 ? X(x) - w : X(x));
    o.push(`<rect class="zone" x="${L ? 20 : 690}" y="20" width="290" height="560" rx="8"/><text class="zt" x="${L ? 165 : 835}" y="42">${name} half (rolls)</text>`);
    box(bx(40, 110), 386, 110, 50, `drive servo ${L ? 1 : 2}`, "ST3215-HS");
    wire([[X(90), 227], [X(120), 227], [X(120), 386]], "bus", L ? "B1" : "B2", X(120) + (L ? -24 : 8), 320);
    box(bx(40, 110), 470, 110, 40, "slip ring", "6 wires");
    wire([[X(95), 436], [X(95), 470]], "bus", L ? "S1 to S5" : "S1 to S5", X(95) + (L ? -62 : 8), 458);
    wire([[X(90), 246], [X(160), 246], [X(160), 500], [X(150), 500]], "sig", "S6", X(160) + (L ? -22 : 6), 360);
    const hx = (x) => X(190 + x);
    wire([[X(150), 490], [X(250), 490], [X(250), 100]], "bus", "H1", X(250) + (L ? 6 : -22), 470);
    const sv = ["front yaw " + (n + 1), "front lift " + (n + 2), "rear yaw " + (n + 3), "rear lift " + (n + 4)];
    sv.forEach((t, i) => { box(bx(200, 100), 60 + i * 62, 100, 40, t, "ST3215"); if (i) wire([[X(250), 100 + (i - 1) * 62], [X(250), 60 + i * 62]], "bus", i === 1 ? "H2" : i === 2 ? "H3" : "", X(250) + (L ? 6 : -22), 116 + (i - 1) * 62); });
    box(bx(330, 120), 330, 120, 40, "5 V regulator", "3 A");
    wire([[X(250), 420], [X(390), 420], [X(390), 370]], "pwr", "H4, H5", X(300), 414);
    box(bx(330, 120), 240, 120, 40, "head servo", "MG90S");
    wire([[X(380), 330], [X(380), 280]], "pwr5", "H6, H7", X(380) + (L ? -52 : 8), 312);
    wire([[X(150), 506], [X(470), 506], [X(470), 260], [X(450), 260]], "sig", "H8", X(430), 500);
    box(bx(330, 120), 160, 120, 34, "eye LED", "+ 220 ohm");
    if (L) { box(bx(330, 120), 446, 120, 34, "charge socket", "5.5 x 2.1 mm"); wire([[X(390), 446], [X(390), 420]], "pwr", "C1, C2", X(390) + 8, 438); }
    wire([[X(410), 330], [X(410), 300], [X(462), 300], [X(462), 177], [X(450), 177]], "pwr5", "H9, H10", X(400) + (L ? -4 : -44), 222);
  }
  o.push(`<g class="key"><line class="w pwr" x1="356" y1="553" x2="386" y2="553"/><text x="392" y="557">12 V and ground</text><line class="w bus" x1="356" y1="569" x2="386" y2="569"/><text x="392" y="573">servo bus</text><line class="w pwr5" x1="520" y1="553" x2="550" y2="553"/><text x="556" y="557">5 V</text><line class="w sig" x1="520" y1="569" x2="550" y2="569"/><text x="556" y="573">signal</text></g>`);
  $("#diagram").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Wiring diagram: battery, protection board, switch board, driver board and accelerometer in the core; a drive servo and slip ring on each side; four leg servos, a 5 volt regulator, a head servo and an eye LED in each half">${o.join("")}</svg>`;
})();

// ---------------------------------------------------------------- step text
const list = $("#steps");
STEPS.forEach((s, i) => list.insertAdjacentHTML("beforeend",
  `<article class="step" data-i="${i}"><div class="no">${String(i + 1).padStart(2, "0")}</div><div><h3>${s.t}</h3><p class="need">${s.parts}</p><ol>${s.do.map((d) => `<li>${d}</li>`).join("")}</ol></div></article>`));

// ---------------------------------------------------------------- the view
const canvas = $("#view"), stage = $(".stage");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.95;
const scene = new THREE.Scene(); scene.background = new THREE.Color("#cfcec9");
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.03).texture;
const camera = new THREE.PerspectiveCamera(30, 1, 5, 20000);
const controls = new OrbitControls(camera, canvas); controls.enableDamping = true; controls.enableZoom = false; controls.enablePan = false;
const key = new THREE.DirectionalLight(0xffffff, 2.0); key.position.set(400, 900, 500); scene.add(key, new THREE.HemisphereLight(0xffffff, 0xb8b6ae, 0.6));

const COL = { pla: "#74763a", shell: "#74763a", pod: "#74763a", dark: "#2b2c2e", tire: "#1b1c1e", tread: "#a9a8a2", servo: "#17181a", microservo: "#2a50b8", steel: "#9ba1a8", pcb: "#1f7a52",
  battery: "#274a9c", orange: "#ff5a1e", badge: "#ff5a1e", eyeglow: "#ff5a1e", visor: "#141516", horn: "#c8c9cc", ink: "#141516", bearing: "#b9bcc0", slip: "#c0a35a" };
const [gltf, data] = await Promise.all([new GLTFLoader().loadAsync("models/orbot.glb"), fetch("data/parts.json").then((r) => r.json())]);
scene.add(gltf.scene);
const info = Object.fromEntries(data.parts.map((p) => [p.id, p]));
const meshes = [];
gltf.scene.traverse((o) => {
  if (!o.isMesh || !info[o.name]) return;
  const mn = o.material.name;
  o.userData.p = info[o.name];
  o.userData.own = new THREE.MeshStandardMaterial({ color: COL[mn] || COL[info[o.name].type] || "#74763a", roughness: mn === "steel" || mn === "horn" ? 0.35 : 0.6, metalness: mn === "steel" || mn === "horn" || mn === "bearing" ? 0.85 : 0.0 });
  o.userData.old = new THREE.MeshStandardMaterial({ color: "#b4b2ab", roughness: 0.9 });
  o.userData.ghost = new THREE.MeshStandardMaterial({ color: "#b4b2ab", roughness: 0.9, transparent: true, opacity: 0.16, depthWrite: false });
  o.userData.glow = new THREE.MeshStandardMaterial({ color: "#ff5a1e", roughness: 0.5 });
  meshes.push(o);
});
// the step at which each part first goes on (step 0 only shows the servos; they are fitted later)
const firstAt = (p) => { for (let i = 1; i < STEPS.length; i++) if (STEPS[i].add(p)) return i; return 1; };
for (const o of meshes) o.userData.at = firstAt(o.userData.p);

let goal = null, cur = -1;
function show(i) {
  if (i === cur) return; cur = i;
  const s = STEPS[i], box = new THREE.Box3(); let n = 0;
  for (const o of meshes) {
    const p = o.userData.p, isNew = i === 0 ? s.add(p) : o.userData.at === i, lit = s.glow && s.glow(p);
    let vis = i === 0 ? isNew : o.userData.at <= i;
    if (s.scope === "half") vis = vis && LEFT.test(p.id) && p.group !== "body";
    if (s.scope === "core") vis = vis && p.group === "body";
    o.visible = vis;
    o.material = isNew ? o.userData.own : lit ? o.userData.glow : s.ghost ? o.userData.ghost : o.userData.old; o.renderOrder = isNew ? 0 : 1;
    if (vis && (isNew || lit || (!s.glow && s.add === undefined))) { box.expandByObject(o); n++; }
  }
  if (!n) for (const o of meshes) if (o.visible) box.expandByObject(o);
  const c = box.getCenter(new THREE.Vector3()), r = Math.max(box.getSize(new THREE.Vector3()).length() / 2 * 1.25, 120);
  const dist = r / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * (camera.aspect < 1 ? 1.25 / camera.aspect : 1.12);
  goal = { c, p: c.clone().add(B(...s.view).normalize().multiplyScalar(dist)) };
  $(".stage .cap b").textContent = String(i + 1).padStart(2, "0") + " " + s.t;
  $(".stage .cap span").textContent = s.scope === "half" ? "left half, seen from the outside. the right half is its mirror image." : s.scope === "core" ? "the core" : "the whole robot";
  document.querySelectorAll(".step").forEach((e) => e.classList.toggle("on", +e.dataset.i === i));
}
function size() { const w = stage.clientWidth, h = stage.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); const k = cur; cur = -1; show(Math.max(k, 0)); }
new ResizeObserver(size).observe(stage); size();
controls.addEventListener("start", () => { goal = null; });
const io = new IntersectionObserver((es) => { for (const e of es) if (e.isIntersecting) show(+e.target.dataset.i); }, { rootMargin: "-42% 0px -42% 0px" });
document.querySelectorAll(".step").forEach((e) => { io.observe(e); e.addEventListener("click", () => show(+e.dataset.i)); });
const q = new URLSearchParams(location.search).get("step"); if (q) { show(+q - 1); if (!new URLSearchParams(location.search).has("still")) document.querySelector(`.step[data-i="${+q - 1}"]`).scrollIntoView(); if (goal) { camera.position.copy(goal.p); controls.target.copy(goal.c); } }
else if (goal) { camera.position.copy(goal.p); controls.target.copy(goal.c); }
renderer.setAnimationLoop(() => {
  if (goal) { camera.position.lerp(goal.p, 0.12); controls.target.lerp(goal.c, 0.12); }
  controls.update(); renderer.render(scene, camera);
});
document.body.classList.add("ready");
