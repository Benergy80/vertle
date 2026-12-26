"""Orbot Quadpod - parametric build (Blender 5.x, headless).
Units: millimetres. Body frame: X forward (roll direction), Y left (axle), Z up.
Run:  blender -b --factory-startup --python orbot_build.py -- [--out DIR]
"""
import bpy, bmesh, math, sys, os, json
from mathutils import Vector, Matrix

# ----------------------------------------------------------------- parameters
P = dict(
    R=125.0,            # sphere radius (petal / belly outer surface)
    T=2.4,              # shell wall
    R_TIRE=126.5,       # tyre crown radius (1.5 proud of the shell)
    TIRE_Y0=3.0, TIRE_Y1=29.0,
    FEND_Y0=31.5, FEND_Y1=34.0,   # fixed fender wall of each pod
    PETAL_Y0=35.0,      # petals start here (1 mm gap to fender)
    SEAM=1.5,           # gap between front and rear petal
    GAP=1.2,            # petal / belly gap
    # leg kinematics (front-left leg; others mirrored)
    XW=36.5, YW=59.5,   # yaw axis (vertical)
    ZH=-68.0,           # lift hinge height (hinge is at y=YW, parallel to X when yaw=0)
    LIFT_MAX=106.0, LIFT_STAND=103.0, LIFT_SWING=84.0, LIFT_SPREAD=79.0,
    YAW_MAX=48.0, YAW_HOME=30.0, YAW_STRIDE=18.0, YAW_TAB=200.0,
    # ST3215 servo (Waveshare / Feetech STS3215)
    S_L=45.2, S_W=24.7, S_H=35.0, S_AX=10.1,   # axis is S_AX from the near end
    HORN_R=12.5, HORN_T=3.0, HORN_GAP=2.0,
    YAW_Z0=12.0,       # underside of yaw servo body
    REV_PROF=[(0, 52.5), (20, 51.5), (30, 50.0), (40, 47.5), (50, 45.5), (60, 44.5), (70, 43.0), (80, 40.5), (95, 40.5), (105, 46.0), (120, 60.0), (135, 75.0)],   # petal/belly split: surface of revolution about the lift hinge
    # drive
    GEAR_M=1.5, RING_N=154, PIN_N=40, DRIVE_X=20.0,
)
P['HY'] = P['YW']
SEG = 96

# ----------------------------------------------------------------- helpers
COL = None
PARTS = {}     # name -> dict(obj, group, kind, mat)

def _link(name, bm):
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    COL.objects.link(ob)
    return ob

def box(name, lo, hi):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    lo, hi = Vector(lo), Vector(hi)
    s = hi - lo
    bmesh.ops.transform(bm, verts=bm.verts,
                        matrix=Matrix.Translation((lo + hi) / 2) @ Matrix.Diagonal((abs(s.x), abs(s.y), abs(s.z), 1)))
    return _link(name, bm)

def cyl(name, r, a, b, seg=48):
    a, b = Vector(a), Vector(b)
    d = b - a
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length)
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Translation((a + b) / 2) @ rot)
    return _link(name, bm)

def sphere(name, r, seg=SEG):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    # poles on the Y axis (the axle), so petal seams follow meridians
    bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Rotation(math.radians(90), 4, 'X'))
    return _link(name, bm)

def shell(name, r_out, r_in):
    a = sphere(name, r_out); b = sphere(name + '_i', r_in)
    return boolean(a, b, 'DIFFERENCE')

def convex(name, planes, size=700.0):
    """Convex solid = big cube clipped to the positive side of each (point, normal)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size)
    for co, no in planes:
        no = Vector(no).normalized()
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                                     plane_co=Vector(co), plane_no=no, clear_inner=True)
        edges = [g for g in res['geom_cut'] if isinstance(g, bmesh.types.BMEdge)]
        if edges:
            bmesh.ops.contextual_create(bm, geom=edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _link(name, bm)

def boolean(a, b, op, keep_b=False):
    m = a.modifiers.new('b', 'BOOLEAN')
    m.operation = op; m.object = b; m.solver = 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(a.evaluated_get(dg))
    a.modifiers.clear()
    old = a.data; a.data = me; bpy.data.meshes.remove(old)
    if not keep_b:
        bpy.data.objects.remove(b, do_unlink=True)
    return a

def union(name, objs):
    a = objs[0]
    for b in objs[1:]:
        boolean(a, b, 'UNION')
    a.name = name; a.data.name = name
    return a

def copy(ob, name):
    c = ob.copy(); c.data = ob.data.copy(); c.name = name; c.data.name = name
    COL.objects.link(c)
    return c

def mirrored(ob, name, sx=1, sy=1):
    c = copy(ob, name)
    for v in c.data.vertices:
        v.co.x *= sx; v.co.y *= sy
    if sx * sy < 0:
        bm = bmesh.new(); bm.from_mesh(c.data)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(c.data); bm.free()
    return c

def spin(name, prof, seg=SEG):
    """Revolve a closed (r, y) profile about the Y axis."""
    bm = bmesh.new()
    vs = [bm.verts.new((r, y, 0)) for r, y in prof]
    es = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 1, 0), angle=2 * math.pi, steps=seg, use_duplicate=False)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _link(name, bm)

def rev_solid(name, shrink=0.0):
    """Solid of revolution about the lift hinge line (parallel to X). Petal and belly meet on this
    surface, so the gap between them stays constant while the petal lifts."""
    h = hinge(); pr = P['REV_PROF']
    prof = [(-x, r - shrink) for x, r in reversed(pr[1:])] + [(x, r - shrink) for x, r in pr]
    prof = [(prof[0][0], 0.0)] + prof + [(prof[-1][0], 0.0)]
    bm = bmesh.new()
    vs = [bm.verts.new((x, h.y, h.z + r)) for x, r in prof]
    es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
    bmesh.ops.spin(bm, geom=vs + es, cent=h, axis=(1, 0, 0), angle=2 * math.pi, steps=SEG, use_duplicate=False)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _link(name, bm)

def plate_yz(name, pts, w, x0, x1, r_end=None):
    """Chain of straight links in the YZ plane (pts = [(y,z),...]), width w, between x0..x1."""
    objs = []
    for i in range(len(pts) - 1):
        (y0, z0), (y1, z1) = pts[i], pts[i + 1]
        L = math.hypot(y1 - y0, z1 - z0); ang = math.atan2(z1 - z0, y1 - y0)
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
        M = (Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Rotation(ang, 4, 'X')
             @ Matrix.Diagonal((abs(x1 - x0), L, w, 1)))
        bmesh.ops.transform(bm, verts=bm.verts, matrix=M)
        objs.append(_link(name + '_l%d' % i, bm))
    for i, (y, z) in enumerate(pts):
        objs.append(cyl(name + '_c%d' % i, (r_end if (r_end and i == 0) else w / 2), (x0, y, z), (x1, y, z), 32))
    return union(name, objs)

def arc_block(name, cx, cy, r0, r1, a0, a1, z0, z1):
    """Annular sector about a vertical axis (angles in degrees, a1-a0 < 180)."""
    ring = boolean(cyl(name, r1, (cx, cy, z0), (cx, cy, z1), 64), cyl(name + 'i', r0, (cx, cy, z0 - 1), (cx, cy, z1 + 1), 64), 'DIFFERENCE')
    a0, a1 = math.radians(a0), math.radians(a1)
    return boolean(ring, convex(name + 'w', [((cx, cy, 0), (-math.sin(a0), math.cos(a0), 0)), ((cx, cy, 0), (math.sin(a1), -math.cos(a1), 0))]), 'INTERSECT')

def hole(ob, p0, p1, r):
    return boolean(ob, cyl('h', r, p0, p1, 20), 'DIFFERENCE')

STANDOFFS = ((78, 5), (-78, 5), (48, 66), (-48, 66), (66, -46), (-66, -46))
FASTENERS = []   # (qty, spec, joint)

def reg(ob, group, kind='print', mat='pla'):
    PARTS[ob.name] = dict(obj=ob, group=group, kind=kind, mat=mat)
    return ob

def servo(name, c, axis, long, group, horn_group=None, idler=False):
    """ST3215. c = body centre ON the output axis; axis = unit vector toward output horn;
    long = unit vector toward the far end of the case."""
    axis, long, c = Vector(axis), Vector(long), Vector(c)
    side = axis.cross(long)
    h, w = P['S_H'] / 2, P['S_W'] / 2
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    L = P['S_L']
    M = Matrix((( axis.x, long.x, side.x, 0), (axis.y, long.y, side.y, 0), (axis.z, long.z, side.z, 0), (0, 0, 0, 1)))
    M = Matrix.Translation(c + long * (L / 2 - P['S_AX'])) @ M @ Matrix.Diagonal((P['S_H'], L, P['S_W'], 1))
    bmesh.ops.transform(bm, verts=bm.verts, matrix=M)
    body = reg(_link(name, bm), group, 'cots', 'servo')
    g, t = P['HORN_GAP'], P['HORN_T']
    horn = union(name + '_horn', [cyl(name + '_h', P['HORN_R'], c + axis * (h + g), c + axis * (h + g + t)),
                                  cyl(name + '_hub', 4.5, c + axis * (h + 0.3), c + axis * (h + g + 0.1), 24)])
    reg(horn, horn_group or group, 'cots', 'horn')
    if idler:
        ih = union(name + '_idler', [cyl(name + '_i', 10.0, c - axis * (h + g + 2.5), c - axis * (h + g)),
                                     cyl(name + '_ihub', 4.0, c - axis * (h + g + 0.1), c - axis * (h + 0.3), 24)])
        reg(ih, horn_group or group, 'cots', 'horn')
    return body

# ----------------------------------------------------------------- geometry
def hinge():
    return Vector((0, P['HY'], P['ZH']))

def petal_planes(extra=0.0):
    """PI_h: plane through the sphere centre and the hinge line. A petal lives above it."""
    h = hinge()
    n_h = Vector((0, -h.z, h.y)).normalized()
    return [(Vector((0, 0, 0)) - n_h * extra, n_h)]

def build_core():
    R = P['R']
    # --- tyres (left built, right mirrored). Outer face follows a sphere of R_TIRE.
    rt = P['R_TIRE']; y0, y1 = P['TIRE_Y0'], P['TIRE_Y1']
    m = P['GEAR_M']; rp = m * P['RING_N'] / 2; tip = rp - m
    prof = [(math.sqrt(rt * rt - y * y), y) for y in [y0 + (y1 - y0) * i / 8 for i in range(9)]]
    prof += [(tip, y1), (tip, 12.0), (117.15, 12.0), (117.15, 4.5), (113.0, 4.5), (113.0, y0)]
    tl = reg(spin('tire_L', prof), 'tire_L', 'print', 'tire')
    reg(mirrored(tl, 'tire_R', sy=-1), 'tire_R', 'print', 'tire')
    # --- spine plate with bearing ears and servo windows
    sp = cyl('spine', 106.0, (0, -2, 0), (0, 2, 0), 96)
    ears = []
    for a in (45, 135, 225, 315):
        cx, cz = 109 * math.cos(math.radians(a)), 109 * math.sin(math.radians(a))
        ears.append(cyl('ear%d' % a, 7.0, (cx, -2, cz), (cx, 2, cz), 24))
        for s in (1, -1):
            reg(cyl('bearing_%d_%s' % (a, 'L' if s > 0 else 'R'), 8.0, (cx, s * 5.5, cz), (cx, s * 10.5, cz), 32), 'body', 'cots', 'steel')
        reg(cyl('bearing_bolt_%d' % a, 2.5, (cx, -12.5, cz), (cx, 12.5, cz), 16), 'body', 'cots', 'steel')
    sp = union('spine', [sp] + ears)
    dx = P['DRIVE_X']; ra = rp - m * P['PIN_N'] / 2
    dz = -math.sqrt(ra * ra - dx * dx)
    for s in (1, -1):
        boolean(sp, box('w', (min(s * 8.5, s * 56.5), -5, dz - 13.5), (max(s * 8.5, s * 56.5), 5, dz + 13.5)), 'DIFFERENCE')
    boolean(sp, box('w', (-40, -5, 28), (40, 5, 60)), 'DIFFERENCE')        # wiring window
    # stand-offs to the pods
    for (sx_, sz_) in STANDOFFS:
        boolean(sp, cyl('so', 5.0, (sx_, -P['FEND_Y0'], sz_), (sx_, P['FEND_Y0'], sz_), 24), 'UNION')
    for (sx_, sz_) in STANDOFFS:
        hole(sp, (sx_, -40, sz_), (sx_, 40, sz_), 1.7)
    reg(sp, 'body', 'print', 'frame')
    FASTENERS.append((6, 'M3 x 75 socket screw + nyloc nut', 'through-bolts: pod L / spine stand-offs / pod R'))
    FASTENERS.append((4, 'M5 x 30 button screw + nyloc nut', 'tyre support bearings (625-2RS x8) on spine ears'))
    FASTENERS.append((8, 'M2 x 6 self-tapping', 'drive servos to spine windows (servo case bosses)'))
    # --- drive servos + pinions (left drives the +y tyre)
    for s, nm in ((1, 'L'), (-1, 'R')):
        c = Vector((s * dx, s * -10.0, dz))
        servo('drive_servo_' + nm, c, (0, s, 0), (s, 0, 0), 'body', horn_group='body')
        reg(cyl('pinion_' + nm, m * P['PIN_N'] / 2 - 0.2, (s * dx, s * 13, dz), (s * dx, s * 27, dz), 60), 'body', 'print', 'gear')
    # --- battery (3S LiPo 2200 mAh, 105x34x24) and controller board
    reg(box('battery', (-52.5, -17, -66), (52.5, 17, -42)), 'body', 'cots', 'battery')
    reg(box('controller', (-32.5, -15, 32), (32.5, 15, 42)), 'body', 'cots', 'pcb')
    reg(union('tray', [box('tray', (-56, -19, -69.5), (56, 19, -66.5)), box('shelf', (-36, -17, -41), (36, 17, -38.5)),
                       box('tw1', (-56, -19, -69.5), (-53.5, 19, -38.5)), box('tw2', (53.5, -19, -69.5), (56, 19, -38.5))]), 'body', 'print', 'frame')

def build_side_fixed():
    """Left pod: fender wall, belly skin, servo pylon. Mirrored to the right."""
    R, T = P['R'], P['T']
    f0, f1 = P['FEND_Y0'], P['FEND_Y1']
    fen = spin('fender', [(12.0, f0), (math.sqrt(R * R - f0 * f0), f0), (math.sqrt(R * R - f1 * f1), f1), (12.0, f1)])
    for s_ in (1, -1):     # windows for the spar elbows when the petals are closed
        boolean(fen, box('fw', (min(s_ * 7.8, s_ * 15.2), 0, -53), (max(s_ * 7.8, s_ * 15.2), 60, 9)), 'DIFFERENCE')
    cap = boolean(shell('belly', R, R - T), box('c', (-300, f1 - 0.01, -300), (300, 300, 300)), 'INTERSECT')
    cut = boolean(convex('wedge', petal_planes(extra=P['GAP'])), rev_solid('rv', P['GAP']), 'DIFFERENCE')
    boolean(cap, cut, 'DIFFERENCE')
    pod = union('pod_L', [fen, cap])
    # pylon holding the far ends of both yaw servos (top + bottom plates, back wall)
    z0 = P['YAW_Z0']; z1 = z0 + P['S_H']; yw = P['YW']; w = P['S_W'] / 2
    for (sx_, sz_) in STANDOFFS:
        hole(fen, (sx_, 20, sz_), (sx_, 40, sz_), 1.7)
    top = box('py_top', (-22, f1 - 0.5, z1 + 0.3), (22, yw + 17.5, z1 + 3.3))
    ta = P['YAW_TAB']; d_ = 7.9
    slot = arc_block('slot', P['XW'], yw, 18.2, 25.8, ta - P['YAW_MAX'] - d_, ta + d_, z1 - 1, z1 + 5)
    boolean(top, mirrored(slot, 'slot_r', sx=-1), 'DIFFERENCE'); boolean(top, slot, 'DIFFERENCE')
    for s_ in (1, -1):
        for e_ in (1, -1):
            hole(top, (s_ * (P['XW'] - 29), yw + e_ * 10.25, z1 - 1), (s_ * (P['XW'] - 29), yw + e_ * 10.25, z1 + 5), 1.2)
    FASTENERS.append((8, 'M2 x 8 self-tapping', 'pylon top plates to yaw-servo case bosses'))
    py = [top,
          box('py_bot', (-8.5, f1 - 0.5, z0 - 3.3), (8.5, yw + w + 0.5, z0 - 0.3)),
          box('py_back', (-22, f1 - 0.5, z0 - 0.3), (22, yw - w - 0.3, z1 + 3.3))]
    pod = union('pod_L', [pod] + py)
    reg(pod, 'body', 'print', 'pod')
    reg(mirrored(pod, 'pod_R', sy=-1), 'body', 'print', 'pod')

def build_leg():
    """Front-left leg at the closed pose. Returns nothing; registers parts in groups
    'yawfix_FL' (fixed to body), 'yaw_FL', 'lift_FL'."""
    R, T = P['R'], P['T']
    xw, yw, zh = P['XW'], P['YW'], P['ZH']
    z0 = P['YAW_Z0']; zc = z0 + P['S_H'] / 2; z1 = z0 + P['S_H']
    hg, ht = P['HORN_GAP'], P['HORN_T']
    # yaw servo: fixed, axis vertical, case pointing toward the pod centre
    servo('yaw_servo_FL', (xw, yw, zc), (0, 0, 1), (-1, 0, 0), 'fix_FL', horn_group='yaw_FL', idler=True)
    # lift servo: rides on the yoke, axis along X, output toward the seam (-x), case pointing up
    servo('lift_servo_FL', (xw, yw, zh), (-1, 0, 0), (0, 0, 1), 'yaw_FL', horn_group='lift_FL')
    # yoke
    zt = z1 + hg + ht; zb = z0 - hg - 2.5
    ltop = zh + P['S_L'] - P['S_AX']
    ta = P['YAW_TAB']
    yk = [box('yk_top', (xw - 14, yw - 14, zt), (xw + 14, yw + 20, zt + 3)),
          arc_block('yk_arm', xw, yw, 8.0, 25.0, ta - 7.5, ta + 7.5, zt, zt + 3),
          arc_block('yk_tab', xw, yw, 19.0, 25.0, ta - 7.5, ta + 7.5, z1 + 0.5, zt + 0.1),     # rides in the pylon slot = yaw hard stops
          box('yk_web', (xw - 9, yw + 17, zb - 3), (xw + 9, yw + 20, zt + 3)),
          box('yk_bot', (xw - 4, yw - 6, zb - 3), (xw + 20.3, yw + 20, zb)),
          cyl('yk_piv', 12.0, (xw, yw, zb - 3), (xw, yw, zb)),
          box('yk_cheek', (xw + 17.8, yw - 6, ltop - 14), (xw + 20.3, yw + 9, zb)),
          box('yk_ears', (xw + 17.8, yw - 12.5, zh + 23), (xw + 20.3, yw + 12.5, zh + 35)),      # over the servo's M2 bosses
          box('yk_saddle', (xw - 12, yw - 6, ltop + 0.4), (xw + 20.3, yw + 9, ltop + 3.4)),
          box('yk_drop', (xw - 4, yw + 12.6, ltop + 0.4), (xw + 4, yw + 20, zb))]
    # lift OPEN hard stop: a bar the spar neck lands on at LIFT_MAX (works at every yaw angle)
    S1c = None
    # petal
    planes = petal_planes() + [((0, P['PETAL_Y0'], 0), (0, 1, 0)), ((P['SEAM'] / 2, 0, 0), (1, 0, 0))]
    pet = boolean(shell('petal_FL', R, R - T), convex('pr', planes), 'INTERSECT')
    rib = boolean(shell('rib', R - T + 0.2, R - T - 4), convex('pr', planes + [((P['SEAM'] / 2 + 5, 0, 0), (-1, 0, 0))]), 'INTERSECT')
    pet = union('petal_FL', [pet, rib])
    boolean(pet, rev_solid('rv'), 'DIFFERENCE')
    reg(pet, 'lift_FL', 'print', 'shell')
    # spar: designed in the STANDING pose (so it leaves the body through the opening the petal
    # vacates), then rotated back to the closed pose.  hub -> neck -> elbow S1 -> S2 -> flange.
    xs1 = xw - P['S_H'] / 2 - hg - ht; xs0 = xs1 - 5.0
    hy, hz = yw, zh
    def closed(pt):
        a_ = math.radians(P['LIFT_STAND']); dy, dz = pt[0] - hy, pt[1] - hz
        return (hy + dy * math.cos(a_) - dz * math.sin(a_), hz + dy * math.sin(a_) + dz * math.cos(a_))
    S1 = closed((113.0, -30.0))
    S2 = closed((120.0, -86.0))
    ri = R - T - 2.5
    S3 = (ri * math.cos(math.radians(2)), ri * math.sin(math.radians(2)))
    sp = [plate_yz('sp_a', [(hy, hz), S1, S2, S3], 8.0, xs0, xs1, r_end=13.0)]
    th_n = math.degrees(math.atan2(S1[1] - hz, S1[0] - hy)); rb = 20.0
    a_bar = math.radians(th_n - (P['LIFT_MAX'] + 1.0) - math.degrees(math.asin((4.0 + 3.6 + 0.15) / rb)))
    by, bz = hy + rb * math.cos(a_bar), hz + rb * math.sin(a_bar)
    yk += [box('yk_stopbar', (xs0, by - 2.5, bz - 2.5), (xw, by + 2.5, bz + 2.5)),
           plate_yz('yk_stoparm', [(yw + 16.3, ltop + 4.0), (by, bz)], 6.0, xw - 4, xw)]
    yoke = union('yoke_FL', yk)
    for k_ in range(4):
        ang = math.radians(45 + 90 * k_)
        hole(yoke, (xw + 7 * math.cos(ang), yw + 7 * math.sin(ang), zt - 1), (xw + 7 * math.cos(ang), yw + 7 * math.sin(ang), zt + 4), 1.6)
    hole(yoke, (xw, yw, zt - 1), (xw, yw, zt + 4), 3.2)
    for e_ in (1, -1):
        hole(yoke, (xw + 17, yw + e_ * 10.25, zh + 29), (xw + 21, yw + e_ * 10.25, zh + 29), 1.2)
    reg(yoke, 'yaw_FL', 'print', 'frame')
    fl = boolean(shell('fl', R - T - 0.05, R - T - 5), convex('fr', [((3.0, 0, 0), (1, 0, 0)), ((20.0, 0, 0), (-1, 0, 0)),
                 ((0, 0, 0), (0, math.sin(math.radians(11)), math.cos(math.radians(11)))),      # above -11 deg
                 ((0, 0, 0), (0, math.sin(math.radians(15)), -math.cos(math.radians(15)))),     # below +15 deg
                 ((0, 60, 0), (0, 1, 0))]), 'INTERSECT')
    spar = union('spar_FL', sp + [fl])
    for k_ in range(4):
        ang = math.radians(45 + 90 * k_)
        hole(spar, (xs0 - 1, hy + 7 * math.cos(ang), hz + 7 * math.sin(ang)), (xs1 + 1, hy + 7 * math.cos(ang), hz + 7 * math.sin(ang)), 1.6)
    hole(spar, (xs0 - 1, hy, hz), (xs1 + 1, hy, hz), 3.2)
    for deg in (-7, 3, 11):       # flange-to-petal screws, radial
        xm = 11.5; rr = math.sqrt(1 - (xm / R) ** 2)
        d_ = Vector((xm / R, rr * math.cos(math.radians(deg)), rr * math.sin(math.radians(deg))))
        hole(spar, d_ * (R - 9), d_ * (R + 2), 1.7); hole(pet, d_ * (R - 9), d_ * (R + 2), 1.7)
    reg(spar, 'lift_FL', 'print', 'frame')
    FASTENERS.append((12, 'M3 x 10 countersunk + M3 hex nut (captive in flange)', 'petal shell to spar flange, 3 per leg'))
    FASTENERS.append((16, 'M3 x 6 button (horn kit)', 'spar hub to lift-servo horn, 4 per leg'))
    FASTENERS.append((16, 'M3 x 6 button (horn kit)', 'yoke top plate to yaw-servo horn, 4 per leg'))
    FASTENERS.append((8, 'M2 x 8 self-tapping', 'yoke cheek ears to lift-servo case bosses, 2 per leg'))

LEGS = {'FL': (1, 1), 'FR': (1, -1), 'RL': (-1, 1), 'RR': (-1, -1)}

def mirror_legs():
    for nm, (sx, sy) in LEGS.items():
        if nm == 'FL':
            continue
        for pn, d in list(PARTS.items()):
            if pn.endswith('_FL') or '_FL_' in pn:
                c = mirrored(d['obj'], pn.replace('FL', nm), sx, sy)
                PARTS[c.name] = dict(obj=c, group=d['group'].replace('FL', nm), kind=d['kind'], mat=d['mat'])

MATS = dict(pod=(0.36, 0.34, 0.19, 1), shell=(0.42, 0.40, 0.22, 1), frame=(0.55, 0.57, 0.60, 1), servo=(0.05, 0.05, 0.06, 1), horn=(0.75, 0.75, 0.78, 1),
            tire=(0.10, 0.10, 0.11, 1), gear=(0.85, 0.55, 0.15, 1), steel=(0.7, 0.7, 0.72, 1), battery=(0.15, 0.25, 0.6, 1),
            pcb=(0.05, 0.35, 0.15, 1), pla=(0.6, 0.6, 0.6, 1))

def rig():
    """Empties: yaw_<leg> at the yaw axis, lift_<leg> at the hinge; parent parts by group."""
    def mat(n):
        m = bpy.data.materials.get(n)
        if not m:
            m = bpy.data.materials.new(n); m.diffuse_color = MATS[n]
            m.use_nodes = True
            b = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
            b.inputs['Base Color'].default_value = MATS[n]; b.inputs['Roughness'].default_value = 0.6
        return m
    root = bpy.data.objects.new('orbot', None); COL.objects.link(root)
    E = {'body': root}
    for g in ('tire_L', 'tire_R'):
        e = bpy.data.objects.new(g, None); COL.objects.link(e); e.parent = root; E[g] = e
    for nm, (sx, sy) in LEGS.items():
        y = bpy.data.objects.new('yaw_' + nm, None); COL.objects.link(y)
        y.location = (sx * P['XW'], sy * P['YW'], 0); y.parent = root; y.empty_display_size = 20
        l = bpy.data.objects.new('lift_' + nm, None); COL.objects.link(l)
        l.parent = y; l.location = (0, 0, P['ZH']); l.empty_display_size = 20
        E['yaw_' + nm] = y; E['lift_' + nm] = l; E['fix_' + nm] = root
    bpy.context.view_layer.update()
    for pn, d in PARTS.items():
        ob = d['obj']; par = E[d['group']]
        ob.parent = par; ob.matrix_parent_inverse = par.matrix_world.inverted()
        ob.data.materials.clear(); ob.data.materials.append(mat(d['mat']))
        ob['group'] = d['group']; ob['kind'] = d['kind']
    return E

def set_pose(pose):
    """pose = {leg: (yaw_deg, lift_deg)}. yaw>0 swings the foot away from the seam; lift>0 opens the petal."""
    for nm, (sx, sy) in LEGS.items():
        yaw, lift = pose.get(nm, (0, 0))
        bpy.data.objects['yaw_' + nm].rotation_euler = (0, 0, math.radians(-sx * sy * yaw))
        bpy.data.objects['lift_' + nm].rotation_euler = (math.radians(-sy * lift), 0, 0)
    bpy.context.view_layer.update()

def build():
    global COL
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    COL = bpy.context.scene.collection
    bpy.context.scene.unit_settings.scale_length = 0.001
    bpy.context.scene.unit_settings.length_unit = 'MILLIMETERS'
    build_core(); build_side_fixed(); build_leg(); mirror_legs()
    return rig()

if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    out = argv[argv.index('--out') + 1] if '--out' in argv else os.path.dirname(os.path.abspath(__file__))
    build()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'orbot.blend'))
    print('PARTS', len(PARTS))
