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
    # head: half on each side, swings round the front on a micro servo and closes on the centre plane
    HEAD_P=(86.0, 47.0), HEAD_SWING=210.0, HEAD_C=(136.0, 75.0), HEAD_S=(30.0, 26.0, 17.0),
    GEAR_M=1.5, RING_N=154, PIN_N=40, DRIVE_X=20.0,
    BEAR_A=(45, 135, 232, 308),   # tyre support bearings. Uneven on purpose: the ring's bayonet lip only lets go at one angle per turn
    TRACK=32.0,         # distance between the two tyre crowns (contact lines)
    KEEL_T=9.0,         # steel keel thickness each side of the spine (3 x 3 mm plates)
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

def bbox(name, lo, hi, w=2.0):
    """Box with softened edges (body panels)."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    lo, hi = Vector(lo), Vector(hi); s_ = hi - lo
    bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Translation((lo + hi) / 2) @ Matrix.Diagonal((abs(s_.x), abs(s_.y), abs(s_.z), 1)))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=w, segments=2, affect='EDGES')
    return _link(name, bm)

def prism_yz(name, pts, x0, x1, ch=0.0, inset=None):
    """Polygon (y, z) extruded from x0 to x1; the x1 face gets a chamfer of ch (a body-panel edge)."""
    bm = bmesh.new()
    cy = sum(p[0] for p in pts) / len(pts); cz_ = sum(p[1] for p in pts) / len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area < 0: pts = pts[::-1]
    lo = [bm.verts.new((x0, y, z)) for y, z in pts]
    k = 1.0 if not ch else None
    def shrink(p):
        d = math.hypot(p[0] - cy, p[1] - cz_); f = max(0.0, (d - ch) / d) if d > 1e-6 else 1.0
        return (cy + (p[0] - cy) * f, cz_ + (p[1] - cz_) * f)
    mid = [bm.verts.new((x1 - ch if x1 > x0 else x1 + ch, y, z)) for y, z in pts]
    hi = [bm.verts.new((x1, *shrink(p))) for p in pts] if ch else mid
    n = len(pts)
    bm.faces.new(lo[::-1] if x1 > x0 else lo)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], mid[j], mid[i]) if x1 > x0 else (lo[j], lo[i], mid[i], mid[j]))
        if ch:
            bm.faces.new((mid[i], mid[j], hi[j], hi[i]) if x1 > x0 else (mid[j], mid[i], hi[i], hi[j]))
    bm.faces.new(hi if x1 > x0 else hi[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _link(name, bm)

def dome_plate(name, ctrl, centre, x0, h, h2=0.0, edge=1.1, s2=0.58, rings=12, per=10, sgn=1):
    """A crowned body panel. ctrl: control points (y, z) of a smooth closed outline (Catmull-Rom); the panel sits on
    the plane x = x0 and rises to x0 + sgn*(edge + h) in a soft crown, with a second, smaller crown of h2 inside
    s2 of the way out: where the two meet is the panel's character line."""
    n = len(ctrl); out = []
    for i in range(n):
        p0, p1, p2, p3 = ctrl[(i - 1) % n], ctrl[i], ctrl[(i + 1) % n], ctrl[(i + 2) % n]
        for k in range(per):
            t = k / per
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in (0, 1)))
    m = len(out); bm = bmesh.new()
    base = [bm.verts.new((x0, y, z)) for y, z in out]
    cb = bm.verts.new((x0, centre[0], centre[1]))
    def height(sr):
        hh = edge + h * (1 - sr ** 2.6)
        if sr < s2: hh += h2 * (1 - (sr / s2) ** 2) ** 1.5
        return hh
    ringv = []
    for r_ in range(rings, 0, -1):
        sr = r_ / rings
        ringv.append([bm.verts.new((x0 + sgn * height(sr), centre[0] + (y - centre[0]) * sr, centre[1] + (z - centre[1]) * sr)) for y, z in out])
    top = bm.verts.new((x0 + sgn * height(0.0), centre[0], centre[1]))
    for i in range(m):
        j = (i + 1) % m
        bm.faces.new((cb, base[j], base[i]))
        bm.faces.new((base[i], base[j], ringv[0][j], ringv[0][i]))
        for r_ in range(len(ringv) - 1):
            bm.faces.new((ringv[r_][i], ringv[r_][j], ringv[r_ + 1][j], ringv[r_ + 1][i]))
        bm.faces.new((ringv[-1][i], ringv[-1][j], top))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _link(name, bm)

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

def boolean(a, b, op, keep_b=False, solver='EXACT'):
    m = a.modifiers.new('b', 'BOOLEAN')
    m.operation = op; m.object = b; m.solver = solver
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(a.evaluated_get(dg))
    a.modifiers.clear()
    old = a.data; a.data = me; bpy.data.meshes.remove(old)
    if not keep_b:
        bpy.data.objects.remove(b, do_unlink=True)
    return a

def union(name, objs, solver='EXACT'):
    a = objs[0]
    for b in objs[1:]:
        boolean(a, b, 'UNION', solver=solver)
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

def involute_half(N, m, r, backlash=0.0, pa=20.0):
    """Half angle of an external involute tooth of an N-tooth gear at radius r."""
    rp = m * N / 2; rb = rp * math.cos(math.radians(pa)); inv = lambda x: math.tan(x) - x
    r = max(r, rb)
    return math.pi / (2 * N) + inv(math.radians(pa)) - inv(math.acos(rb / r)) - backlash / (2 * rp)

def prism_xz(bm, pts, y0, y1):
    """Closed prism from an x-z outline (list of (x, z)), between y0 and y1, added to bm."""
    a = [bm.verts.new((x, y0, z)) for x, z in pts]; b = [bm.verts.new((x, y1, z)) for x, z in pts]; n = len(pts)
    bm.faces.new(a); bm.faces.new(b[::-1])
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((a[i], b[i], b[j], a[j]))

def spur_gear(name, N, m, c, y0, y1, phase, backlash=0.08):
    """External involute spur gear about a y axis through c = (x, z); a tooth points at angle phase."""
    rp = m * N / 2; tip = rp + m; root = rp - 1.25 * m; pts = []
    rs = [root + (tip - root) * i / 7 for i in range(8)]
    for k in range(N):
        a = phase + 2 * math.pi * k / N
        for r in rs: pts.append((c[0] + r * math.cos(a - involute_half(N, m, r, backlash)), c[1] + r * math.sin(a - involute_half(N, m, r, backlash))))
        for r in rs[::-1]: pts.append((c[0] + r * math.cos(a + involute_half(N, m, r, backlash)), c[1] + r * math.sin(a + involute_half(N, m, r, backlash))))
    bm = bmesh.new(); prism_xz(bm, pts, min(y0, y1), max(y0, y1))
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _link(name, bm)

def ring_spaces(name, N, m, y0, y1, phase, backlash=0.10):
    """Cutter for an internal gear: one prism per tooth space (the shape of the mating external tooth, a little fat)."""
    rp = m * N / 2; r0 = rp - m - 0.15; r1 = rp + 1.25 * m; bm = bmesh.new()
    rs = [r0 + (r1 - r0) * i / 4 for i in range(5)]
    for k in range(N):
        a = phase + 2 * math.pi * k / N
        pts = [(r * math.cos(a - involute_half(N, m, r, -backlash)), r * math.sin(a - involute_half(N, m, r, -backlash))) for r in rs]
        pts += [(r * math.cos(a + involute_half(N, m, r, -backlash)), r * math.sin(a + involute_half(N, m, r, -backlash))) for r in rs[::-1]]
        prism_xz(bm, pts, y0, y1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _link(name, bm)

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
    yc = P['TRACK'] / 2; kc = 0.7 / (y1 - yc) ** 2       # crowned tread: touches the floor at y = TRACK/2
    rc = lambda y: rt - kc * (y - yc) ** 2
    TB, TG, lip = 1.0, 1.35, 2.0                           # tread band thickness, groove depth, retaining lip each side
    ya, yb = y0 + lip, y1 - lip
    ys = [ya + (yb - ya) * i / 8 for i in range(9)]
    prof = [(rc(y0), y0), (rc(ya), ya)] + [(rc(y) - TB, y) for y in ys] + [(rc(yb), yb), (rc(y1), y1)]
    prof += [(tip, y1), (tip, 12.0), (117.15, 12.0), (117.15, 4.5), (113.0, 4.5), (113.0, y0)]
    tl = reg(spin('tire_L', prof), 'half_L', 'print', 'tire')
    dx = P['DRIVE_X']; ra = rp - m * P['PIN_N'] / 2; dz = -math.sqrt(ra * ra - dx * dx)
    mesh_a = math.atan2(dz, dx)                             # where the left pinion meets the ring
    boolean(tl, ring_spaces('teeth', P['RING_N'], m, 11.9, y1 + 0.2, mesh_a), 'DIFFERENCE')      # 154 internal teeth, module 1.5
    for a in P['BEAR_A']:                                   # bayonet: four gaps in the inner lip, one per bearing
        cx, cz = 109 * math.cos(math.radians(a)), 109 * math.sin(math.radians(a))
        boolean(tl, cyl('notch', 10.3, (cx, 2.5, cz), (cx, 4.52, cz), 32), 'DIFFERENCE')
    reg(mirrored(tl, 'tire_R', sy=-1), 'half_R', 'print', 'tire')
    # --- tread band (TPU): angled slots through a 1 mm band, so the black ring shows in the grooves and you can see which half turns which way.
    # Rib tops stay on the crown radius; the right band is the mirror image, so the pair reads as a chevron.
    NS, nu, nv = 20, 960, 16
    bm = bmesh.new(); grid = []
    for i in range(nu):
        a0_ = 2 * math.pi * i / nu; row = []
        for j in range(nv + 1):
            y = ya + (yb - ya) * j / nv
            a_ = a0_ + (y - yc) / rt                        # the mesh is sheared 45 degrees, so slot edges run along mesh lines and stay clean
            ph = NS * a0_
            g = min(1.0, max(0.0, (math.cos(ph) - 0.05) / 0.25))
            g = g * g * (3 - 2 * g)
            g *= min(1.0, max(0.0, (min(y - ya, yb - y) - 1.6) / 0.8))     # grooves stop short of the edges: the band stays one piece
            ro = rc(y) - TG * g
            ri = min(rc(y) - TB - 0.02, ro - 0.4)          # in a slot both faces drop below the ring's surface, so the black ring shows
            row.append((bm.verts.new((ro * math.cos(a_), y, ro * math.sin(a_))), bm.verts.new((ri * math.cos(a_), y, ri * math.sin(a_)))))
        grid.append(row)
    for i in range(nu):
        r0, r1 = grid[i], grid[(i + 1) % nu]
        for j in range(nv):
            bm.faces.new((r0[j][0], r0[j + 1][0], r1[j + 1][0], r1[j][0]))
            bm.faces.new((r0[j][1], r1[j][1], r1[j + 1][1], r0[j + 1][1]))
        bm.faces.new((r0[0][0], r1[0][0], r1[0][1], r0[0][1]))
        bm.faces.new((r0[nv][0], r0[nv][1], r1[nv][1], r1[nv][0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    tr = reg(_link('tread_L', bm), 'half_L', 'print', 'tread')
    reg(mirrored(tr, 'tread_R', sy=-1), 'half_R', 'print', 'tread')
    # --- spine plate with bearing ears and servo windows
    sp = cyl('spine', 106.0, (0, -2, 0), (0, 2, 0), 96)
    ears = []
    for a in P['BEAR_A']:
        cx, cz = 109 * math.cos(math.radians(a)), 109 * math.sin(math.radians(a))
        ears.append(cyl('ear%d' % a, 7.0, (cx, -2, cz), (cx, 2, cz), 24))
        for s in (1, -1):
            reg(cyl('bearing_%d_%s' % (a, 'L' if s > 0 else 'R'), 8.0, (cx, s * 5.5, cz), (cx, s * 10.5, cz), 32), 'body', 'cots', 'steel')
        reg(cyl('bearing_bolt_%d' % a, 2.5, (cx, -12.5, cz), (cx, 12.5, cz), 16), 'body', 'cots', 'steel')
    sp = union('spine', [sp] + ears)
    for s in (1, -1):
        boolean(sp, box('w', (min(s * 8.5, s * 56.5), -5, dz - 13.5), (max(s * 8.5, s * 56.5), 5, dz + 13.5)), 'DIFFERENCE')
    boolean(sp, box('w', (-40, -5, 28), (40, 5, 60)), 'DIFFERENCE')        # wiring window
    kt = P['KEEL_T']; kz = dz - P['S_W'] / 2 - 1.8          # keel top: just under the drive servos and horns
    for kx in (-40, 0, 40):
        hole(sp, (kx, -5, -102 if kx else -82), (kx, 5, -102 if kx else -82), 2.2)
    for a in (90, 210, 330):                                # axle hub screws
        hole(sp, (9.5 * math.cos(math.radians(a)), -5, 9.5 * math.sin(math.radians(a))), (9.5 * math.cos(math.radians(a)), 5, 9.5 * math.sin(math.radians(a))), 1.7)
    boolean(sp, box('swn', (-4.6, -3, 103.4), (4.6, 3, 107)), 'DIFFERENCE')     # seat for the power slide switch, top of the rim
    reg(sp, 'body', 'print', 'frame')
    # --- axle hubs: carry the slip rings on the axle line; one each side, clamped through the spine by three shared screws
    for s, nm in ((1, 'L'), (-1, 'R')):
        ya, yb = sorted((s * 2.05, s * 21.0))
        hb = cyl('axle_hub_' + nm, 12.5, (0, ya, 0), (0, yb, 0), 48)
        boolean(hb, cyl('bore', 6.4, (0, ya - 1, 0), (0, yb + 1, 0), 32), 'DIFFERENCE')
        wa, wb = sorted((s * 2.0, s * 9.0))
        boolean(hb, box('wslot', (0, wa - 0.1, -2.6), (14, wb, 2.6)), 'DIFFERENCE')          # the ring's fixed leads leave here, along the spine
        for a in (90, 210, 330):
            hole(hb, (9.5 * math.cos(math.radians(a)), ya - 1, 9.5 * math.sin(math.radians(a))), (9.5 * math.cos(math.radians(a)), yb + 1, 9.5 * math.sin(math.radians(a))), 1.7)
        hole(hb, (0, s * 16.0, 5), (0, s * 16.0, 14), 1.3)                                    # M3 set screw onto the slip ring body
        reg(hb, 'body', 'print', 'frame')
    FASTENERS.append((3, 'M3 x 45 socket screw + nyloc nut', 'both axle hubs clamped through the spine'))
    FASTENERS.append((2, 'M3 x 6 set screw (cuts its own thread)', 'slip ring body held in its axle hub'))
    # --- power: protection board, electronic switch, slide switch with a printed finger tab that stands in the gap between the tyres
    reg(box('bms', (45.0, 2.1, 4.0), (95.0, 5.6, 20.0)), 'body', 'cots', 'pcb')
    reg(box('powerboard', (-95.0, 2.1, 4.0), (-72.0, 6.1, 19.0)), 'body', 'cots', 'pcb')
    reg(box('switch', (-4.3, -1.85, 103.6), (4.3, 1.85, 108.5)), 'body', 'cots', 'pcb')
    reg(union('switch_tab', [box('st1', (-2.0, -1.4, 108.6), (2.0, 1.4, 124.0)), box('st2', (-3.2, -1.4, 108.6), (3.2, 1.4, 111.0))]), 'body', 'print', 'pla')
    FASTENERS.append((4, 'M2.5 x 6 screw + nut', 'battery protection board and electronic switch to the spine'))
    FASTENERS.append((3, 'M4 x 30 socket screw + nyloc nut', 'steel keel plates clamped through the spine'))
    FASTENERS.append((2, 'capsule slip ring 12.5 mm, 6 wire', 'power + servo bus from the core to each rolling half, on the axle line'))
    FASTENERS.append((4, 'M5 x 30 button screw + nyloc nut', 'tyre support bearings (625-2RS x8) on spine ears'))
    FASTENERS.append((8, 'M2 x 6 self-tapping', 'drive servos to spine windows (servo case bosses)'))
    # --- drive servos + pinions (left drives the +y tyre)
    for s, nm in ((1, 'L'), (-1, 'R')):
        c = Vector((s * dx, s * -10.0, dz))
        servo('drive_servo_' + nm, c, (0, s, 0), (s, 0, 0), 'body', horn_group='body')
        ph = mesh_a
        if s < 0:                                           # the right ring is the mirror image: find its nearest tooth space and turn the pinion to match
            want = math.pi - mesh_a; step = 2 * math.pi / P['RING_N']
            near = mesh_a + round((want - mesh_a) / step) * step
            ph = want + (near - want) * P['RING_N'] / P['PIN_N']
        reg(spur_gear('pinion_' + nm, P['PIN_N'], m, (s * dx, dz), s * 13, s * 24, ph), 'body', 'print', 'gear')
    # --- battery (3S LiPo 2200 mAh, 105x34x24) and controller board: everything here hangs from the axle
    reg(box('battery', (-52.5, -17, -68), (52.5, 17, -44)), 'body', 'cots', 'battery')
    reg(box('controller', (-32.5, -15, 43), (32.5, 15, 53)), 'body', 'cots', 'pcb')
    # accelerometer + gyro (MPU6050 breakout, 21 x 16 mm) flat on the spine, close to the axle so it reads the core's swing cleanly
    reg(box('imu', (-63.0, 2.1, 6.0), (-42.0, 4.6, 22.0)), 'body', 'cots', 'pcb')    # outside the ring the folded knees sweep
    FASTENERS.append((2, 'M2.5 x 6 screw + nut', 'accelerometer board to the spine'))
    reg(union('tray', [box('tray', (-56, -19, -70.2), (56, 19, -68.2)), box('shelf', (20, -17, -43.5), (56, 17, -41)), box('shelf2', (-56, -17, -43.5), (-20, 17, -41)),
                       box('tw1', (-56, -19, -70.2), (-53.5, 19, -41)), box('tw2', (53.5, -19, -70.2), (56, 19, -41))]), 'body', 'print', 'frame')
    # --- steel keel: ballast as low as it will go, one stack each side of the spine
    for s, nm in ((1, 'L'), (-1, 'R')):
        ya, yb = sorted((s * 2.3, s * (2.3 + kt)))
        k = cyl('keel_' + nm, 110.5, (0, ya, 0), (0, yb, 0), 96)
        keep = union('kk', [box('k1', (-150, -50, -150), (150, 50, kz)), box('k2', (-7.5, -50, kz - 1), (7.5, 50, -72.0))])
        reg(boolean(k, keep, 'INTERSECT'), 'body', 'cots', 'steel')
        reg(cyl('slipring_' + nm, 6.25, (0, s * 13.0, 0), (0, s * 38.0, 0), 32), 'body', 'cots', 'slip')

def build_side_fixed():
    """Left pod: fender wall, belly skin, servo pylon. Mirrored to the right."""
    R, T = P['R'], P['T']
    f0, f1 = P['FEND_Y0'], P['FEND_Y1']
    fen = spin('fender', [(12.0, f0), (math.sqrt(R * R - f0 * f0), f0), (math.sqrt(R * R - f1 * f1), f1), (12.0, f1)])
    for s_ in (1, -1):     # windows for the spar elbows when the petals are closed
        boolean(fen, box('fw', (min(s_ * 7.8, s_ * 29.5), 0, -57), (max(s_ * 7.8, s_ * 29.5), 60, 9)), 'DIFFERENCE')
    cap = boolean(shell('belly', R, R - T), box('c', (-300, f1 - 0.01, -300), (300, 300, 300)), 'INTERSECT')
    cut = boolean(convex('wedge', petal_planes(extra=P['GAP'])), rev_solid('rv', P['GAP']), 'DIFFERENCE')
    boolean(cap, cut, 'DIFFERENCE')
    ring = spin('fl', [(115.5, P['TIRE_Y1'] - 0.1), (120.5, P['TIRE_Y1'] - 0.1), (120.5, f0 + 0.1), (115.5, f0 + 0.1)])   # flange: tyre ring bolts to the fender
    for i in range(8):
        a_ = math.radians(22.5 + 45 * i)
        hole(fen, (118 * math.cos(a_), 20, 118 * math.sin(a_)), (118 * math.cos(a_), 40, 118 * math.sin(a_)), 1.7)
    FASTENERS.append((16, 'M3 x 16 socket screw + M3 nut (captive in tyre ring)', 'tyre ring to fender flange, 8 per half'))
    pod = union('pod_L', [fen, cap, ring])
    # pylon holding the far ends of both yaw servos (top + bottom plates, back wall)
    z0 = P['YAW_Z0']; z1 = z0 + P['S_H']; yw = P['YW']; w = P['S_W'] / 2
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
    hole(pod, (-60, f0 - 1, 75), (-60, f1 + 1, 75), 4.2)       # charge socket wires (the right half has the same hole, unused)
    reg(pod, 'half_L', 'print', 'pod')
    reg(mirrored(pod, 'pod_R', sy=-1), 'half_R', 'print', 'pod')
    ub = reg(box('ubec_L', (-48.0, f1 + 0.1, 56.0), (-18.0, f1 + 8.0, 68.0)), 'half_L', 'cots', 'pcb')     # 5 V regulator, stuck to the fender
    reg(mirrored(ub, 'ubec_R', sy=-1), 'half_R', 'cots', 'pcb')
    reg(cyl('charge_jack', 5.5, (-60, f1 + 0.1, 75), (-60, f1 + 13.0, 75), 24), 'half_L', 'cots', 'pcb')      # 5.5 x 2.1 mm socket, reached with the rear left petal open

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
    yoke = union('yoke_FL', yk, solver='MANIFOLD')     # the exact solver leaves loose faces on this stack of plates
    for k_ in range(4):
        ang = math.radians(45 + 90 * k_)
        hole(yoke, (xw + 7 * math.cos(ang), yw + 7 * math.sin(ang), zt - 1), (xw + 7 * math.cos(ang), yw + 7 * math.sin(ang), zt + 4), 1.6)
    hole(yoke, (xw, yw, zt - 1), (xw, yw, zt + 4), 3.2)
    for e_ in (1, -1):
        hole(yoke, (xw + 17, yw + e_ * 10.25, zh + 29), (xw + 21, yw + e_ * 10.25, zh + 29), 1.2)
    reg(yoke, 'yaw_FL', 'print', 'dark')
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
    reg(spar, 'lift_FL', 'print', 'dark')
    # --- body panels: the spar is the structure, these make it a limb. They sit on the side away from the seam,
    # pass through the same fender window when the petal closes, and stay clear of the yoke's stop bar near the hub.
    # Laid out in the STANDING pose, like the spar: thicker toward the outside and the top only, because the inner
    # edges are the ones that pass the belly rim when the leg yaws.
    def stance(pt):
        a_ = -math.radians(P['LIFT_STAND']); dy, dz = pt[0] - hy, pt[1] - hz
        return (hy + dy * math.cos(a_) - dz * math.sin(a_), hz + dy * math.sin(a_) + dz * math.cos(a_))
    def along(p, q, d, off=0.0):
        L_ = math.hypot(q[0] - p[0], q[1] - p[1]); ux, uz = (q[0] - p[0]) / L_, (q[1] - p[1]) / L_
        return (p[0] + ux * d - uz * off, p[1] + uz * d + ux * off)
    Hs, A1, A2, A3 = (hy, hz), (113.0, -30.0), (120.0, -86.0), stance(S3)
    L01 = math.hypot(A1[0] - hy, A1[1] - hz); L12 = math.hypot(A2[0] - A1[0], A2[1] - A1[1]); L23 = math.hypot(A3[0] - A2[0], A3[1] - A2[1])
    uv = lambda p, q, pts: [closed(along(p, q, u, v)) for u, v in pts]
    # thigh cowl: short, because the upper spar passes through the body when the leg folds
    # Lapped like armour: hub cap on the hip pivot, thigh cowl (its top edge an arc about the hip, so the gap to the
    # pauldron stays even as the leg lifts) stepping down over a thin knee plate, which the shin flare overlaps from below.
    cowl = dome_plate('th_cowl', uv(Hs, A1, [(30.4, -4.0), (30.0, 2.0), (31.6, 7.6), (37.5, 10.8), (45.0, 9.2), (49.6, 3.0), (48.2, -3.6), (39.5, -4.2)]), closed(along(Hs, A1, 40.0, 3.0)), xs1 - 0.2, 2.6, 0.9, 0.9)
    kn = closed(A1)
    knee = dome_plate('th_knee', uv(Hs, A1, [(44.0, -4.0), (44.5, 5.2), (52.0, 6.6), (L01 - 1.0, 7.2), (L01 + 6.4, 3.4), (L01 + 6.8, -2.6), (L01 + 1.5, -6.6), (L01 - 6.0, -4.4)]), closed(along(Hs, A1, L01 - 4.0, 0.5)), xs1 - 0.2, 2.0, 0.0, 0.7)
    hub = union('th_hub', [cyl('th_h1', 13.5, (xs0 - 2.6, hy, hz), (xs0 + 0.1, hy, hz), 40), cyl('th_h2', 8.0, (xs0 - 3.8, hy, hz), (xs0 - 2.5, hy, hz), 32)])
    thigh = union('spar_thigh_FL', [cowl, knee, hub])
    # shin: a paddle, broad below the knee and tapering past the ankle (a turtle's leg, loosely); one soft crease down it
    shin = dome_plate('spar_shin_FL', uv(A1, A2, [(3.5, -3.6), (1.6, 5.0), (7.5, 14.0), (21.0, 17.0), (38.0, 13.0), (L12 - 3.0, 6.8), (L12 + 7.6, 2.0), (L12 + 6.0, -3.6), (32.0, -4.3), (15.0, -4.3)]),
                      closed(along(A1, A2, 24.0, 5.0)), xs1 - 0.2, 5.6, 2.4, 1.1, s2=0.55)
    reg(thigh, 'lift_FL', 'print', 'shell'); reg(shin, 'lift_FL', 'print', 'shell')
    # shoulder shield: rides on the yoke and covers the yaw and lift servos from outside and from the front
    # pauldron: a leaf-shaped dome riding on the yoke, with a matching front plate round the corner
    def leaf(nm, axis, c_, semi, t0, t1):
        o = cyl(nm, 1.0, (0, 0, 0), (0, 1, 0), 72) if axis == 'y' else cyl(nm, 1.0, (0, 0, 0), (1, 0, 0), 72)
        if axis == 'y': o.data.transform(Matrix.Translation((c_[0], t0, c_[1])) @ Matrix.Diagonal((semi[0], t1 - t0, semi[1], 1)))
        else: o.data.transform(Matrix.Translation((t0, c_[0], c_[1])) @ Matrix.Diagonal((t1 - t0, semi[0], semi[1], 1)))
        return o
    dome = sphere('sd_dome', 130.0); dome.data.transform(Matrix.Translation((xw + 6.2, yw + 23.6 - 130.0, -7.0)))
    sd_a = boolean(dome, leaf('sd_la', 'y', (xw + 6.25, -7.0), (12.75, 63.0), yw + 19.8, yw + 24.0), 'INTERSECT')
    dome2 = sphere('sd_dome2', 110.0); dome2.data.transform(Matrix.Translation((xw + 23.3 - 110.0, yw + 5.5, -11.0)))
    sd_b = boolean(dome2, leaf('sd_lb', 'x', (yw + 5.5, -11.0), (15.0, 51.0), xw + 20.2, xw + 23.5), 'INTERSECT')
    shield = union('shield_FL', [sd_a, sd_b, box('sd_c', (xw + 15, yw + 19.8, -40), (xw + 21.0, yw + 21.4, 22))])
    reg(shield, 'yaw_FL', 'print', 'pod')
    FASTENERS.append((8, 'M3 x 8 button + M3 nut', 'shoulder shields to the yoke webs, 2 per leg'))
    FASTENERS.append((16, 'M2.5 x 8 self-tapping', 'thigh and shin panels to the spars, 2 each'))
    # accent inlay so the roll reads from across the room (second colour, press fit + 2 screws from inside)
    d_ = Vector((0.52, 0.62, 0.59)).normalized()
    bd = boolean(shell('badge_FL', R + 0.3, R - 0.6), cyl('bc', 21.0, d_ * 80, d_ * 140, 48), 'INTERSECT')
    bd = boolean(bd, cyl('bc', 13.0, d_ * 80, d_ * 140, 48), 'DIFFERENCE')
    reg(bd, 'lift_FL', 'print', 'accent')
    FASTENERS.append((12, 'M3 x 10 countersunk + M3 hex nut (captive in flange)', 'petal shell to spar flange, 3 per leg'))
    FASTENERS.append((16, 'M3 x 6 button (horn kit)', 'spar hub to lift-servo horn, 4 per leg'))
    FASTENERS.append((16, 'M3 x 6 button (horn kit)', 'yoke top plate to yaw-servo horn, 4 per leg'))
    FASTENERS.append((8, 'M2 x 8 self-tapping', 'yoke cheek ears to lift-servo case bosses, 2 per leg'))

def sphere_at(name, r, c, seg=28):
    o = sphere(name, r, seg); o.data.transform(Matrix.Translation(c)); return o

def rotz(ob, c, deg):
    """Rotate a mesh about the vertical axis through c = (x, y)."""
    M = Matrix.Translation((c[0], c[1], 0)) @ Matrix.Rotation(math.radians(deg), 4, 'Z') @ Matrix.Translation((-c[0], -c[1], 0))
    ob.data.transform(M); return ob

def build_head():
    """Left half of the head, built where it sits when out (closed on the centre plane, in front of the tread),
    then swung back by HEAD_SWING about the micro-servo axis to where it stows above the yaw servos."""
    px, py = P['HEAD_P']; cx, cz = P['HEAD_C']; a, b, c = P['HEAD_S']; sw = P['HEAD_SWING']
    def ell(name, k=1.0):
        o = sphere(name, 1.0, 64)
        o.data.transform(Matrix.Translation((cx, 0, cz)) @ Matrix.Diagonal((a * k, b * k, c * k, 1)))
        return o
    half = lambda nm: box(nm, (0, 0.5, 0), (300, 100, 200))
    fx = cx + a                                                   # nose
    facets = lambda k=0.0: convex('hf', [((fx - 9 - k, 0, cz + 8.5), (-0.44, 0, -0.9)), ((fx - 11 - k, 0, cz - 10.5), (-0.5, 0, 0.87)),      # brow, chin
                                         ((fx - 10 - k, b * 0.72, cz), (-0.55, -0.83, 0)), ((cx, 0, cz + c - 2.2), (0, 0, -1))])            # cheek, flat crown
    def scoop(o):                                                 # the back of the head follows the wheel
        return boolean(o, sphere('hw', P['R_TIRE'] + 3.0), 'DIFFERENCE')
    vz = (cz - 4.0, cz + 4.6); vx = fx - 17.0                     # visor band across the front
    head = scoop(boolean(boolean(ell('head_L'), half('hh'), 'INTERSECT'), facets(), 'INTERSECT'))
    boolean(head, box('vs', (vx, -5, vz[0]), (300, 100, vz[1])), 'DIFFERENCE')
    visor = boolean(boolean(boolean(ell('visor_L', 0.985), half('vh'), 'INTERSECT'), facets(0.6), 'INTERSECT'), box('vb', (vx + 0.2, 0, vz[0] + 0.2), (300, 100, vz[1] - 0.2)), 'INTERSECT')
    ey = 0.5 * b; ex = cx + a * 0.985 * math.sqrt(max(0.0, 1 - (ey / (b * 0.985)) ** 2))
    eye = sphere('eye_L', 3.3, 24); eye.data.transform(Matrix.Translation((ex - 3.6, ey, cz + 0.3)))
    z0 = 60.3
    # neck arm: a dog-leg. Out past the fender first, then in to the head; swung back it lies along the fender.
    qx, qy = 119.5, py - 14.0
    NW, NH = 10.6, 7.6                                            # neck width; height of its straight sides above the arm
    def limb(nm, p, q, w=NW, h=NH, cap=NW / 2):
        """Rounded neck segment from p to q: flat-sided below, rounded on top (cap = how high the round rises)."""
        L_ = math.hypot(q[0] - p[0], q[1] - p[1]); an = math.atan2(q[1] - p[1], q[0] - p[0])
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Translation(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, z0 + h / 2)) @ Matrix.Rotation(an, 4, 'Z') @ Matrix.Diagonal((L_, w, h, 1)))
        top = cyl(nm + 't', w / 2, (p[0], p[1], 0), (q[0], q[1], 0), 28)
        top.data.transform(Matrix.Translation((0, 0, z0 + h)) @ Matrix.Diagonal((1, 1, cap / (w / 2), 1)))
        return [_link(nm, bm), top]
    def knuckle(nm, p, w=NW, h=NH, cap=NW / 2):
        sp_ = sphere(nm + 's', w / 2, 28); sp_.data.transform(Matrix.Translation((p[0], p[1], z0 + h)) @ Matrix.Diagonal((1, 1, cap / (w / 2), 1)))
        return [cyl(nm, w / 2, (p[0], p[1], z0), (p[0], p[1], z0 + h), 28), sp_]
    hx, hy_ = cx - 6.0, 11.0                                       # where the neck runs into the underside of the head
    # a slim, low link from the pivot (it has to pass under the shell and beside the fender), rising into a fuller neck
    neck = union('neck_L', limb('nk_a', (px, py), (qx, qy), 8.0, 2.6, 2.4) + knuckle('nk_p', (px, py), 10.0, 2.6, 2.2) + knuckle('nk_q', (qx, qy)) + limb('nk_b', (qx, qy), (qx + 1.0, hy_)) + knuckle('nk_r', (qx + 1.0, hy_))
                           + limb('nk_c', (qx + 1.0, hy_), (hx, hy_)), solver='MANIFOLD')
    for o in (head, visor, eye, neck):
        rotz(o, (px, py), sw)
    reg(head, 'swing_L', 'print', 'shell'); reg(visor, 'swing_L', 'print', 'visor'); reg(eye, 'swing_L', 'print', 'eyeglow'); reg(neck, 'swing_L', 'print', 'shell')
    # micro servo (MG90S class, 22.8 x 12.4 x 28 mm), shaft on the swing axis, on a shelf screwed to the fender
    reg(union('head_servo_L', [box('hs', (px - 17.5, py - 6.25, 30), (px + 5.5, py + 6.25, 58)), cyl('hsh', 2.5, (px, py, 58), (px, py, z0 - 0.3), 16)]), 'half_L', 'cots', 'microservo')
    mount = union('head_mount_L', [box('hm', (px - 20, P['FEND_Y1'] - 0.1, 26), (px + 8, py + 8, 30)), box('hm2', (px - 20, P['FEND_Y1'] - 0.1, 10), (px + 8, P['FEND_Y1'] + 3, 30))])
    reg(mount, 'half_L', 'print', 'pod')
    # cowl: encloses the micro servo and its shelf, its outer face following the inside of the shell
    cowl = boolean(bbox('head_cowl_L', (px - 19.0, P['FEND_Y1'] - 0.05, 23.5), (px + 7.4, py + 7.7, 59.7), 3.0), sphere('cw', P['R'] - P['T'] - 1.6), 'INTERSECT')
    reg(cowl, 'half_L', 'print', 'pod')
    # sternum: a rounded strip down the middle of the inner face, over the place where the two yaw servos meet
    reg(bbox('sternum_L', (-7.6, P['YW'] + 12.9, 9.5), (7.6, P['YW'] + 16.2, 50.0), 1.4), 'half_L', 'print', 'pod')
    # steel puck behind, so each half stays balanced about the axle while it rolls
    reg(cyl('tail_weight_L', 11.0, (-78, P['FEND_Y1'] + 0.2, 45), (-78, P['FEND_Y1'] + 8.2, 45), 32), 'half_L', 'cots', 'steel')
    FASTENERS.append((4, 'M3 x 8 button + M3 nut', 'head-servo shelves to the fenders, 2 per half'))
    FASTENERS.append((4, 'M2 x 8 self-tapping', 'micro servos to their shelves'))
    FASTENERS.append((2, 'M3 x 10 countersunk + M3 nut', 'tail weights to the fenders'))
    for pn in ('head_L', 'visor_L', 'eye_L', 'neck_L', 'head_servo_L', 'head_mount_L', 'head_cowl_L', 'sternum_L', 'tail_weight_L'):
        d = PARTS[pn]; m = mirrored(d['obj'], pn[:-2] + '_R', sy=-1)
        PARTS[m.name] = dict(obj=m, group=d['group'][:-2] + '_R', kind=d['kind'], mat=d['mat'])

def build_marks():
    """Stencilled markings on two petals (front left, rear right): a serial line and a dot-matrix block.
    Paint or vinyl, modelled as a skin 0.08 mm above the shell so every render and the twin show them."""
    R = P['R'] + 0.08
    n = Vector((0.60, 0.76, 0.02)).normalized()                       # well inside the petal: 80 mm from the hinge line, clear of the belly skin
    up = (Vector((0, 0, 1)) - n * n.z).normalized(); right = (-n).cross(up).normalized()
    ang = math.radians(-52)                                           # the line runs down and forward, like a seam label
    u = right * math.cos(ang) + up * math.sin(ang); v = (-right * math.sin(ang) + up * math.cos(ang))
    def onto(x, y):
        return (n * R + u * x + v * y).normalized() * R
    cu = bpy.data.curves.new('mk_txt', 'FONT'); cu.body = 'VERTLE // SN: 0001'; cu.size = 5.0; cu.align_x = 'CENTER'
    to = bpy.data.objects.new('mk_txt', cu); COL.objects.link(to); bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(to.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(to, do_unlink=True)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    for vt in bm.verts:
        vt.co = onto(vt.co.x, vt.co.y)
    for r_ in range(3):                                               # dot matrix under the line
        for c_ in range(7 - r_):
            cx_, cy_ = -4 + c_ * 2.3 + r_ * 1.15, -6.2 - r_ * 2.0
            ring = [bm.verts.new(onto(cx_ + 0.72 * math.cos(2 * math.pi * k / 10), cy_ + 0.72 * math.sin(2 * math.pi * k / 10))) for k in range(10)]
            bm.faces.new(ring)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f_ in bm.faces:                                               # all facing out
        if f_.normal.dot(f_.calc_center_median()) < 0: f_.normal_flip()
    m1 = _link('mark_FL', bm); reg(m1, 'lift_FL', 'print', 'ink')
    m2 = copy(m1, 'mark_RR'); m2.data.transform(Matrix.Rotation(math.pi, 4, 'Z')); reg(m2, 'lift_RR', 'print', 'ink')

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
            tire=(0.10, 0.10, 0.11, 1), tread=(0.50, 0.51, 0.53, 1), gear=(0.85, 0.55, 0.15, 1), steel=(0.7, 0.7, 0.72, 1), battery=(0.15, 0.25, 0.6, 1),
            pcb=(0.05, 0.35, 0.15, 1), pla=(0.6, 0.6, 0.6, 1), visor=(0.02, 0.02, 0.025, 1), ink=(0.035, 0.035, 0.03, 1), dark=(0.11, 0.11, 0.075, 1), eyeglow=(1.0, 0.25, 0.02, 1), microservo=(0.08, 0.16, 0.42, 1), accent=(1.0, 0.13, 0.01, 1), slip=(0.8, 0.65, 0.2, 1))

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
    for g in ('half_L', 'half_R'):      # each half (pod, tyre, two legs) turns about the axle; 'orbot' is the hanging core
        e = bpy.data.objects.new(g, None); COL.objects.link(e); e.parent = root; E[g] = e
    for nm, (sx, sy) in LEGS.items():
        y = bpy.data.objects.new('yaw_' + nm, None); COL.objects.link(y)
        y.location = (sx * P['XW'], sy * P['YW'], 0); y.parent = E['half_L' if sy > 0 else 'half_R']; y.empty_display_size = 20
        l = bpy.data.objects.new('lift_' + nm, None); COL.objects.link(l)
        l.parent = y; l.location = (0, 0, P['ZH']); l.empty_display_size = 20
        E['yaw_' + nm] = y; E['lift_' + nm] = l; E['fix_' + nm] = E['half_L' if sy > 0 else 'half_R']
    for g, sy in (('swing_L', 1), ('swing_R', -1)):
        e = bpy.data.objects.new(g, None); COL.objects.link(e); e.location = (P['HEAD_P'][0], sy * P['HEAD_P'][1], 0)
        e.parent = E['half_L' if sy > 0 else 'half_R']; e.empty_display_size = 15; E[g] = e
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
    h = pose.get('head', (0, 0))[0]            # 0 = stowed, HEAD_SWING = out and closed
    bpy.data.objects['swing_L'].rotation_euler = (0, 0, math.radians(-h)); bpy.data.objects['swing_R'].rotation_euler = (0, 0, math.radians(h))
    bpy.context.view_layer.update()

def set_roll(left=0.0, right=0.0):
    """Angle (rad) of each half relative to the hanging core, + = rolling toward +X."""
    bpy.data.objects['half_L'].rotation_euler = (0, left, 0)
    bpy.data.objects['half_R'].rotation_euler = (0, right, 0)
    bpy.context.view_layer.update()

def build():
    global COL
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    COL = bpy.context.scene.collection
    bpy.context.scene.unit_settings.scale_length = 0.001
    bpy.context.scene.unit_settings.length_unit = 'MILLIMETERS'
    build_core(); build_side_fixed(); build_leg(); mirror_legs(); build_head(); build_marks()
    return rig()

if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    out = argv[argv.index('--out') + 1] if '--out' in argv else os.path.dirname(os.path.abspath(__file__))
    build()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'orbot.blend'))
    json.dump([dict(qty=q, spec=s, joint=j) for q, s, j in FASTENERS], open(os.path.join(out, 'fasteners.json'), 'w'), indent=1)
    print('PARTS', len(PARTS))
