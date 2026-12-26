"""Keyframe the verified sequence, save orbot_anim.blend, render frames.  blender -b orbot.blend --python orbot_anim.py -- [render]"""
import bpy, sys, os, math
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
sys.argv = sys.argv[:1] + ['--', 'none']
import orbot_build as ob, orbot_sim as sim
P = ob.P; HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = 6; ROLL = 45; HOLD = 10
sc = bpy.context.scene
root = bpy.data.objects['orbot']
W = sim.World(); K = sim.timeline(); gt = P['R_TIRE']
frames = []            # (pose, root_x, root_z, tire_angle)
x0 = -320.0
for i in range(ROLL):
    t = i / (ROLL - 1); e = t * t * (3 - 2 * t)
    frames.append(({k: (0, 0) for k in ob.LEGS}, x0 * (1 - e), gt, -(x0 * (1 - e)) / gt))
frames += [frames[-1]] * HOLD
bx = 0.0; prev = None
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
        frames.append((pose, bx, -ground, 0.0))
frames += [frames[-1]] * HOLD
sc.frame_start = 1; sc.frame_end = len(frames); sc.render.fps = 20
for f, (pose, rx, rz, ta) in enumerate(frames, 1):
    ob.set_pose(pose)
    root.location = (rx, 0, rz); root.keyframe_insert('location', frame=f)
    for nm in ob.LEGS:
        for o in (bpy.data.objects['yaw_' + nm], bpy.data.objects['lift_' + nm]):
            o.keyframe_insert('rotation_euler', frame=f)
    for t in ('tire_L', 'tire_R'):
        o = bpy.data.objects[t]; o.rotation_euler = (0, ta, 0); o.keyframe_insert('rotation_euler', frame=f)
# ground, camera, look
me = bpy.data.meshes.new('ground'); me.from_pydata([(-900, -700, 0), (700, -700, 0), (700, 700, 0), (-900, 700, 0)], [], [(0, 1, 2, 3)])
g = bpy.data.objects.new('ground', me); sc.collection.objects.link(g)
m = bpy.data.materials.new('floor'); m.diffuse_color = (0.86, 0.85, 0.82, 1); me.materials.append(m)
cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam)
cam.location = (560, -820, 470); cd.lens = 42; cd.clip_end = 6000
cam.rotation_euler = (Vector((-40, 0, 90)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.camera = cam
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True; sh.show_shadows = True; sh.show_object_outline = True
sc.display.render_aa = '8'
sc.world = sc.world or bpy.data.worlds.new('w'); sc.world.color = (0.93, 0.93, 0.92)
sc.render.resolution_x = 1280; sc.render.resolution_y = 800
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'orbot_anim.blend'))
print('FRAMES', len(frames), 'advance', round(bx, 1))
if 'render' in _argv:
    sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = os.path.join(HERE, 'frames', 'f_')
    bpy.ops.render.render(animation=True)
