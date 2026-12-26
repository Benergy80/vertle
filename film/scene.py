"""Film shots of vertle in a plain grey studio, driven by the simulation (vertle_anim.blend).

    blender -b ../vertle_anim.blend -P scene.py -- <shot> [preview] [first last]

Frames go to film/out/<shot>/0001.png ... (24 fps). Each shot maps film time to simulation frames (so a fold can
run slow and a pirouette fast) and flies its own camera. Units are millimetres.
"""
import bpy, math, os, sys
from mathutils import Vector, Matrix

A = sys.argv[sys.argv.index("--") + 1:]
SHOT = A[0]; PREVIEW = "preview" in A
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out", SHOT); os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene

def rgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def mat(name, col, rough=0.5, metal=0.0, coat=0.0, emit=None, es=0.0, coat_rough=0.1):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb(col), 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = coat_rough
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb(emit), 1); b.inputs["Emission Strength"].default_value = es
    return m

ROBOT = dict(
    shell=mat("shell", "#6b6a3e", 0.34, coat=0.6, coat_rough=0.18), pod=mat("pod", "#4f4e2e", 0.42, coat=0.3, coat_rough=0.3),
    dark=mat("dark", "#2c2c1c", 0.46, coat=0.2, coat_rough=0.3), frame=mat("frame", "#b4b7bb", 0.5), tire=mat("tyre", "#111214", 0.78),
    tread=mat("tread", "#8a8c90", 0.86), gear=mat("gear", "#d9841c", 0.45), accent=mat("accent", "#ff4f12", 0.32, coat=0.5),
    eyeglow=mat("eye", "#ff6a1a", 0.3, emit="#ff5a12", es=6.0), visor=mat("visor", "#060607", 0.12, coat=1.0, coat_rough=0.05),
    servo=mat("servo", "#17181b", 0.42), microservo=mat("micro", "#1b3a7a", 0.4), horn=mat("horn", "#c4c6ca", 0.3, metal=1.0),
    steel=mat("steel", "#8f9399", 0.35, metal=1.0), battery=mat("battery", "#27489b", 0.45), pcb=mat("pcb", "#125f33", 0.5),
    slip=mat("slip", "#c39a35", 0.3, metal=1.0), pla=mat("pla", "#a0a0a0", 0.55), ink=mat("ink", "#1b1c16", 0.7))
robot = []
for o in list(sc.objects):
    if o.type == "MESH" and "group" in o.keys():
        m = o.material_slots[0].material.name.split(".")[0]
        o.data.materials.clear(); o.data.materials.append(ROBOT.get(m, ROBOT["pla"]))
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); o.data.set_sharp_from_angle(angle=math.radians(32))
        robot.append(o)
for n in ("ground", "cam_ext", "cam_cut"):
    o = bpy.data.objects.get(n)
    if o: bpy.data.objects.remove(o, do_unlink=True)

# ---- studio: one grey floor that runs into a grey world, soft key from the upper left, a low fill
bpy.ops.mesh.primitive_plane_add(size=60000, location=(0, 0, 0))
floor = bpy.context.object; floor.data.materials.append(mat("floor", "#dfdfdb", 0.62, coat=0.08, coat_rough=0.4))
w = bpy.data.worlds.new("w"); w.use_nodes = True; sc.world = w
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs["Color"].default_value = (*rgb("#e9e9e6"), 1); bg.inputs["Strength"].default_value = 0.95
sd = bpy.data.lights.new("key", "SUN"); sd.energy = 3.2; sd.angle = math.radians(9); sd.color = (1.0, 0.97, 0.93)
key = bpy.data.objects.new("key", sd); sc.collection.objects.link(key); key.rotation_euler = (math.radians(52), 0, math.radians(-38))
cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
cd.sensor_width = 36; cd.clip_start = 10; cd.clip_end = 80000
root = bpy.data.objects["orbot"]

def aim(pos, tgt, lens, fstop=0.03):
    cam.location = pos; cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    cd.lens = lens; cd.dof.use_dof = True; cd.dof.focus_distance = (Vector(tgt) - Vector(pos)).length; cd.dof.aperture_fstop = fstop

def sim(t):
    t = max(1.0, min(float(sc.frame_end), t)); sc.frame_set(int(t), subframe=t - int(t))
    p = root.matrix_world.translation.copy(); yaw = root.matrix_world.to_euler("XYZ").z
    return p, yaw

ease = lambda u: u * u * (3 - 2 * u)
def rot(v, yaw):
    c, s = math.cos(yaw), math.sin(yaw); return Vector((v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2]))

# ---- exploded view: the same layout as the digital twin (offsets in the robot's own axes, mm)
def ex_type(n):
    for pre, t in (("head_servo", "headservo"), ("head_mount", "headmount"), ("head_cowl", "headcowl"), ("sternum", "sternum"), ("tail_weight", "tailweight"),
                   ("spar_thigh", "thigh"), ("spar_shin", "shin"), ("drive_servo", "drive"), ("bearing_bolt", "bolt")):
        if n.startswith(pre): return t + ("_horn" if n.endswith("_horn") else "")
    if n.endswith("_idler"): return "yaw_idler"
    if n.endswith("_horn"): return "yaw_horn" if n.startswith("yaw") else "lift_horn"
    if n.startswith("yaw_servo"): return "yaw_servo"
    if n.startswith("lift_servo"): return "lift_servo"
    for pre, t in (("axle_hub", "hub"), ("switch_tab", "switchtab"), ("charge_jack", "jack"), ("bms", "bms"), ("powerboard", "powerboard"), ("switch", "switch"), ("ubec", "ubec")):
        if n.startswith(pre): return t
    for k in ("mark", "head", "neck", "visor", "eye", "shield", "petal", "badge", "spar", "yoke", "pod", "tread", "tire", "spine", "tray", "pinion", "bearing", "battery", "controller", "imu", "keel", "slipring"):
        if n.startswith(k): return k
    return "spine"
EX = dict(petal=(0, lambda s, f: (f * 120, s * 520, 20)), mark=(0, lambda s, f: (f * 120, s * 520, 20)), badge=(0, lambda s, f: (f * 165, s * 590, 55)), spar=(1, lambda s, f: (f * 62, s * 415, -10)),
          thigh=(1, lambda s, f: (f * 100, s * 445, -45)), shin=(1, lambda s, f: (f * 100, s * 475, 25)), shield=(1, lambda s, f: (f * 80, s * 300, 45)),
          lift_servo=(1, lambda s, f: (f * 44, s * 330, -4)), lift_horn=(1, lambda s, f: (f * 22, s * 330, -4)), yoke=(1, lambda s, f: (f * 44, s * 272, 30)),
          yaw_servo=(1, lambda s, f: (f * 44, s * 216, 64)), yaw_horn=(1, lambda s, f: (f * 44, s * 216, 92)), yaw_idler=(1, lambda s, f: (f * 44, s * 216, 36)),
          head=(1, lambda s, f: (45, s * 330, 150)), visor=(1, lambda s, f: (80, s * 330, 150)), eye=(1, lambda s, f: (102, s * 330, 150)), neck=(1, lambda s, f: (25, s * 300, 118)),
          headservo=(1, lambda s, f: (60, s * 216, 135)), headmount=(2, lambda s, f: (40, s * 150, 112)), headcowl=(2, lambda s, f: (75, s * 165, 150)),
          sternum=(2, lambda s, f: (0, s * 190, 60)), tailweight=(2, lambda s, f: (-40, s * 150, 70)),
          pod=(2, lambda s, f: (0, s * 112, 0)), tire=(2, lambda s, f: (0, s * 50, 0)), tread=(2, lambda s, f: (0, s * 50, 105)), slipring=(2, lambda s, f: (0, s * 64, 0)),
          drive=(3, lambda s, f: (s * 128, 0, -58)), drive_horn=(3, lambda s, f: (s * 128, s * 14, -58)), pinion=(3, lambda s, f: (s * 128, s * 34, -58)),
          keel=(3, lambda s, f: (0, s * 16, -104)), battery=(3, lambda s, f: (0, 0, -196)), tray=(3, lambda s, f: (0, 0, -150)), controller=(3, lambda s, f: (0, 0, 128)), imu=(3, lambda s, f: (-70, 40, 60)), hub=(3, lambda s, f: (0, s * 62, 0)), bms=(3, lambda s, f: (80, 40, 60)), powerboard=(3, lambda s, f: (-120, 40, 30)), switch=(3, lambda s, f: (0, 0, 150)), switchtab=(3, lambda s, f: (0, 0, 185)), jack=(2, lambda s, f: (-70, s * 150, 80)), ubec=(2, lambda s, f: (-30, s * 150, 110)),
          bearing=(3, lambda s, f: (0, s * 10, 0)), bolt=(3, lambda s, f: (0, 0, 0)), spine=(3, lambda s, f: (0, 0, 0)))
BASE = None
def explode(k):
    """k: 0 assembled .. 1 apart. Call after sim() has put the closed robot where it should be."""
    global BASE
    if BASE is None:
        BASE = {}
        for o in robot:
            mw = o.matrix_world.copy(); c = sum((mw @ Vector(b) for b in o.bound_box), Vector()) / 8 - root.matrix_world.translation
            n = o.name; s = -1 if (n.endswith("_R") or "_R_" in n) else 1 if (n.endswith("_L") or "_L_" in n) else (1 if c.y >= 0 else -1)
            if o["group"] != "body": s = 1 if c.y >= 0 else -1
            st, fn = EX[ex_type(n)]
            BASE[o.name] = (mw, st, Vector(fn(s, 1 if c.x >= 0 else -1)))
    for o in robot:
        mw, st, off = BASE[o.name]
        start = st * 0.2; kk = ease(max(0.0, min(1.0, (k - start) / 0.4)))
        o.matrix_world = Matrix.Translation(off * kk + Vector((0, 0, 190 * ease(k)))) @ mw

# ---- shots: frames, and for u in 0..1 a function that poses the robot and aims the camera
track = {}
def follow(p, k=0.14):
    track["p"] = p.copy() if "p" not in track else track["p"] + (p - track["p"]) * k
    return track["p"]

def roll_in(u):
    p, yaw = sim(84 + 62 * u); t = follow(Vector((p.x, p.y, 118)))
    aim(t + Vector((260 - 120 * u, -1050, 150)), t + Vector((60, 0, -8)), 62)
def tread(u):
    p, yaw = sim(13 + 38 * u)
    aim(Vector((p.x + 560, p.y - 250 + 90 * u, 78)), Vector((p.x, p.y, 112)), 78, 0.02)
def park(u):
    p, yaw = sim(268 + 126 * u); t = follow(Vector((p.x, p.y, 110)), 0.2)
    aim(t + Vector((760, -760, 560)), t, 55)
def open_(u):
    p, yaw = sim(394.5 + 16.2 * ease(u)); a = yaw + math.radians(-38 + 16 * u)
    aim(Vector((p.x, p.y, 0)) + rot((820, 0, 300), a), Vector((p.x, p.y, 96)), 60)
def head(u):
    p, yaw = sim(410 + 7.0 * ease(min(1.0, u * 1.25))); a = yaw + math.radians(24 - 30 * u)
    aim(Vector((p.x, p.y, 0)) + rot((560, 0, 205), a), Vector((p.x, p.y, 0)) + rot((95, 0, 78), yaw), 80, 0.02)
def walk(u):
    p, yaw = sim(417 + 100 * u); t = follow(Vector((p.x, p.y, 92)), 0.3); a = yaw + math.radians(-52 + 30 * u)
    aim(Vector((t.x, t.y, 0)) + rot((900, 0, 330), a), t, 55)
def walk_low(u):
    p, yaw = sim(452 + 60 * u); t = follow(Vector((p.x, p.y, 70)), 0.3)
    aim(Vector((t.x, t.y, 0)) + rot((330, -640, 42), yaw), Vector((t.x, t.y, 74)) + rot((40, 0, 0), yaw), 58, 0.02)
def fold(u):
    p, yaw = sim(551.5 + 24.5 * ease(u)); a = yaw + math.radians(40 - 20 * u)
    aim(Vector((p.x, p.y, 0)) + rot((820, 0, 290), a), Vector((p.x, p.y, 100)), 60)
def roll_out(u):
    p0, _ = sim(84); p, yaw = sim(84 + 46 * u)
    aim(Vector((p0.x - 480, p0.y - 330, 105)), Vector((p.x, p.y, 112)), 50)
def explode_(u):
    p, yaw = sim(1)
    explode(min(1.0, u * 1.45)); a = math.radians(-66 + 46 * u); d = 950 + 1500 * ease(min(1.0, u * 1.45))
    aim(Vector((p.x, p.y, 0)) + rot((d, 0, 0.42 * d + 120), a), Vector((p.x, p.y, 118 + 150 * ease(min(1.0, u * 1.45)))), 50, 0.05)
def finale(u):
    # unfold and head out, stand, head in and fold, while the camera goes all the way round
    if u < 0.42: t = 394.5 + 22.5 * ease(u / 0.42)
    elif u < 0.54: t = 417.0
    else: t = 551.5 + 24.5 * ease(min(1.0, (u - 0.54) / 0.40))
    p, yaw = sim(t); a = yaw + math.radians(-150 + 420 * u); h = 230 + 330 * math.sin(math.pi * u) ** 2
    aim(Vector((p.x, p.y, 0)) + rot((980 - 120 * math.sin(math.pi * u), 0, h), a), Vector((p.x, p.y, 100)), 52)
def hero(u):
    p, yaw = sim(417); a = yaw + math.radians(-30 + 14 * u)
    aim(Vector((p.x, p.y, 0)) + rot((780 - 60 * u, 0, 200), a), Vector((p.x, p.y, 96)), 62)

SHOTS = dict(f_roll_in=(72, roll_in), f_tread=(60, tread), f_park=(84, park), f_open=(96, open_), f_head=(72, head), f_walk=(120, walk), f_walk_low=(72, walk_low),
             f_fold=(84, fold), f_roll_out=(48, roll_out), f_explode=(120, explode_), f_finale=(216, finale), f_hero=(60, hero))
n, fn = SHOTS[SHOT]
if SHOT not in ("f_roll_in", "f_tread", "f_park", "f_roll_out", "f_explode"):      # stencil only in ball mode and the exploded view
    for o in robot:
        if o.name.startswith("mark_"): o.hide_render = True

sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
try:
    pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices: d.use = True
    sc.cycles.device = "GPU"
except Exception as e:
    print("GPU not set:", e)
sc.cycles.use_denoising = True; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.05
sc.cycles.samples = 22; sc.cycles.max_bounces = 6
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.image_settings.file_format = "PNG"; sc.render.film_transparent = False; sc.render.use_motion_blur = False
sc.render.resolution_x, sc.render.resolution_y = (960, 540) if PREVIEW else (1600, 900); sc.render.resolution_percentage = 100
nums = [a_ for a_ in A[1:] if a_.isdigit()]
k0, k1 = (int(nums[0]), int(nums[1])) if len(nums) == 2 else (1, n)
frames = [n // 2] if PREVIEW and len(nums) < 2 else range(1, n + 1)
for k in frames:
    fn((k - 1) / max(1, n - 1))                 # every frame is posed in order, so the trailing camera stays smooth
    if k < k0 or k > k1: continue
    sc.render.filepath = os.path.join(OUT, ("preview_%04d.png" if PREVIEW else "%04d.png") % k)
    if os.path.exists(sc.render.filepath) and not PREVIEW: continue
    bpy.ops.render.render(write_still=True)
print("DONE", SHOT)
