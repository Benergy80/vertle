"""Render progress images.  blender -b orbot.blend --python orbot_render.py -- name pose view [hide=a,b] [size]
pose: closed | bloom | spread | stand | 'FL:yaw:lift,...'   view: iso | side | front | top | under
"""
import bpy, sys, os, math
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orbot_build as ob
P = ob.P

POSES = {
    'closed': {k: (0, 0) for k in ob.LEGS},
    'bloom': {k: (0, P['LIFT_SPREAD']) for k in ob.LEGS},
    'spread': {k: (P['YAW_HOME'], P['LIFT_SPREAD']) for k in ob.LEGS},
    'stand': {k: (P['YAW_HOME'], P['LIFT_STAND']) for k in ob.LEGS},
}
VIEWS = {'iso': (1, -1.25, 0.7), 'side': (0, -1, 0.05), 'front': (1, 0, 0.05), 'top': (0, -0.02, 1), 'under': (0.8, -1, -0.6),
         'left': (0.0, 1, 0.12), 'iso2': (-1, 1.2, 0.55)}

def parse_pose(s):
    if s in POSES:
        return POSES[s]
    d = {}
    for t in s.split(','):
        k, y, l = t.split(':'); d[k] = (float(y), float(l))
    return d

def render(name, pose, view='iso', hide=(), size=900, out=None, ground=None, dist=None):
    sc = bpy.context.scene
    ob.set_pose(pose)
    for o in sc.objects:
        if o.type == 'MESH':
            h = any(o.name.startswith(x) for x in hide)
            o.hide_render = h
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True; sh.show_shadows = True
    sh.show_object_outline = True
    sc.display.render_aa = '8'
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new('w')
    sc.world.color = (0.93, 0.93, 0.92)
    cam = bpy.data.objects.get('cam')
    if not cam:
        cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'; cam.data.clip_start = 1; cam.data.clip_end = 5000
    pts = []
    for o in sc.objects:
        if o.type == 'MESH' and not o.hide_render and o.name != 'ground':
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (lo + hi) / 2
    d = Vector(VIEWS[view]).normalized()
    cam.location = c + d * 1500
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    cam.data.ortho_scale = dist or (hi - lo).length * 1.02
    sc.camera = cam
    g = bpy.data.objects.get('ground')
    if ground is not None:
        if not g:
            me = bpy.data.meshes.new('ground'); me.from_pydata([(-600, -600, 0), (600, -600, 0), (600, 600, 0), (-600, 600, 0)], [], [(0, 1, 2, 3)])
            g = bpy.data.objects.new('ground', me); sc.collection.objects.link(g)
        g.location.z = ground; g.hide_render = False
    elif g:
        g.hide_render = True
    out = out or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'progress')
    os.makedirs(out, exist_ok=True)
    sc.render.filepath = os.path.join(out, name + '.png')
    bpy.ops.render.render(write_still=True)
    return sc.render.filepath

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:]
    hide = (); size = 900
    for t in a[3:]:
        if t.startswith('hide='):
            hide = tuple(t[5:].split(','))
        elif t.isdigit():
            size = int(t)
    print(render(a[0], parse_pose(a[1]), a[2], hide, size))
