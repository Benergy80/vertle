"""Collision / joint-limit simulation.  blender -b orbot.blend --python orbot_sim.py -- map|seq|all"""
import bpy, sys, os, math, json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orbot_build as ob
P = ob.P
HERE = os.path.dirname(os.path.abspath(__file__))
SKIP_PAIRS = [('pinion', 'tire'), ('bearing', 'tire'), ('tread', 'tire')]

def meshes():
    return [o for o in bpy.context.scene.objects if o.type == 'MESH' and 'group' in o.keys()]

class World:
    def __init__(self):
        self.objs = meshes(); self.cache = {}
    def tree(self, o, static):
        if static and o.name in self.cache:
            return self.cache[o.name]
        mw = o.matrix_world
        vs = [mw @ v.co for v in o.data.vertices]
        o.data.calc_loop_triangles()
        t = (BVHTree.FromPolygons(vs, [tuple(lt.vertices) for lt in o.data.loop_triangles], epsilon=0.0), vs)
        if static:
            self.cache[o.name] = t
        return t
    def grp(self, o):
        return o['group']

def skip(a, b):
    if a.startswith(b) or b.startswith(a):      # a servo and its own horn
        return True
    for x, y in SKIP_PAIRS:
        if (a.startswith(x) and b.startswith(y)) or (a.startswith(y) and b.startswith(x)):
            return True
    return False

def check(W, moving_groups, ground=None):
    """Return list of (objA, objB) intersecting pairs where A is in a moving group and B is in any other group."""
    hits = []
    mov = [o for o in W.objs if W.grp(o) in moving_groups]
    oth = [o for o in W.objs if W.grp(o) not in moving_groups]
    mt = {o.name: W.tree(o, False) for o in mov}
    for i, a in enumerate(mov):
        ta, va = mt[a.name]
        for b in oth:
            if skip(a.name, b.name):
                continue
            if ta.overlap(W.tree(b, True)[0]):
                hits.append((a.name, b.name))
        for b in mov[i + 1:]:
            if W.grp(b) != W.grp(a) and ta.overlap(mt[b.name][0]):
                hits.append((a.name, b.name))
        if ground is not None:
            zmin = min(v.z for v in va)
            if zmin < ground - 1e-6:
                hits.append((a.name, 'GROUND(%.1f)' % (zmin - ground)))
    return hits

def lowest(W, groups):
    z = 1e9
    for o in W.objs:
        if W.grp(o) in groups:
            mw = o.matrix_world
            z = min(z, min((mw @ v.co).z for v in o.data.vertices))
    return z

def clearance(W, a_groups, b_filter=None, step=3):
    """Approximate min distance from vertices of a_groups objects to every other-group object."""
    best = (1e9, None, None)
    mov = [o for o in W.objs if W.grp(o) in a_groups]
    oth = [o for o in W.objs if W.grp(o) not in a_groups and (b_filter is None or b_filter(o))]
    for a in mov:
        mw = a.matrix_world
        vs = [mw @ v.co for v in a.data.vertices][::step]
        for b in oth:
            if skip(a.name, b.name):
                continue
            t = W.tree(b, True)[0]
            for v in vs:
                r = t.find_nearest(v, best[0])
                if r[0] is not None and r[3] < best[0]:
                    best = (r[3], a.name, b.name)
    return best

def leg_map(leg='FL', yaws=None, lifts=None, others=None):
    """Static collision map of one leg over (yaw, lift) with the other legs held at 'others'."""
    W = World()
    yaws = yaws or list(range(0, int(P['YAW_MAX']) + 1, 6))
    lifts = lifts or [0, 4, 8, 15, 25, 35, 45, 55, 65, 72, 78, 84, 90, 96, 100, 103, 106]
    base = dict(others or {k: (0, 0) for k in ob.LEGS})
    rows = {}
    g = ['yaw_' + leg, 'lift_' + leg]
    for l in lifts:
        row = []
        for y in yaws:
            pose = dict(base); pose[leg] = (y, l)
            ob.set_pose(pose)
            h = check(W, g)
            row.append(h)
        rows[l] = row
    return yaws, lifts, rows

def print_map(yaws, lifts, rows, detail=True):
    print('lift\\yaw ' + ' '.join('%3d' % y for y in yaws))
    seen = {}
    for l in lifts:
        print('%7.0f  ' % l + ' '.join(('  .' if not h else '%3d' % len(h)) for h in rows[l]))
        for y, h in zip(yaws, rows[l]):
            for p in h:
                seen.setdefault(p, []).append((y, l))
    if detail:
        for p, where in sorted(seen.items(), key=lambda kv: -len(kv[1])):
            ys = sorted(set(w[0] for w in where)); ls = sorted(set(w[1] for w in where))
            print('  %-22s x %-22s n=%3d yaw %s..%s lift %s..%s' % (p[0], p[1], len(where), ys[0], ys[-1], ls[0], ls[-1]))

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:]
    if a[0] == 'map':
        leg = a[1] if len(a) > 1 else 'FL'
        print_map(*leg_map(leg))

def where(pose, groups):
    """Print the world-space region of every intersection at a pose."""
    W = World(); ob.set_pose(pose)
    mov = [o for o in W.objs if W.grp(o) in groups]; oth = [o for o in W.objs if W.grp(o) not in groups]
    for a in mov:
        ta, va = W.tree(a, False)
        for b in oth:
            if skip(a.name, b.name):
                continue
            ov = ta.overlap(W.tree(b, True)[0])
            if ov:
                cs = [sum((va[i] for i in a.data.loop_triangles[pa].vertices), Vector()) / 3 for pa, _ in ov]
                lo = [min(c[k] for c in cs) for k in range(3)]; hi = [max(c[k] for c in cs) for k in range(3)]
                print('   %-14s x %-14s n=%4d  x[%6.1f %6.1f] y[%6.1f %6.1f] z[%6.1f %6.1f]' % (a.name, b.name, len(ov), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))

if __name__ == '__main__' and a[0] == 'where':
    for spec in a[1:]:
        y, l = spec.split(':'); print('FL yaw', y, 'lift', l)
        pose = {k: (0, 0) for k in ob.LEGS}; pose['FL'] = (float(y), float(l))
        where(pose, ['yaw_FL', 'lift_FL'])

# ---------------------------------------------------------------- full sequences
def lerp(a, b, t):
    z = (0, 0)
    return {k: (a.get(k, z)[0] + (b.get(k, z)[0] - a.get(k, z)[0]) * t, a.get(k, z)[1] + (b.get(k, z)[1] - a.get(k, z)[1]) * t) for k in set(a) | set(b)}

GAIT = dict(S=60.0, M=15.0)     # step length per cycle and stability parameter (mm)

def foot_model():
    """Foot contact offset from the yaw axis at yaw 0, standing (front-left leg)."""
    W = World(); ob.set_pose({k: ((0, P['LIFT_STAND']) if k == 'FL' else (0, 0)) for k in ob.LEGS})
    f = foot(W, 'FL')
    return P['XW'] - f.x, f.y - P['YW']

def yaw_for(u, ab):
    """Yaw angle that puts the foot |u| mm ahead of (front) / behind (rear) the axle line."""
    a_, b_ = ab; lo, hi = 0.0, P['YAW_MAX']
    f = lambda d: P['XW'] - a_ * math.cos(math.radians(d)) + b_ * math.sin(math.radians(d))
    for _ in range(40):
        mid = (lo + hi) / 2
        if f(mid) < abs(u): lo = mid
        else: hi = mid
    return (lo + hi) / 2

def timeline():
    """Keyframes (label, pose): unfold -> stand -> two cycles of a statically stable crawl -> fold.
    Crawl: swing FL, shift body, swing RR, swing FR, shift body, swing RL. A leg only lifts when the
    centre of mass is inside the triangle of the other three feet."""
    L = ob.LEGS; ab = foot_model()
    up, sw, st = P['LIFT_SPREAD'], P['LIFT_SWING'], P['LIFT_STAND']
    S, M = GAIT['S'], GAIT['M']
    lo = 10.0
    u = {'FL': lo, 'FR': lo + 2 * M, 'RL': -lo, 'RR': -(lo + 2 * M)}      # foot x relative to the body
    def pose(lift):
        return {k: (yaw_for(u[k], ab), lift[k] if isinstance(lift, dict) else lift) for k in L}
    K = [('closed', {k: (0, 0) for k in L}), ('bloom', {k: (0, up) for k in L}), ('spread', pose(up)), ('stand', pose(st))]
    def swing(leg):
        l = {k: st for k in L}; l[leg] = sw
        K.append(('lift ' + leg, pose(l)))
        u[leg] += S
        K.append(('swing ' + leg, pose(l)))
        K.append(('plant ' + leg, pose(st)))
    def shift(d):
        for k in L: u[k] -= d
        K.append(('shift body', pose(st)))
    for cyc in range(2):
        swing('FL'); shift(S / 2); swing('RR'); swing('FR'); shift(S / 2); swing('RL')
    K += [('crouch', pose(up)), ('gather', {k: (0, up) for k in L}), ('closed', {k: (0, 0) for k in L})]
    # the head comes out once it is standing and goes back before it sits down
    HS = P['HEAD_SWING']; i0 = [n for n, _ in K].index('stand'); i1 = [n for n, _ in K].index('crouch')
    out = []
    for i, (n, p) in enumerate(K):
        if i == i1: out.append(('head in', dict(K[i - 1][1], head=(0, 0))))
        out.append((n, dict(p, head=(HS if i0 < i < i1 else 0, 0))))
        if i == i0: out.append(('head out', dict(p, head=(HS, 0))))
    return out

def run_sequence(steps=8, verbose=True):
    W = World(); K = timeline(); gt = -P['R_TIRE']
    groups = [g + '_' + k for k in ob.LEGS for g in ('yaw', 'lift')] + ['swing_L', 'swing_R']
    rep = dict(frames=0, collisions=[], min_body_clear=1e9, max_body_clear=-1e9, phases=[])
    for i in range(len(K) - 1):
        (la, a), (lb, b) = K[i], K[i + 1]
        worst = []
        for s in range(steps + (1 if i == len(K) - 2 else 0)):
            pose = lerp(a, b, s / steps)
            ob.set_pose(pose)
            lows = {k: lowest(W, ['lift_' + k]) for k in ob.LEGS}
            ground = min(gt, min(lows.values()))
            h = check(W, groups)
            rep['frames'] += 1
            if h:
                worst += [(round(s / steps, 2), x) for x in h]
            clear = gt - ground
            standing = [k for k in ob.LEGS if lows[k] < ground + 0.5]
            rep['phases'].append(dict(seg='%s -> %s' % (la, lb), t=s / steps, pose={k: [round(v, 1) for v in pose[k]] for k in pose},
                                      body_clearance=round(clear, 1), feet_down=standing, hits=[list(x) for x in h]))
        if verbose:
            last = rep['phases'][-1]
            print('%-12s -> %-12s clearance %5.1f feet %-14s %s' % (la, lb, last['body_clearance'], ','.join(last['feet_down']), 'COLLISION %s' % worst[:3] if worst else 'ok'))
        rep['collisions'] += worst
    return rep

def pair_grid():
    """Front vs rear leg on one side over yaw combinations at swing/stand lifts."""
    W = World(); bad = []; n = 0
    lifts = (P['LIFT_SWING'], P['LIFT_STAND'])
    yaws = list(range(0, int(P['YAW_MAX']) + 1, 9))
    for lf in lifts:
        for lr in lifts:
            for yf in yaws:
                for yr in yaws:
                    pose = {'FL': (yf, lf), 'RL': (yr, lr), 'FR': (0, 0), 'RR': (0, 0)}
                    ob.set_pose(pose); n += 1
                    h = [x for x in check(W, ['yaw_FL', 'lift_FL']) if 'RL' in x[1]]
                    if h:
                        bad.append((yf, lf, yr, lr, h[0]))
    return n, bad

if __name__ == '__main__' and a[0] == 'seq':
    r = run_sequence()
    print('frames', r['frames'], 'collisions', len(r['collisions']))
    n, bad = pair_grid()
    print('pair grid', n, 'poses, collisions', len(bad), bad[:6])
    json.dump(r, open(os.path.join(HERE, 'sim_report.json'), 'w'), indent=1)

# ---------------------------------------------------------------- mass, stability, torque, stops
import bmesh
FILL = dict(dark=0.55, shell=1.0, pod=0.75, frame=0.55, tire=0.5, gear=0.4, pla=0.6, tread=0.95)   # effective solid fraction as printed
COTS_G = {'microservo': 14.0, 'servo': 55.0, 'battery': 185.0, 'pcb': 25.0, 'steel': None, 'horn': 0.0, 'slip': 12.0}   # horn mass is inside the 55 g
RHO = 1.27e-3   # g/mm^3 PETG

def part_masses():
    out = {}
    for o in meshes():
        m = o.material_slots[0].material.name
        bm = bmesh.new(); bm.from_mesh(o.data); vol = abs(bm.calc_volume()); bm.free()
        if o['kind'] == 'cots':
            g = COTS_G.get(m)
            if g is None:
                g = vol * 7.8e-3 * (0.45 if o.name.startswith('bearing_4') or o.name.startswith('bearing_1') or o.name.startswith('bearing_2') or o.name.startswith('bearing_3') else 1.0)
        else:
            g = vol * RHO * FILL.get(m, 0.6)
        c = sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
        out[o.name] = (g, c)
    return out

def cg(M):
    tot = 0.0; c = Vector()
    for o in meshes():
        g, lc = M[o.name]
        tot += g; c += (o.matrix_world @ lc) * g
    extra = 85.0          # fasteners + wiring, taken at the body centre, slightly low
    return tot + extra, (c + Vector((0, 0, -20)) * extra) / (tot + extra)

def hull2d(pts):
    pts = sorted(set((round(p[0], 3), round(p[1], 3)) for p in pts))
    if len(pts) < 3:
        return pts
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo = []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    up = []
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]

def margin(poly, c):
    """Signed distance from point c to the polygon boundary (+ inside)."""
    best = 1e9
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]; L = math.hypot(ex, ey)
        d = (ex * (c[1] - a[1]) - ey * (c[0] - a[0])) / L
        best = min(best, d)
    return best

def foot(W, leg):
    o = bpy.data.objects['petal_' + leg]; mw = o.matrix_world
    return min((mw @ v.co for v in o.data.vertices), key=lambda p: p.z)

def statics(steps=6):
    import numpy as np
    W = World(); M = part_masses(); K = timeline()
    res = dict(min_margin=1e9, max_lift_torque=0, frames=0, slip=0.0, advance=0.0)
    total, c0 = cg(M)
    ob.set_pose({k: (0, 0) for k in ob.LEGS}); total, c_closed = cg(M)
    res['mass_g'] = round(total, 0); res['cg_closed'] = [round(x, 1) for x in c_closed]
    gt = -P['R_TIRE']
    prev = None
    for i in range(len(K) - 1):
        (la, a), (lb, b) = K[i], K[i + 1]
        for s in range(steps + 1):
            pose = lerp(a, b, s / steps); ob.set_pose(pose)
            feet = {k: foot(W, k) for k in ob.LEGS}
            ground = min(f.z for f in feet.values())
            if ground > gt - 3.0:
                prev = None; continue          # still on the tyres
            down = [k for k in ob.LEGS if feet[k].z < ground + 1.0]
            if len(down) < 3:
                continue
            tot, c = cg(M)
            poly = hull2d([(feet[k].x, feet[k].y) for k in down])
            mg = margin(poly, (c.x, c.y))
            if mg < res['min_margin']:
                res['min_margin'] = mg; res['min_margin_at'] = '%s -> %s t=%.2f feet=%s' % (la, lb, s / steps, down)
            # vertical foot loads (least-norm solution of force + 2 moment equations)
            A = np.array([[1.0] * len(down), [feet[k].x - c.x for k in down], [feet[k].y - c.y for k in down]])
            N = np.linalg.lstsq(A, np.array([tot * 9.81e-3, 0, 0]), rcond=None)[0]
            for k, n_ in zip(down, N):
                sx, sy = ob.LEGS[k]
                yaw = math.radians(-sx * sy * pose[k][0])
                ax = Vector((math.cos(yaw), math.sin(yaw)))                       # hinge direction in plan
                hp = Vector((sx * P['XW'], sy * P['YW']))
                r = Vector((feet[k].x, feet[k].y)) - hp
                lever = abs(r.x * ax.y - r.y * ax.x)                              # mm, perpendicular to the hinge line
                tq = n_ * lever / 1000.0
                if tq > res['max_lift_torque']:
                    res['max_lift_torque'] = tq; res['max_lift_torque_at'] = '%s -> %s leg %s load %.1f N lever %.0f mm' % (la, lb, k, n_, lever)
            if prev is not None and prev[0] == tuple(down):
                d = [(feet[k].x - prev[1][k].x, feet[k].y - prev[1][k].y) for k in down]
                mx = sum(x for x, _ in d) / len(d); my = sum(y for _, y in d) / len(d)
                res['slip'] = max(res['slip'], max(math.hypot(x - mx, y - my) for x, y in d))
                res['advance'] -= mx
            prev = (tuple(down), feet)
            res['frames'] += 1
    return res

def stops():
    W = World(); out = {}
    def hits(pose, a, b):
        ob.set_pose(pose)
        return any((a in x and b in y) or (a in y and b in x) for x, y in check(W, ['yaw_FL', 'lift_FL']))
    base = {k: (0, 0) for k in ob.LEGS}
    def at(y, l):
        p = dict(base); p['FL'] = (y, l); return p
    LM, YM = P['LIFT_MAX'], P['YAW_MAX']
    out['lift_open_free_at_max'] = not any(hits(at(y, LM), 'yoke', 'spar') for y in (0, 30, YM))
    out['lift_open_stop_at_max+3'] = all(hits(at(y, LM + 3.0), 'yoke', 'spar') for y in (0, 30, YM))
    out['lift_closed_stop_at_-1'] = hits(at(0, -1.0), 'petal_FL', 'pod_L')
    out['yaw_free_at_0_and_max'] = not hits(at(0, 90), 'yoke', 'pod') and not hits(at(YM, 90), 'yoke', 'pod')
    out['yaw_stop_at_-1.5'] = hits(at(-1.5, 90), 'yoke', 'pod')
    out['yaw_stop_at_max+1.5'] = hits(at(YM + 1.5, 90), 'yoke', 'pod')
    out['yaw_locked_when_closed(+3deg)'] = hits(at(3.0, 0), 'spar', 'pod')
    return out

def interlock():
    """Lowest lift angle at which each yaw angle is collision-free (firmware interlock table)."""
    yaws = list(range(0, int(P['YAW_MAX']) + 1, 6)); lifts = list(range(0, int(P['LIFT_MAX']) + 1, 3))
    _, _, rows = leg_map('FL', yaws, lifts)
    table = {}
    for j, y in enumerate(yaws):
        lo = None
        for l in reversed(lifts):
            if rows[l][j]:
                break
            lo = l
        table[y] = lo
    return table

def roll_check(step=3):
    """Turn the hanging core a full revolution inside the closed shell halves (same as the halves
    rolling around the core, either one alone or both). Returns hits and the smallest gap found."""
    from mathutils import Matrix
    ob.set_pose({k: (0, 0) for k in ob.LEGS}); ob.set_roll(0, 0)
    W = World()
    core = [o for o in W.objs if W.grp(o) == 'body']
    rest = [o for o in W.objs if W.grp(o) != 'body']
    hits = {}; gap = (1e9, None, None, None)
    for o in core:
        o.data.calc_loop_triangles()
    for ang in range(0, 360, step):
        Rm = Matrix.Rotation(math.radians(ang), 4, 'Y')
        for a_ in core:
            vs = [Rm @ (a_.matrix_world @ v.co) for v in a_.data.vertices]
            ta = BVHTree.FromPolygons(vs, [tuple(lt.vertices) for lt in a_.data.loop_triangles], epsilon=0.0)
            for b in rest:
                if skip(a_.name, b.name):
                    continue
                tb = W.tree(b, True)[0]
                if ta.overlap(tb):
                    hits.setdefault((a_.name, b.name), []).append(ang)
                elif ang % 15 == 0:
                    for v in vs[::3]:
                        r = tb.find_nearest(v, gap[0])
                        if r[0] is not None and r[3] < gap[0]:
                            gap = (r[3], a_.name, b.name, ang)
    return hits, gap

if __name__ == '__main__' and a[0] == 'roll':
    h, g = roll_check()
    print('roll sweep collisions:', len(h))
    for k, v in h.items():
        print('  ', k, 'angles', v[0], '..', v[-1], 'n', len(v))
    print('min gap %.2f mm  %s x %s at %s deg' % g)
    M = part_masses(); tot, c = cg(M)
    mp = sum(M[o.name][0] for o in meshes() if o['group'] == 'body')
    cp = sum(((o.matrix_world @ M[o.name][1]) * M[o.name][0] for o in meshes() if o['group'] == 'body'), Vector()) / mp
    print('total %.0f g cg %s | core %.0f g cg %s' % (tot, [round(x, 1) for x in c], mp, [round(x, 1) for x in cp]))
    for o in meshes():
        if o['group'] == 'body': print('   %-18s %6.1f g' % (o.name, M[o.name][0]))

if __name__ == '__main__' and a[0] == 'all':
    r = run_sequence(steps=20, verbose=False)
    n, bad = pair_grid()
    st = statics(); sp = stops(); il = interlock()
    W = World(); cl = {}
    for nm, (y, l) in (('closed', (0, 0)), ('mid-open', (0, 50)), ('spread', (P['YAW_HOME'], P['LIFT_SPREAD'])),
                       ('stand', (P['YAW_HOME'], P['LIFT_STAND'])), ('stand yaw min', (P['YAW_HOME'] - P['YAW_STRIDE'], P['LIFT_STAND'])),
                       ('stand yaw max', (P['YAW_HOME'] + P['YAW_STRIDE'], P['LIFT_STAND']))):
        pose = {k: (0, 0) for k in ob.LEGS}; pose['FL'] = (y, l); ob.set_pose(pose)
        d, pa, pb = clearance(W, ['yaw_FL', 'lift_FL'], step=4)
        cl[nm] = [round(d, 2), pa, pb]
    rep = dict(params={k: v for k, v in P.items()}, sequence_frames=r['frames'], sequence_collisions=r['collisions'],
               standing_body_clearance=max(p['body_clearance'] for p in r['phases']), pair_grid_poses=n, pair_grid_collisions=bad,
               statics={k: (round(v, 3) if isinstance(v, float) else v) for k, v in st.items()}, stops=sp, interlock_min_lift_for_yaw=il,
               min_clearance_mm=cl, fasteners=ob.FASTENERS, phases=r['phases'])
    json.dump(rep, open(os.path.join(HERE, 'sim_report.json'), 'w'), indent=1)
    for k in ('sequence_frames', 'standing_body_clearance', 'pair_grid_poses', 'statics', 'stops', 'interlock_min_lift_for_yaw', 'min_clearance_mm'):
        print(k, '=', rep[k])
    print('sequence collisions:', len(r['collisions']), r['collisions'][:5]); print('pair collisions:', len(bad))
