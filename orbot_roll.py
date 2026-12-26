"""Rolling dynamics: two shell halves turning about a hanging core (pendulum drive).

  blender -b orbot.blend --python orbot_roll.py -- params     mass properties from the model -> roll_params.json
  python3 orbot_roll.py [tune]                                 integrate the drive -> roll_traj.json, roll_report.json

Model (rolling without slip on a flat floor):
  thL, thR  absolute spin of the left / right half about the axle (+ = rolling forward)
  phi       core swing, + = keel forward of the axle
  v = R (thL' + thR') / 2          yaw' = R (thR' - thL') / W
  T = 1/2 M v^2 + 1/2 Iz yaw'^2 + 1/2 Ih (thL'^2 + thR'^2) + 1/2 C phi'^2 + m r cos(phi) v phi'
  V = -m g r cos(phi)
  each drive servo puts torque tau_i between its half and the core (speed of half relative to core = th_i' + phi')
Not modelled: side-to-side lean, tyre slip (only checked), gear backlash, floor bumps.
"""
import math, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
G = 9.81

# ------------------------------------------------------------------ mass properties (inside Blender)
def params_from_model():
    import bpy
    from mathutils import Vector
    sys.argv = sys.argv[:1] + ['--', 'none']
    sys.path.insert(0, HERE)
    import orbot_build as ob, orbot_sim as sim
    ob.set_pose({k: (0, 0) for k in ob.LEGS}); ob.set_roll(0, 0)
    M = sim.part_masses()
    acc = {g: dict(m=0.0, mc=Vector(), Iy=0.0, Iz=0.0) for g in ('core', 'L', 'R')}
    for o in sim.meshes():
        g, lc = M[o.name]
        c = o.matrix_world @ lc
        grp = o['group']
        key = 'core' if grp == 'body' else ('L' if (grp.endswith('L') and grp != 'half_R') else 'R')
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        k = 1.0 / 3.0 if o['kind'] == 'cots' else 1.0            # solid block vs thin printed shell
        sy = sum((v.x - c.x) ** 2 + (v.z - c.z) ** 2 for v in vs) / len(vs)
        sz = sum((v.x - c.x) ** 2 + (v.y - c.y) ** 2 for v in vs) / len(vs)
        a = acc[key]
        a['m'] += g; a['mc'] += c * g
        a['Iy'] += g * (c.x ** 2 + c.z ** 2 + k * sy)
        a['Iz'] += g * (c.x ** 2 + c.y ** 2 + k * sz)
    # fasteners and wiring (85 g in the statics model): 30 g per half, 25 g in the core
    for key, extra, rr in (('L', 30.0, 60.0), ('R', 30.0, 60.0), ('core', 25.0, 40.0)):
        acc[key]['m'] += extra; acc[key]['Iy'] += extra * rr ** 2; acc[key]['Iz'] += extra * rr ** 2
        if key == 'core':
            acc[key]['mc'] += Vector((0, 0, -40.0)) * extra
    core = acc['core']; cc = core['mc'] / core['m']
    p = dict(
        R=ob.P['R_TIRE'] / 1000, W=ob.P['TRACK'] / 1000,
        m=core['m'] / 1000, r=-cc.z / 1000, core_cg_x=cc.x / 1000,
        C=core['Iy'] * 1e-9,
        Ih=(acc['L']['Iy'] + acc['R']['Iy']) / 2 * 1e-9,
        m_half=(acc['L']['m'] + acc['R']['m']) / 2 / 1000,
        Iz=(acc['L']['Iz'] + acc['R']['Iz'] + core['Iz']) * 1e-9,
        gear=ob.P['RING_N'] / ob.P['PIN_N'],
        half_cg=[[round(x, 2) for x in acc[k]['mc'] / acc[k]['m']] for k in ('L', 'R')],
    )
    p['M'] = p['m'] + 2 * p['m_half']
    json.dump(p, open(os.path.join(HERE, 'roll_params.json'), 'w'), indent=1)
    print(json.dumps(p, indent=1))

# ------------------------------------------------------------------ servo and controller
SERVO = dict(name='ST3215-HS', stall=1.96, noload=106 * 2 * math.pi / 60)      # N m, rad/s at the horn
CTRL = dict(kw=6.0,         # velocity-loop gain at the ring, N m per rad/s
            k_phi=-6.0,     # rad/s of wheel speed per rad of core swing: slows the shell while the core swings ahead (damps the 0.5 Hz rocking)
            k_dphi=0.0,     # rad/s per rad/s of core swing rate (IMU gyro)
            accel=0.30,     # commanded acceleration limit, m/s^2
            kp_pos=1.3,     # final alignment, both halves together: must stay well under w0^2/|k_phi| or it fights the swing damping
            kp_spin=3.0,    # final alignment, counter-rotation
            spin_cap=0.38,  # rad/s of counter-rotation while aligning (3 rad/s of pirouette)
            washout=1.2,    # s: swing damping ignores the steady lean needed to hold speed
            crr=0.015, mu=0.7)

def envelope(p, w_rel):
    """Torque limits (lo, hi) at the ring for a relative speed w_rel (rad/s)."""
    ts = SERVO['stall'] * p['gear']; wn = SERVO['noload'] / p['gear']
    hi = ts * max(0.0, min(1.0, 1.0 - w_rel / wn))
    lo = -ts * max(0.0, min(1.0, 1.0 + w_rel / wn))
    return lo, hi

def script(t):
    """Driver commands: (forward speed m/s, yaw rate rad/s, mode)."""
    V = 0.30
    if t < 0.6:  return 0.0, 0.0, 'rest'
    if t < 2.6:  return 0.0, 3.1416, 'spin'           # look around: one full turn on the spot
    if t < 3.2:  return 0.0, 0.0, 'rest'
    if t < 6.2:  return V, 0.0, 'drive'
    if t < 9.0:  return V, 0.56, 'drive'              # arc left about 90 deg
    if t < 10.5: return V, 0.0, 'drive'
    if t < 12.3: return V, -0.56, 'drive'             # arc right
    if t < 13.3: return V, 0.0, 'drive'
    return 0.0, 0.0, 'park'                           # brake, then turn both halves legs-down

def simulate(p, ctrl=CTRL, T=30.0, dt=0.0005, fps=20, cmd=script, slope=0.0, record=True):
    R, W, M, m, r, C, Ih, Iz = (p[k] for k in ('R', 'W', 'M', 'm', 'r', 'C', 'Ih', 'Iz'))
    a11 = M * R * R / 4 + Iz * R * R / (W * W) + Ih
    a12 = M * R * R / 4 - Iz * R * R / (W * W)
    s = [0.0] * 6                      # thL, thR, phi, wL, wR, wphi
    x = y = yaw = 0.0
    vref = wref = 0.0                  # rate-limited commands
    park = None
    out = []; st = dict(max_phi=0.0, max_v=0.0, max_tau=0.0, max_mu=0.0, max_lat=0.0, max_tau_frac=0.0, sat_time=0.0)
    log = []
    tau = [0.0, 0.0]; philp = [0.0]; hold = dict(wc=[0.0, 0.0], fade=1.0, wcm=0.0, wdf=0.0)

    def torques(s, t):
        thL, thR, phi, wL, wR, wphi = s
        vc, yc, mode = cmd(t)
        rel = (thL + phi, thR + phi); wrel = (wL + wphi, wR + wphi)
        wc, fade = hold['wc'], hold['fade']
        d = fade * ctrl['k_phi'] * (phi - philp[0]) + ctrl['k_dphi'] * wphi      # slow the shell while the core swings ahead of its average
        res = []
        for i in (0, 1):
            tq = ctrl['kw'] * (wc[i] + d - wrel[i])
            lo, hi = envelope(p, wrel[i])
            res.append(max(lo, min(hi, tq)))
        return res

    def deriv(s, t):
        thL, thR, phi, wL, wR, wphi = s
        tL, tR = torques(s, t)
        v = R * (wL + wR) / 2
        b = m * r * R * math.cos(phi) / 2
        rr = ctrl['crr'] * M * G * R * math.tanh(v / 0.005) / 2 + M * G * R * math.sin(slope) / 2
        cor = m * r * R * math.sin(phi) * wphi * wphi / 2
        q = (tL - rr + cor, tR - rr + cor, tL + tR - m * G * r * math.sin(phi) - 0.002 * wphi)
        # solve [[a11,a12,b],[a12,a11,b],[b,b,C]] acc = q
        A = [[a11, a12, b, q[0]], [a12, a11, b, q[1]], [b, b, C, q[2]]]
        for i in range(3):
            pv = A[i][i]
            A[i] = [e / pv for e in A[i]]
            for j in range(3):
                if j != i:
                    f = A[j][i]
                    A[j] = [ej - f * ei for ej, ei in zip(A[j], A[i])]
        return [wL, wR, wphi, A[0][3], A[1][3], A[2][3]], (tL, tR)

    align_t = None
    n = int(T / dt); every = int(round(1.0 / fps / dt)); settle_t = None; stop_t = None
    for k in range(n + 1):
        t = k * dt
        vc, yc, mode = cmd(t)
        dv = ctrl['accel'] * dt
        vref += max(-dv, min(dv, vc - vref))
        dw = 3.0 * dt
        wref += max(-dw, min(dw, yc - wref))
        philp[0] += (s[2] - philp[0]) * dt / ctrl['washout']
        if mode == 'park' and stop_t is None:
            stop_t = t
        if mode == 'park' and park is None and abs(vref) < 1e-6 and abs(R * (s[3] + s[4]) / 2) < 0.01:
            # stopped: now turn each half to a whole turn relative to the core (legs down, seams level),
            # choosing the pair of targets that needs the least counter-rotation
            tp = 2 * math.pi; rl, rr_ = s[0] + s[2], s[1] + s[2]
            nd = round((rr_ - rl) / tp)
            kk = round(((rl + rr_) / 2 - nd * math.pi) / tp)
            park = [kk * tp, (kk + nd) * tp]; align_t = t
        if park is not None:
            eL, eR = park[0] - (s[0] + s[2]), park[1] - (s[1] + s[2])
            wcm = max(-1.5, min(1.5, ctrl['kp_pos'] * (eL + eR) / 2))                               # both halves together: creep
            wdf = max(-ctrl['spin_cap'], min(ctrl['spin_cap'], ctrl['kp_spin'] * (eR - eL) / 2))    # opposite: pirouette
            lim = ctrl['accel'] / R * dt; hold['wcm'] += max(-lim, min(lim, wcm - hold['wcm']))
            lim = 3.0 * W / (2 * R) * dt; hold['wdf'] += max(-lim, min(lim, wdf - hold['wdf']))
            hold['wc'] = [hold['wcm'] - hold['wdf'], hold['wcm'] + hold['wdf']]
            hold['fade'] = min(1.0, abs(s[5]) / 0.2 + abs(eL + eR) / 0.6)     # let go of swing damping once nearly parked, or floor drag leaves an offset
        else:
            hold['wc'] = [(vref - wref * W / 2) / R, (vref + wref * W / 2) / R]
        d1, tq = deriv(s, t)
        if record and k % every == 0:
            out.append(dict(t=round(t, 3), x=x, y=y, yaw=yaw, phi=s[2], thL=s[0], thR=s[1], v=R * (s[3] + s[4]) / 2, tauL=tq[0], tauR=tq[1], mode=mode))
        # checks
        v = R * (s[3] + s[4]) / 2; wy = R * (s[4] - s[3]) / W
        st['max_phi'] = max(st['max_phi'], abs(s[2])); st['max_v'] = max(st['max_v'], abs(v))
        st['max_lat'] = max(st['max_lat'], abs(v * wy))
        for i in (0, 1):
            F = (tq[i] - Ih * d1[3 + i]) / R
            st['max_mu'] = max(st['max_mu'], abs(F) / (M * G / 2))
            st['max_tau'] = max(st['max_tau'], abs(tq[i]))
            lo, hi = envelope(p, s[3 + i] + s[5])
            if tq[i] >= hi - 1e-9 or tq[i] <= lo + 1e-9:
                st['sat_time'] += dt / 2
        if park is not None:
            err = max(abs(park[i] - (s[i] + s[2])) for i in (0, 1))
            quiet = err < math.radians(1.0) and abs(v) < 0.003 and abs(s[5]) < 0.05
            if quiet and settle_t is None: settle_t = t
            if not quiet: settle_t = None
        # RK4
        d2, _ = deriv([a + b * dt / 2 for a, b in zip(s, d1)], t + dt / 2)
        d3, _ = deriv([a + b * dt / 2 for a, b in zip(s, d2)], t + dt / 2)
        d4, _ = deriv([a + b * dt for a, b in zip(s, d3)], t + dt)
        s = [a + dt * (b1 + 2 * b2 + 2 * b3 + b4) / 6 for a, b1, b2, b3, b4 in zip(s, d1, d2, d3, d4)]
        x += v * math.cos(yaw) * dt; y += v * math.sin(yaw) * dt; yaw += wy * dt
    st['park_error_deg'] = None if park is None else [round(math.degrees(park[i] - (s[i] + s[2])), 2) for i in (0, 1)]
    st['final_phi_deg'] = round(math.degrees(s[2]), 2)
    st['brake_to_settled_s'] = None if (settle_t is None or stop_t is None) else round(settle_t - stop_t, 2)
    st['settled_at_s'] = settle_t; st['align_start_s'] = align_t
    st['end'] = dict(x=x, y=y, yaw=yaw, thL=s[0], thR=s[1], phi=s[2])
    return out, st

def report(p):
    traj, st = simulate(p)
    ts = SERVO['stall'] * p['gear']; wn = SERVO['noload'] / p['gear']
    mr = p['m'] * p['r']
    slope = math.degrees(math.asin(min(1.0, mr / (p['M'] * p['R']))))
    # top speed on the flat: rolling resistance vs servo speed-torque line
    trr = CTRL['crr'] * p['M'] * G * p['R'] / 2
    vtop = wn * (1 - trr / ts) * p['R']
    lat_limit = G * (p['W'] / 2) / (p['R'] - 0.0)      # lateral acceleration that lifts one tyre (CG taken at axle height: conservative)
    rep = dict(
        servo=SERVO, gear_ratio=round(p['gear'], 3), mass_kg=round(p['M'], 3), core_mass_kg=round(p['m'], 3), core_cg_below_axle_mm=round(p['r'] * 1000, 1),
        pendulum_torque_max_Nm=round(mr * G, 3), ring_stall_torque_Nm=round(ts, 2),
        top_speed_m_s=round(vtop, 3), max_slope_deg=round(slope, 1), max_accel_m_s2=round(mr * G / (p['M'] * p['R'] + p['Ih'] * 2 / p['R']), 2),
        run=dict(peak_speed_m_s=round(st['max_v'], 3), peak_core_swing_deg=round(math.degrees(st['max_phi']), 1),
                 peak_ring_torque_Nm=round(st['max_tau'], 3), peak_torque_fraction_of_stall=round(st['max_tau'] / ts, 3),
                 time_at_torque_limit_s=round(st['sat_time'], 2),
                 friction_needed=round(st['max_mu'], 3), friction_available=CTRL['mu'],
                 peak_lateral_accel_m_s2=round(st['max_lat'], 3), lateral_accel_limit_m_s2=round(lat_limit, 2),
                 park_error_deg=st['park_error_deg'], final_core_swing_deg=st['final_phi_deg'],
                 brake_to_settled_s=st['brake_to_settled_s'], settled_at_s=st['settled_at_s'], align_start_s=st['align_start_s'],
                 distance_m=round(sum(math.hypot(traj[i + 1]['x'] - traj[i]['x'], traj[i + 1]['y'] - traj[i]['y']) for i in range(len(traj) - 1)), 2),
                 heading_change_deg=round(math.degrees(st['end']['yaw']), 1),
                 shell_turns=[round(st['end']['thL'] / (2 * math.pi), 2), round(st['end']['thR'] / (2 * math.pi), 2)]),
        controller=CTRL)
    json.dump(traj, open(os.path.join(HERE, 'roll_traj.json'), 'w'))
    json.dump(rep, open(os.path.join(HERE, 'roll_report.json'), 'w'), indent=1)
    return traj, rep

def tune(p):
    """Pick swing-damping gains: shortest brake-to-settled time with the smallest swing."""
    best = None
    for kphi in (0.0, -3.0, -4.4, -6.0):
        for kd in (0.6, 0.9, 1.3):
            c = dict(CTRL, k_phi=kphi, kp_pos=kd)
            _, st = simulate(p, c, record=False, dt=0.001, T=26.0)
            s = st['brake_to_settled_s']
            score = (s if s is not None else 99.0) + math.degrees(st['max_phi']) / 30.0
            print('k_phi %.1f k_dphi %.1f  settle %s  swing %.1f deg  park err %s' % (kphi, kd, s, math.degrees(st['max_phi']), st['park_error_deg']))
            if best is None or score < best[0]:
                best = (score, kphi, kd)
    print('BEST', best)

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if 'params' in args:
        params_from_model()
    else:
        p = json.load(open(os.path.join(HERE, 'roll_params.json')))
        if 'tune' in args:
            tune(p)
        else:
            _, rep = report(p)
            print(json.dumps({k: v for k, v in rep.items() if k != 'controller'}, indent=1))
