"""Keyframe the simulated roll (roll_traj.json) followed by the verified unfold / walk / fold sequence.
  blender -b orbot.blend --python orbot_anim.py -- [render=ext|cut]
Saves vertle_anim.blend (two cameras: cam_ext outside view, cam_cut cutaway locked to the ball) and frames_meta.json.
"""
import bpy, sys, os, math, json
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
sys.argv = sys.argv[:1] + ['--', 'none']
import orbot_build as ob, orbot_sim as sim
P = ob.P; HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = 5; HOLD = 12; FPS = 20
CUT_HIDE = ('pod_R', 'tire_R', 'tread_R', 'petal_FR', 'petal_RR', 'badge_FR', 'badge_RR')
sc = bpy.context.scene
root = bpy.data.objects['orbot']; hL = bpy.data.objects['half_L']; hR = bpy.data.objects['half_R']
gt = P['R_TIRE']
closed = {k: (0, 0) for k in ob.LEGS}

# ---- 1. rolling, straight from the dynamics run
traj = json.load(open(os.path.join(HERE, 'roll_traj.json'))); rep = json.load(open(os.path.join(HERE, 'roll_report.json')))
t_end = rep['run']['settled_at_s'] + 0.5
PH = {'rest': 'rest', 'spin': 'spin', 'drive': 'drive', 'park': 'brake'}
frames = []
for s in traj:
    if s['t'] > t_end:
        break
    ph = PH[s['mode']]
    if s['mode'] == 'park' and rep['run']['align_start_s'] and s['t'] >= rep['run']['align_start_s']:
        ph = 'align'
    frames.append(dict(pose=closed, loc=(s['x'] * 1000, s['y'] * 1000, gt), yaw=s['yaw'], pitch=-s['phi'],
                       hl=s['thL'] + s['phi'], hr=s['thR'] + s['phi'], phase=ph, v=s['v'], phi=math.degrees(s['phi']),
                       tau=max(abs(s['tauL']), abs(s['tauR'])), t=s['t']))
last = frames[-1]
n_roll = len(frames)

# ---- 2. unfold, stand, crawl, fold (kinematic, collision-checked by orbot_sim)
W = sim.World(); K = sim.timeline()
bx = 0.0; prev = None; yaw_e = last['yaw']; base = Vector(last['loc'])
fwd = Vector((math.cos(yaw_e), math.sin(yaw_e), 0))
for i in range(len(K) - 1):
    a, b = K[i][1], K[i + 1][1]
    for s in range(STEPS + (1 if i == len(K) - 2 else 0)):
        pose = sim.lerp(a, b, s / STEPS); ob.set_pose(pose)
        feet = {k: sim.foot(W, k) for k in ob.LEGS}
        ground = min(-gt, min(f.z for f in feet.values()))
        down = tuple(k for k in ob.LEGS if feet[k].z < ground + 1.0) if ground < -gt - 0.5 else ()
        if prev and prev[0] == down and len(down) >= 3:
            bx -= sum(feet[k].x - prev[1][k].x for k in down) / len(down)
        prev = (down, feet)
        loc = base + fwd * bx; loc.z = -ground
        frames.append(dict(pose=pose, loc=tuple(loc), yaw=yaw_e, pitch=0.0, hl=last['hl'], hr=last['hr'],
                           phase='legs', label=K[i + 1][0], v=0.0, phi=0.0, tau=0.0, t=last['t'] + (len(frames) - n_roll + 1) / FPS))
frames += [dict(frames[-1]) for _ in range(HOLD)]

# ---- 3. floor, cameras
xs = [f['loc'][0] for f in frames]; ys = [f['loc'][1] for f in frames]
TILE = 250.0
x0 = math.floor((min(xs) - 1500) / TILE) * TILE; x1 = math.ceil((max(xs) + 1500) / TILE) * TILE
y0 = math.floor((min(ys) - 1500) / TILE) * TILE; y1 = math.ceil((max(ys) + 1500) / TILE) * TILE
vs = []; fs = []; mi = []
nx = int((x1 - x0) / TILE); ny = int((y1 - y0) / TILE)
for i in range(nx):
    for j in range(ny):
        n = len(vs)
        vs += [(x0 + i * TILE, y0 + j * TILE, 0), (x0 + (i + 1) * TILE, y0 + j * TILE, 0), (x0 + (i + 1) * TILE, y0 + (j + 1) * TILE, 0), (x0 + i * TILE, y0 + (j + 1) * TILE, 0)]
        fs.append((n, n + 1, n + 2, n + 3)); mi.append((i + j) % 2)
me = bpy.data.meshes.new('ground'); me.from_pydata(vs, [], fs)
for nm, col in (('floor_a', (1.0, 0.99, 0.96, 1)), ('floor_b', (0.80, 0.82, 0.86, 1))):
    m = bpy.data.materials.new(nm); m.diffuse_color = col; me.materials.append(m)
for p_, k in zip(me.polygons, mi):
    p_.material_index = k
g = bpy.data.objects.new('ground', me); sc.collection.objects.link(g)

def cam(name, lens):
    cd = bpy.data.cameras.new(name); c = bpy.data.objects.new(name, cd); sc.collection.objects.link(c)
    cd.lens = lens; cd.clip_start = 10; cd.clip_end = 20000
    return c
cam_ext = cam('cam_ext', 58); cam_cut = cam('cam_cut', 46)

sc.frame_start = 1; sc.frame_end = len(frames); sc.render.fps = FPS
tgt = Vector(frames[0]['loc']); yaw_s = frames[0]['yaw']
meta = []
for f, fr in enumerate(frames, 1):
    ob.set_pose(fr['pose'])
    root.location = fr['loc']; root.rotation_euler = (0, fr['pitch'], fr['yaw'])
    hL.rotation_euler = (0, fr['hl'], 0); hR.rotation_euler = (0, fr['hr'], 0)
    for o in (root, hL, hR):
        o.keyframe_insert('rotation_euler', frame=f)
    root.keyframe_insert('location', frame=f)
    for nm in ob.LEGS:
        for o in (bpy.data.objects['yaw_' + nm], bpy.data.objects['lift_' + nm]):
            o.keyframe_insert('rotation_euler', frame=f)
    for n in ('swing_L', 'swing_R'):
        bpy.data.objects[n].keyframe_insert('rotation_euler', frame=f)
    p = Vector(fr['loc']); p.z = gt
    tgt += (p - tgt) * 0.18                       # outside camera trails the ball
    yaw_s += (fr['yaw'] - yaw_s) * 0.10           # cutaway camera follows the heading with a lag
    cam_ext.location = tgt + Vector((780, -980, 520))
    cam_ext.rotation_euler = (tgt + Vector((0, 0, -20)) - cam_ext.location).to_track_quat('-Z', 'Y').to_euler()
    side = Vector((math.sin(yaw_s), -math.cos(yaw_s), 0))          # the robot's right-hand side
    cam_cut.location = p + side * 900 + Vector((0, 0, 60))
    cam_cut.rotation_euler = (p + Vector((0, 0, -15)) - cam_cut.location).to_track_quat('-Z', 'Y').to_euler()
    for c in (cam_ext, cam_cut):
        c.keyframe_insert('location', frame=f); c.keyframe_insert('rotation_euler', frame=f)
    meta.append({k: fr[k] for k in ('phase', 'v', 'phi', 'tau', 't')} | {'label': fr.get('label', '')})
json.dump(dict(fps=FPS, n_roll=n_roll, frames=meta), open(os.path.join(HERE, 'frames_meta.json'), 'w'))

sc.camera = cam_ext
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True; sh.show_shadows = True; sh.show_object_outline = True
sc.display.render_aa = '5'
sc.world = sc.world or bpy.data.worlds.new('w'); sc.world.color = (0.93, 0.93, 0.92)
sc.render.resolution_x = 960; sc.render.resolution_y = 810
# one click in the outliner hides the right-hand shell for a cutaway view
col = bpy.data.collections.new('right_shell (hide for cutaway)'); sc.collection.children.link(col)
for n in CUT_HIDE:
    o = bpy.data.objects[n]; col.objects.link(o); sc.collection.objects.unlink(o)
mode = next((a.split('=')[1] for a in _argv if a.startswith('render=')), None)
if mode is None:
    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'vertle_anim.blend'))
print('FRAMES', len(frames), 'roll', n_roll, 'walk advance', round(bx, 1))
if mode:
    if mode == 'cut':
        sc.camera = cam_cut
        for n in CUT_HIDE:
            bpy.data.objects[n].hide_render = True
    sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = os.path.join(HERE, 'frames', mode + '_')
    bpy.ops.render.render(animation=True)
