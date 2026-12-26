"""Cycles renders of orb-1 in two rooms, straight from the animated simulation (vertle_anim.blend).

    blender -b ../vertle_anim.blend -P scene.py -- <shot> [preview|still|anim] [first last]

still   -> out/<shot>.png and out/<shot>_product.png (the robot alone on clear, lit and reflected by the same room:
           laid back over the Vectary-enhanced picture by vectary/compose.py)
anim    -> out/<shot>/0001.png ... at 24 fps (the simulation is keyed at 20 fps and sampled between keys)
Units are millimetres (scene unit scale 0.001). Robot frame: x forward, y left, z up; the floor is z = 0.
"""
import bpy, math, os, sys
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]
SHOT = A[0]; WHAT = A[1] if len(A) > 1 else "preview"
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, os.environ.get("ORB_OUT", "out")); os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
SIM_FPS = 20; FPS = 24

def rgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def mat(name, col, rough=0.5, metal=0.0, coat=0.0, emit=None, es=0.0, bump=None, coat_rough=0.1):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb(col), 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = coat_rough
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb(emit), 1); b.inputs["Emission Strength"].default_value = es
    if bump:                                    # (scale per mm, strength, detail): fine procedural grain
        sca, strength, detail = bump
        tc = nt.nodes.new("ShaderNodeTexCoord"); no = nt.nodes.new("ShaderNodeTexNoise"); bp = nt.nodes.new("ShaderNodeBump")
        no.inputs["Scale"].default_value = sca; no.inputs["Detail"].default_value = detail
        bp.inputs["Strength"].default_value = strength; bp.inputs["Distance"].default_value = 1.0
        nt.links.new(tc.outputs["Object"], no.inputs["Vector"]); nt.links.new(no.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m

# ---------------------------------------------------------------- robot look
ROBOT = dict(
    shell=mat("shell olive", "#6b6a3e", 0.34, coat=0.6, coat_rough=0.18, bump=(0.9, 0.012, 2)),
    pod=mat("pod olive", "#5a5935", 0.42, coat=0.3, coat_rough=0.3, bump=(0.9, 0.012, 2)),
    frame=mat("frame grey", "#b4b7bb", 0.5, bump=(2.2, 0.03, 2)),
    tire=mat("tyre", "#111214", 0.78, bump=(3.0, 0.08, 3)),
    tread=mat("tread", "#7a7c80", 0.86, bump=(3.0, 0.08, 3)),
    gear=mat("gear", "#d9841c", 0.45),
    accent=mat("accent orange", "#ff4f12", 0.32, coat=0.5),
    eyeglow=mat("eye", "#ff6a1a", 0.3, emit="#ff5a12", es=6.0),
    servo=mat("servo", "#17181b", 0.42, bump=(2.5, 0.02, 2)),
    horn=mat("horn", "#c4c6ca", 0.3, metal=1.0),
    steel=mat("steel", "#8f9399", 0.35, metal=1.0),
    battery=mat("battery", "#27489b", 0.45),
    pcb=mat("pcb", "#125f33", 0.5),
    slip=mat("slip ring", "#c39a35", 0.3, metal=1.0),
    pla=mat("pla", "#a0a0a0", 0.55),
    ink=mat("ink", "#1b1c16", 0.7),
    dark=mat("dark body", "#2c2c1c", 0.46, coat=0.2, coat_rough=0.3, bump=(2.2, 0.02, 2)),
    visor=mat("visor", "#060607", 0.12, coat=1.0, coat_rough=0.05),
    microservo=mat("micro servo", "#1b3a7a", 0.4),
)
# colourways: shell, pod (half shells), accent (ring inlays), tread, frame
WAYS = dict(
    olive=dict(shell="#6b6a3e", pod="#4f4e2e", accent="#ff5a12", tread="#8a8c90", frame="#b4b7bb"),
    armour=dict(dark="#3a120e", shell="#e8791f", pod="#a3221a", accent="#f7c61c", tread="#8a8c90", frame="#c9ccd0"),
    bomber=dict(shell="#1c63d1", pod="#2fb7e6", accent="#f4f1e8", tread="#9aa0a8", frame="#d3d6da"),
    droid=dict(dark="#26272a", shell="#eeece6", pod="#dedcd5", accent="#ff5a12", tread="#8a8c90", frame="#b4b7bb"),
    astro=dict(shell="#eeece6", pod="#1d4fc4", accent="#1d4fc4", tread="#9aa0a8", frame="#c4c6ca"),
    cyan=dict(dark="#26272a", shell="#eeece6", pod="#27b4e4", accent="#ff5a12", tread="#8a8c90", frame="#b4b7bb"),
)
WAY = os.environ.get("ORB_COLOR", "olive")
for k, h in WAYS[WAY].items():
    b = next(n for n in ROBOT[k].node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (*rgb(h), 1)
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

# ---------------------------------------------------------------- rooms
ROOM = []
def box(name, lo, hi, m, bevel=0.0):
    lo, hi = Vector(lo), Vector(hi)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(lo + hi) / 2)
    o = bpy.context.object; o.name = name; o.scale = [abs(a) for a in (hi - lo)]
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        md = o.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 3
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); o.data.set_sharp_from_angle(angle=math.radians(40))
    o.data.materials.append(m); ROOM.append(o); return o
def cyl(name, c, r, h, m, seg=48):
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=h, location=(c[0], c[1], c[2] + h / 2))
    o = bpy.context.object; o.name = name; o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); o.data.set_sharp_from_angle(angle=math.radians(40))
    o.data.materials.append(m); ROOM.append(o); return o
def sun(rot, strength, col=(1, 1, 1), angle=1.2):
    d = bpy.data.lights.new("sun", "SUN"); d.energy = strength; d.color = col; d.angle = math.radians(angle)
    o = bpy.data.objects.new("sun", d); sc.collection.objects.link(o); o.rotation_euler = [math.radians(a) for a in rot]; return o
def area(loc, target, size, watts, col=(1, 1, 1)):
    d = bpy.data.lights.new("area", "AREA"); d.energy = watts * 1e6; d.color = col; d.size = size      # mm scene: power scales by 1e6
    o = bpy.data.objects.new("area", d); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); return o
def world(exr, strength, rot=0.0):
    w = bpy.data.worlds.new("w"); w.use_nodes = True; sc.world = w; nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND"); env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "studiolights", "world", exr))
    mp = nt.nodes.new("ShaderNodeMapping"); tc = nt.nodes.new("ShaderNodeTexCoord"); mp.inputs["Rotation"].default_value[2] = math.radians(rot)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = strength
def gobo(y, m):                                 # off-camera window frame: the sun comes through it in bars
    for i, x in enumerate(range(-3600, 6400, 1250)):
        box("gobo_p%d" % i, (x, y - 40, 0), (x + 330, y + 40, 4200), m)
    box("gobo_sill", (-3600, y - 40, 0), (6400, y + 40, 520), m); box("gobo_mid", (-3600, y - 40, 2050), (6400, y + 40, 2180), m); box("gobo_top", (-3600, y - 40, 3500), (6400, y + 40, 5200), m)

def workshop():
    conc = mat("concrete", "#a9a8a3", 0.38, bump=(0.006, 0.25, 8)); wall = mat("wall", "#e6e3dc", 0.85, bump=(0.05, 0.04, 4))
    wood = mat("bench top", "#b98a55", 0.45, bump=(0.02, 0.1, 6)); steel = mat("bench steel", "#2a2c30", 0.45, metal=0.6)
    card = mat("cardboard", "#b08a5c", 0.8, bump=(0.3, 0.05, 2)); peg = mat("pegboard", "#5d5248", 0.7); grey = mat("bin", "#c9cbcf", 0.5); dark = mat("gobo", "#111111", 1.0)
    box("floor", (-4000, -4500, -40), (6500, 3000, 0), conc)
    box("wall_back", (-1800, -1500, 0), (-1760, 3000, 3200), wall); box("wall_left", (-1800, 3000, 0), (3900, 3040, 3200), wall); box("wall_far", (3900, -1500, 0), (3940, 3040, 3200), wall)
    box("base_back", (-1760, -1500, 0), (-1745, 3000, 110), grey); box("base_left", (-1760, 2985, 0), (3900, 3000, 110), grey)
    box("bench_top", (350, 2230, 880), (2250, 2950, 925), wood, 6)
    for x in (400, 2150):
        for y in (2290, 2880): box("bench_leg", (x, y, 0), (x + 50, y + 50, 880), steel, 3)
    box("bench_shelf", (400, 2290, 180), (2200, 2930, 205), steel, 2)
    box("pegboard", (300, 2975, 1150), (2300, 2990, 2150), peg)
    box("crate_a", (520, 2380, 205), (980, 2800, 560), card, 5); box("crate_b", (1150, 2420, 205), (1500, 2780, 470), grey, 8)
    box("printer", (1500, 2380, 925), (1980, 2860, 1420), steel, 10); box("printer_bed", (1560, 2440, 1010), (1920, 2800, 1030), grey)
    box("vise", (560, 2420, 925), (760, 2640, 1060), mat("vise", "#32506e", 0.4, metal=0.4), 8)
    for x in (-1750, -1380):
        for y in (250, 1610): box("rack_post", (x, y, 0), (x + 40, y + 40, 1950), steel, 3)
    for i, z in enumerate((120, 620, 1120, 1620)):
        box("rack_shelf%d" % i, (-1745, 255, z), (-1345, 1645, z + 30), wood)
        for j, y in enumerate((320, 800, 1250)):
            if (i + j) % 3: box("rack_box", (-1700, y, z + 30), (-1400, y + 340, z + 30 + 240 + 40 * ((i * 3 + j) % 3)), card if (i + j) % 2 else grey, 6)
    cyl("stool_seat", (2750, 2350, 560), 170, 35, wood); cyl("stool_leg", (2750, 2350, 0), 22, 560, steel); cyl("stool_foot", (2750, 2350, 0), 190, 14, steel)
    box("box_floor", (-1250, 2250, 0), (-750, 2750, 420), card, 6)
    cyl("spool", (-520, 2700, 0), 100, 70, mat("spool", "#ff4f12", 0.4)); cyl("tube", (3500, 2700, 0), 60, 1250, card)
    gobo(-3800, dark)
    world("interior.exr", 0.55, 40)
    sun((62, 0, -24), 7.5, (1.0, 0.93, 0.82), 1.0)
    area((900, -2600, 2600), (900, 900, 0), 2600, 130, (0.86, 0.92, 1.0))

def living():
    oak = mat("oak floor", "#b58d5e", 0.32, coat=0.25, coat_rough=0.25, bump=(0.012, 0.12, 6)); wall = mat("wall warm", "#dcd6cb", 0.85, bump=(0.05, 0.04, 4))
    rug = mat("rug", "#c9c2b4", 0.95, bump=(1.6, 0.6, 4)); sofa = mat("sofa", "#8b957d", 0.9, bump=(2.0, 0.25, 3)); leg = mat("walnut", "#4a3223", 0.4)
    brass = mat("brass", "#b8924a", 0.3, metal=1.0); shade = mat("shade", "#f3e3c2", 0.6, emit="#ffc98a", es=9.0); pot = mat("pot", "#c9cbc6", 0.5); leaf = mat("leaf", "#2f5a34", 0.5)
    book = mat("book", "#27489b", 0.6); dark = mat("gobo", "#111111", 1.0)
    box("floor", (-3000, -4500, -40), (6500, 3600, 0), oak)
    box("rug", (700, 700, -2), (3300, 2500, 1.2), rug, 0.5)
    box("wall_back", (-1200, 3600, 0), (5000, 3640, 3000), wall); box("wall_right", (-1200, -1500, 0), (-1160, 3640, 3000), wall); box("wall_far", (5000, -1500, 0), (5040, 3640, 3000), wall)
    box("base", (-1160, 3580, 0), (5000, 3600, 120), mat("baseboard", "#f1efea", 0.5))
    box("sofa_base", (900, 2700, 140), (3100, 3520, 420), sofa, 40); box("sofa_back", (900, 3300, 380), (3100, 3540, 840), sofa, 45)
    box("sofa_arm_l", (760, 2700, 140), (960, 3540, 640), sofa, 45); box("sofa_arm_r", (3040, 2700, 140), (3240, 3540, 640), sofa, 45)
    for i, x in enumerate((1000, 1720, 2440)): box("cushion%d" % i, (x, 2720, 420), (x + 640, 3300, 560), sofa, 50)
    for x in (860, 3110):
        for y in (2760, 3470): cyl("sofa_leg", (x, y, 0), 22, 140, leg)
    cyl("table_top", (3900, 2950, 520), 260, 28, leg); cyl("table_leg", (3900, 2950, 0), 20, 520, brass); cyl("table_foot", (3900, 2950, 0), 170, 12, brass)
    cyl("lamp_stem", (3900, 2950, 548), 12, 330, brass); cyl("lamp_shade", (3900, 2950, 840), 150, 230, shade)
    box("book_a", (3760, 2860, 548), (3990, 3020, 578), book, 3)
    cyl("pot", (250, 3150, 0), 190, 380, pot)
    for i in range(7):
        a = i * 0.9; cyl("leaf%d" % i, (250 + 120 * math.cos(a), 3150 + 120 * math.sin(a), 380 + 90 * i), 26 - i, 420, leaf, 12)
    box("frame", (1500, 3585, 1250), (2500, 3600, 1950), leg); box("print", (1550, 3580, 1300), (2450, 3590, 1900), mat("print", "#e9e4d8", 0.6))
    gobo(-3600, dark)
    world("sunset.exr", 0.35, 200)
    sun((74, 0, -38), 6.0, (1.0, 0.74, 0.5), 1.4)
    area((2100, -1800, 2300), (2000, 1700, 0), 2400, 90, (1.0, 0.9, 0.8))
    area((3900, 2950, 1300), (3200, 2300, 0), 500, 60, (1.0, 0.78, 0.5))

# ---------------------------------------------------------------- shots: room, simulation frame, camera, target, lens
SHOTS = dict(
    roll_hero=("workshop", 126, (1820, -640, 92), (640, 0, 118), 70),
    roll_top=("workshop", 196, (2550, -820, 1500), (1260, 760, 40), 55),
    roll_close=("workshop", 152, (1640, 330, 120), (1040, 135, 105), 62),
    walk_bloom=("living", 399, (2950, 1010, 150), (1927, 1727, 118), 68),
    walk_head=("living", 413, (2880, 1150, 300), (1975, 1727, 95), 62),
    walk_stand=("living", 417, (2800, 760, 320), (1935, 1727, 110), 58),
    walk_front=("living", 432, (3150, 1840, 130), (1945, 1727, 80), 56),
    walk_step=("living", 458, (2760, 1000, 70), (1962, 1727, 100), 66),
    walk_neck=("living", 432, (2420, 1500, 300), (2040, 1727, 190), 85),
    walk_leg=("living", 432, (2330, 1250, 330), (1975, 1640, 35), 70),
    roll_film=("workshop", (236, 480), None, None, 50),     # at speed, brake, pirouette to line up, unfold, head out
    walk_film=("living", (372, 566), None, None, 55),
)
room, frame, cpos, ctgt, lens = SHOTS[SHOT]
if room == "living" or os.environ.get("ORB_NOMARK"):     # the stencil is for ball mode: on an open petal it sits low and sideways, so walking shots leave it off
    for o in robot:
        if o.name.startswith("mark_"): o.hide_render = True
{"workshop": workshop, "living": living}[room]()
cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
cd.lens = lens; cd.sensor_width = 36; cd.clip_start = 10; cd.clip_end = 60000
root = bpy.data.objects["orbot"]
def aim(pos, tgt, focus=None):
    cam.location = pos; cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    cd.dof.use_dof = True; cd.dof.focus_distance = (Vector(focus or tgt) - Vector(pos)).length; cd.dof.aperture_fstop = FSTOP

# ---------------------------------------------------------------- render settings
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
try:
    pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices: d.use = True
    sc.cycles.device = "GPU"
except Exception as e:
    print("GPU not set:", e)
sc.cycles.use_denoising = True; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.02
sc.cycles.max_bounces = 8; sc.cycles.glossy_bounces = 4; sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.image_settings.file_format = "PNG"; sc.render.film_transparent = False
FSTOP = 0.014 if WHAT != "anim" else 0.02          # scene is in mm: f-stop numbers scale with it (0.004 here acts like f/4)

def res(w, h, samples):
    sc.render.resolution_x = w; sc.render.resolution_y = h; sc.render.resolution_percentage = 100; sc.cycles.samples = samples

if WHAT in ("preview", "still"):
    sc.frame_set(frame); aim(cpos, ctgt)
    if WHAT == "preview":
        res(960, 540, 48)
    else:
        res(*((1600, 900, 140) if os.environ.get("ORB_FAST") else (2560, 1440, 320)))
    sc.render.use_motion_blur = SHOT.startswith("roll") and SHOT != "roll_close"; sc.render.motion_blur_shutter = 0.35
    sc.render.filepath = os.path.join(OUT, SHOT + ("_preview" if WHAT == "preview" else "") + ".png")
    bpy.ops.render.render(write_still=True)
    if WHAT == "still" and not os.environ.get("ORB_FAST"):   # the robot alone, still lit and mirrored by the room
        for o in ROOM: o.visible_camera = False
        sc.render.film_transparent = True; sc.render.use_motion_blur = sc.render.use_motion_blur
        sc.render.image_settings.color_mode = "RGBA"
        sc.render.filepath = os.path.join(OUT, SHOT + "_product.png")
        bpy.ops.render.render(write_still=True)
else:
    f0, f1 = frame
    if len(A) > 3: k0, k1 = int(A[2]), int(A[3])
    else: k0, k1 = 0, int((f1 - f0) / SIM_FPS * FPS)
    res(1280, 720, 44); sc.render.use_motion_blur = (SHOT == 'roll_film'); sc.render.motion_blur_shutter = 0.5
    os.makedirs(os.path.join(OUT, SHOT), exist_ok=True)
    tg = None
    for k in range(0, k1 + 1):
        t = f0 + k * SIM_FPS / FPS
        sc.frame_set(int(t), subframe=t - int(t))
        p = root.matrix_world.translation.copy(); p.z = 115
        tg = p if tg is None else tg + (p - tg) * (0.3 if SHOT == 'roll_film' else 0.12)            # the camera trails the robot
        u = k / max(1, int((f1 - f0) / SIM_FPS * FPS))
        if SHOT == 'roll_film': u = k / 220.0                 # the first 221 frames keep their camera; past 1.0 the move carries on round the standing robot
        if SHOT == "roll_film":
            # low and wide, ahead of the ball as it charges in; a close orbit while it brakes and pirouettes; a push-in as it unfolds
            KEYS = [(0.00, 47, 900, 50, 30), (0.16, 44, 360, 58, 30), (0.30, 20, 470, 90, 34), (0.55, -35, 560, 150, 38), (0.74, -62, 640, 170, 42), (0.86, -40, 800, 190, 46), (1.00, -28, 760, 150, 50), (1.33, -2, 700, 128, 56)]
            for (u0, a0, r0, h0, l0), (u1, a1, r1, h1, l1) in zip(KEYS, KEYS[1:]):
                if u <= u1:
                    t_ = max(0.0, (u - u0) / (u1 - u0)); t_ = t_ * t_ * (3 - 2 * t_)
                    ang, rad, hh, ll = a0 + (a1 - a0) * t_, r0 + (r1 - r0) * t_, h0 + (h1 - h0) * t_, l0 + (l1 - l0) * t_
                    break
            cd.lens = ll
            aim(tg + Vector((rad * math.cos(math.radians(ang)), rad * math.sin(math.radians(ang)), hh - 115)), tg + Vector((0, 0, -12)), p)
        else:
            aim(Vector((2927, 847, 250)) + Vector((-190, 150, -70)) * u, Vector((1975, 1727, 105)), p)
        if k < k0: continue
        sc.render.filepath = os.path.join(OUT, SHOT, "%04d.png" % (k + 1))
        if os.path.exists(sc.render.filepath): continue
        bpy.ops.render.render(write_still=True)
print("DONE", SHOT, WHAT)
