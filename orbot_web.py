"""Export the digital twin for the web page.
  blender -b orbot.blend --python orbot_web.py
Writes web/models/orbot.glb (every part a named node, joint empties kept), web/data/parts.json (catalog + per-part data),
web/data/motion.json (the simulated roll and the verified unfold / walk / fold, frame by frame), web/data/parts.csv, web/stl/*.stl
"""
import bpy, sys, os, math, json, csv
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = sys.argv[:1] + ['--', 'none']
sys.path.insert(0, HERE)
import orbot_build as ob, orbot_sim as sim
P = ob.P
WEB = os.path.join(HERE, 'web')
for d in ('models', 'data', 'stl', 'media', 'vendor'):
    os.makedirs(os.path.join(WEB, d), exist_ok=True)

# ---------------------------------------------------------------- catalog: one entry per part design
PETG = 'Hyper PLA (or PLA+, PETG)'; TPU = 'PETG'   # PLA+ is the default print material; PETG where heat or impact matter
CAT = {
    'petal':   dict(label='Petal shell', cls='print', material=PETG, process='3D print, 0.2 mm, shell side up on tree supports', note='Outer skin and foot. Two as drawn, two mirrored. Bolts to the spar flange with three M3 screws.'),
    'badge':   dict(label='Petal ring inlay', cls='print', material='PLA, orange', process='3D print flat, press fit', note='Second-colour ring so the roll reads from across the room.'),
    'spar':    dict(label='Leg spar', cls='print', material=PETG, process='3D print on its side, 4 walls, 40% fill', note='Carries the petal from the lift-servo horn. Its elbow passes through the fender window when the petal is closed.'),
    'yoke':    dict(label='Yaw yoke', cls='print', material=PETG, process='3D print, 4 walls, 40% fill', note='Hangs from the yaw-servo horn and carries the lift servo. Its tab rides in the pylon slot: that slot is the yaw hard stop.'),
    'pod':     dict(label='Half shell (fender, belly, pylon)', cls='print', material=PETG, process='3D print, fender face down', note='The structure of one rolling half: fender wall, belly skin, tyre flange and the pylon that holds two yaw servos. One as drawn, one mirrored.'),
    'tire':    dict(label='Tyre ring with internal gear', cls='print', material=TPU, process='3D print as a ring', note='Runs on four bearings in its groove, held by a twist-lock lip. 154-tooth internal ring, module 1.5. Bolts to the fender flange.'),
    'tread':   dict(label='Tread band, angled grooves', cls='print', material='TPU 95A', process='3D print as a ring, stretch over the tyre ring', note='45 degree slots through a 1 mm band, black ring showing through. Left and right are mirror images, so the pair reads as a chevron and shows which half is turning which way.'),
    'head':    dict(label='Half head', cls='print', material=PETG, process='3D print, flat face down', note='Two mirror halves. Each swings 210 degrees round the front on its own micro servo and they close on the centre line into one head. Stows above the yaw servos when the ball is closed.'),
    'neck':    dict(label='Neck', cls='print', material=PETG, process='3D print, flat side down', note='A slim low link at the pivot (it has to pass under the shell and beside the fender) rising into a rounded neck that runs into the underside of the half head.'),
    'visor':   dict(label='Visor', cls='print', material='PLA, black', process='3D print, press fit', note='Black band across the face. Room behind it for a distance sensor.'),
    'eye':     dict(label='Eye lens', cls='print', material='PLA, orange, over a 3 mm LED', process='3D print', note='One per half.'),
    'headservo': dict(label='Micro servo, metal gear (head)', cls='buy', material='MG90S class, 22.8 x 12.4 x 28 mm, 5 V', process='buy', note='One per half. Fed from 12 V through a small 5 V regulator in each half.'),
    'headcowl': dict(label='Head-servo cowl', cls='print', material=PETG, process='3D print', note='Encloses the micro servo and its shelf. Its outer face follows the inside of the shell, so it fills the space and nothing bare shows.'),
    'sternum': dict(label='Sternum strip', cls='print', material=PETG, process='3D print flat', note='Rounded strip down the middle of each inner face, over the place where the two yaw servos meet.'),
    'marking': dict(label='Stencilled marking', cls='print', material='paint through a stencil, or cut vinyl', process='stencil', note='VERTLE // SN: 0001 and a dot-matrix block, on the front left and rear right petals.'),
    'headmount': dict(label='Head-servo shelf', cls='print', material=PETG, process='3D print', note='Screws to the fender.'),
    'tailweight': dict(label='Tail weight', cls='cut', material='mild steel, 22 mm disc, 8 mm', process='saw or laser cut', note='Balances the head and its servo so each half stays even about the axle while rolling.'),
    'thigh':   dict(label='Thigh panel', cls='print', material=PETG, process='3D print flat', note='Body panel on the upper spar. Thickens it outward only, so the inner edge still clears the belly rim.'),
    'shin':    dict(label='Shin panel', cls='print', material=PETG, process='3D print flat', note='Body panel on the lower spar, down to the ankle.'),
    'shield':  dict(label='Shoulder shield', cls='print', material=PETG, process='3D print', note='Rides on the yoke and covers the yaw and lift servos from outside and from the front.'),
    'spine':   dict(label='Spine plate', cls='print', material=PETG, process='3D print flat, 100% fill', note='The hanging core is built on this plate: bearing ears, drive-servo windows, keel bolts.'),
    'tray':    dict(label='Battery tray', cls='print', material=PETG, process='3D print', note='Holds the battery under the axle.'),
    'pinion':  dict(label='Drive pinion, 40 tooth', cls='print', material='PETG or nylon', process='3D print, 100% fill', note='Module 1.5. Screws to the drive-servo horn.'),
    'servo_leg':   dict(label='ST3215 bus servo (legs)', cls='buy', material='Waveshare ST3215, 12 V, 30 kg.cm, 45 rpm', process='buy', note='Four yaw, four lift. 45.2 x 24.7 x 35 mm, serial bus, position feedback.'),
    'servo_drive': dict(label='ST3215-HS bus servo (drive)', cls='buy', material='Waveshare ST3215-HS, 12 V, 20 kg.cm, 106 rpm', process='buy', note='Wheel mode. One per rolling half. Same case as the leg servo.'),
    'horn':    dict(label='Servo horn, 25 mm metal', cls='buy', material='comes with each servo', process='buy', note='Four M3 on a 14 mm circle.'),
    'idler':   dict(label='Servo rear idler horn', cls='buy', material='comes with each servo', process='buy', note='Supports the yoke on the back of the yaw servo.'),
    'bearing': dict(label='625-2RS ball bearing', cls='buy', material='5 x 16 x 5 mm', process='buy', note='Eight carry the two tyre rings on the spine ears.'),
    'bearing_bolt': dict(label='Bearing axle, M5 x 30', cls='buy', material='button screw and nyloc nut', process='buy', note='One through each spine ear, a bearing each side.'),
    'battery': dict(label='Battery, 3S LiPo 2200 mAh', cls='buy', material='about 105 x 34 x 24 mm, XT60', process='buy', note='Sits low in the core; part of the pendulum weight. Its balance lead plugs into the protection board.'),
    'controller': dict(label='Servo driver board with ESP32', cls='buy', material='Waveshare serial bus servo driver', process='buy', note='Servo bus on GPIO 18 and 19, display and accelerometer on I2C (GPIO 21, 22), head servo signal from the RGB port (GPIO 23): numbers from the firmware Waveshare publishes for this board.'),
    'imu':     dict(label='Accelerometer and gyro (IMU)', cls='buy', material='MPU6050 breakout, 21 x 16 mm, I2C', process='buy', note='Sits flat on the spine near the axle. Tells the controller how far the core is swinging and which way is down: used to damp the rocking when rolling and to know when the legs are underneath.'),
    'hub':     dict(label='Axle hub', cls='print', material=PETG, process='3D print, bore upright', note='One each side of the spine, on the axle line. Holds the slip ring with a set screw; a slot lets its fixed leads out along the spine. Three long screws clamp both hubs through the spine.'),
    'bms':     dict(label='Battery protection and balance board, 3S', cls='buy', material='3S 12.6 V BMS with balance, 10 A or more', process='buy', note='Between the battery and everything else. It lets the pack be charged at 12.6 V through the charge socket and stops over-discharge.'),
    'powerboard': dict(label='Electronic power switch', cls='buy', material='MOSFET switch board, 16 A or more, with pads for an outside switch', process='buy', note='Carries the full current. The small slide switch only tells it on or off.'),
    'switch':  dict(label='Slide switch, miniature', cls='buy', material='SS12D00 or SS12F15, under 4 mm thick', process='buy', note='Sits in a notch at the top of the spine rim, in the gap between the tyres. The core always hangs upright, so the switch is always at the top.'),
    'switchtab': dict(label='Switch finger tab', cls='print', material=PETG, process='3D print flat', note='Presses onto the slide switch lever and stands up between the tyres, 2.5 mm below the tread, so a fingertip can slide it.'),
    'jack':    dict(label='Charge socket', cls='buy', material='5.5 x 2.1 mm panel socket', process='buy', note='In the left half, inside the rear leg bay: open the rear left petal to reach it. Wired to the 12 V line, so charging current goes through the slip ring to the protection board.'),
    'ubec':    dict(label='5 V regulator', cls='buy', material='UBEC, 3 A', process='buy', note='One in each half, stuck to the fender above the pylon. Feeds the head servo and the eye LED.'),
    'keel':    dict(label='Steel keel stack', cls='cut', material='mild steel, 3 x 3 mm plates each side', process='laser cut', note='Ballast as low as it will go. Six plates in all, clamped through the spine with three M4 screws.'),
    'slipring': dict(label='Capsule slip ring, 12.5 mm, 6 wire', cls='buy', material='2 A per circuit', process='buy', note='Carries 12 V, the servo bus and the head signal from the core into each rolling half. Held in an axle hub.'),
}
def type_of(n):
    if n.startswith('mark_'): return 'marking'
    if n.startswith('head_cowl'): return 'headcowl'
    if n.startswith('sternum'): return 'sternum'
    if n.startswith('head_servo'): return 'headservo'
    if n.startswith('head_mount'): return 'headmount'
    if n.startswith('tail_weight'): return 'tailweight'
    if n.startswith('spar_thigh'): return 'thigh'
    if n.startswith('spar_shin'): return 'shin'
    if n.endswith('_idler'): return 'idler'
    if n.endswith('_horn'): return 'horn'
    if n.startswith('drive_servo'): return 'servo_drive'
    if n.startswith('yaw_servo') or n.startswith('lift_servo'): return 'servo_leg'
    if n.startswith('bearing_bolt'): return 'bearing_bolt'
    if n.startswith('axle_hub'): return 'hub'
    if n.startswith('switch_tab'): return 'switchtab'
    if n.startswith('charge_jack'): return 'jack'
    for k in ('bms', 'powerboard', 'switch', 'ubec'):
        if n.startswith(k): return k
    for k in ('head', 'neck', 'visor', 'eye', 'shield', 'petal', 'badge', 'spar', 'yoke', 'pod', 'tread', 'tire', 'spine', 'tray', 'pinion', 'bearing', 'battery', 'controller', 'imu', 'keel', 'slipring'):
        if n.startswith(k): return k
    raise KeyError(n)
ROLE = {'yaw_servo': 'yaw servo', 'lift_servo': 'lift servo', 'drive_servo': 'drive servo'}
LEGNAME = {'FL': 'front left', 'FR': 'front right', 'RL': 'rear left', 'RR': 'rear right', 'L': 'left', 'R': 'right'}

ob.set_pose({k: (0, 0) for k in ob.LEGS}); ob.set_roll(0, 0)
M = sim.part_masses()
parts = []
for o in sim.meshes():
    t = type_of(o.name)
    vs = [o.matrix_world @ v.co for v in o.data.vertices]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs))); hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    suf = next((s for s in ('FL', 'FR', 'RL', 'RR') if ('_' + s) in o.name), None) or ('L' if (o.name.endswith('_L') or '_L_' in o.name) else 'R' if (o.name.endswith('_R') or '_R_' in o.name) else '')
    role = next((v for k, v in ROLE.items() if o.name.startswith(k)), '')
    parts.append(dict(id=o.name, type=t, group=o['group'], where=LEGNAME.get(suf, ''), role=role, mass_g=round(M[o.name][0], 1),
                      dims=sorted([round(x, 1) for x in (hi - lo)], reverse=True), center=[round(x, 2) for x in (lo + hi) / 2]))
types = {}
for t, c in CAT.items():
    mine = [p for p in parts if p['type'] == t]
    if not mine:
        continue
    each = max(p['mass_g'] for p in mine)
    e = dict(c); e.update(qty=len(mine), each_g=round(each, 1), dims=mine[0]['dims'], ids=[p['id'] for p in mine])
    if t in ('horn', 'idler'):
        e['each_g'] = 0.0; e['mass_note'] = 'counted in the servo'
    if t == 'servo_leg' or t == 'servo_drive':
        e['each_g'] = 55.0
    if t == 'headservo':
        e['each_g'] = 14.0
    types[t] = e

# printed-part STL files (draft: not all watertight yet)
def stl_for(t):
    return {'petal': ['petal_FL', 'petal_FR'], 'badge': ['badge_FL'], 'spar': ['spar_FL', 'spar_FR'], 'yoke': ['yoke_FL', 'yoke_FR'], 'pod': ['pod_L', 'pod_R'],
            'tire': ['tire_L'], 'tread': ['tread_L', 'tread_R'], 'head': ['head_L', 'head_R'], 'neck': ['neck_L', 'neck_R'], 'visor': ['visor_L'], 'thigh': ['spar_thigh_FL', 'spar_thigh_FR'], 'shin': ['spar_shin_FL', 'spar_shin_FR'], 'shield': ['shield_FL', 'shield_FR'], 'headmount': ['head_mount_L', 'head_mount_R'], 'headcowl': ['head_cowl_L', 'head_cowl_R'], 'sternum': ['sternum_L'], 'spine': ['spine'], 'tray': ['tray'], 'pinion': ['pinion_L'], 'keel': ['keel_L']}.get(t, [])
for t, e in types.items():
    files = []
    for n in stl_for(t):
        o = bpy.data.objects[n]
        for x in bpy.context.selected_objects: x.select_set(False)
        o.select_set(True); bpy.context.view_layer.objects.active = o
        fp = os.path.join(WEB, 'stl', n + '.stl')
        bpy.ops.wm.stl_export(filepath=fp, export_selected_objects=True, global_scale=1.0)
        files.append('stl/' + n + '.stl')
    if files:
        e['files'] = files

fasteners = json.load(open(os.path.join(HERE, 'fasteners.json')))      # written when the model is built (ob.FASTENERS is empty when only the .blend is loaded)
tot = sum(p['mass_g'] for p in parts) + 85.0
rep = json.load(open(os.path.join(HERE, 'sim_report.json'))); roll = json.load(open(os.path.join(HERE, 'roll_report.json')))
facts = dict(diameter_mm=2 * P['R_TIRE'], mass_g=round(tot), parts=len(parts), designs=len(types), servos=12, head_swing=P['HEAD_SWING'], head_pivot=list(P['HEAD_P']),
             top_speed=roll['top_speed_m_s'], slope=roll['max_slope_deg'], clearance=rep['standing_body_clearance'],
             lift_max=P['LIFT_MAX'], yaw_max=P['YAW_MAX'], lift_torque=rep['statics']['max_lift_torque'], margin=rep['statics']['min_margin'],
             interlock=rep['interlock_min_lift_for_yaw'], collisions=len(rep['sequence_collisions']), frames=rep['sequence_frames'], roll_run=roll['run'])
json.dump(dict(parts=parts, types=types, fasteners=fasteners, facts=facts,
               joints=dict(XW=P['XW'], YW=P['YW'], ZH=P['ZH'], R=P['R_TIRE'], legs={k: list(v) for k, v in ob.LEGS.items()})),
          open(os.path.join(WEB, 'data', 'parts.json'), 'w'), indent=1)
with open(os.path.join(WEB, 'data', 'parts.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['qty', 'part', 'how it is made', 'material or spec', 'size mm', 'mass each g', 'note'])
    for t, e in types.items():
        w.writerow([e['qty'], e['label'], e['process'], e['material'], ' x '.join('%g' % d for d in e['dims']), e['each_g'], e['note']])
    for x in fasteners:
        w.writerow([x['qty'], x['spec'], 'buy', '', '', '', x['joint']])

# ---------------------------------------------------------------- motion: same frames as the film
meta = json.load(open(os.path.join(HERE, 'frames_meta.json')))
a = bpy.data.libraries.load(os.path.join(HERE, 'vertle_anim.blend'), link=False)   # only to confirm it exists
traj = json.load(open(os.path.join(HERE, 'roll_traj.json')))
gt = P['R_TIRE']; frames = []
n_roll = meta['n_roll']
for s in traj[:n_roll]:
    frames.append(dict(ph=meta['frames'][len(frames)]['phase'], x=round(s['x'] * 1000, 1), y=round(s['y'] * 1000, 1), z=gt, yaw=round(s['yaw'], 4),
                       pitch=round(-s['phi'], 4), hl=round(s['thL'] + s['phi'], 4), hr=round(s['thR'] + s['phi'], 4), v=round(s['v'], 3), phi=round(math.degrees(s['phi']), 1)))
last = frames[-1]
W = sim.World(); K = sim.timeline(); STEPS = 5
bx = 0.0; prev = None
for i in range(len(K) - 1):
    pa, pb = K[i][1], K[i + 1][1]
    for s in range(STEPS + (1 if i == len(K) - 2 else 0)):
        pose = sim.lerp(pa, pb, s / STEPS); ob.set_pose(pose)
        feet = {k: sim.foot(W, k) for k in ob.LEGS}
        ground = min(-gt, min(f.z for f in feet.values()))
        down = tuple(k for k in ob.LEGS if feet[k].z < ground + 1.0) if ground < -gt - 0.5 else ()
        if prev and prev[0] == down and len(down) >= 3:
            bx -= sum(feet[k].x - prev[1][k].x for k in down) / len(down)
        prev = (down, feet)
        frames.append(dict(ph='legs', label=K[i + 1][0], x=round(last['x'] + math.cos(last['yaw']) * bx, 1), y=round(last['y'] + math.sin(last['yaw']) * bx, 1), z=round(-ground, 2),
                           yaw=last['yaw'], pitch=0, hl=last['hl'], hr=last['hr'], v=0, phi=0,
                           pose={k: [round(v, 2) for v in pose[k]] for k in pose}))
json.dump(dict(fps=20, n_roll=n_roll, frames=frames,
               poses=dict(closed={k: [0, 0] for k in ob.LEGS})), open(os.path.join(WEB, 'data', 'motion.json'), 'w'))

# ---------------------------------------------------------------- GLB
ob.set_pose({k: (0, 0) for k in ob.LEGS}); ob.set_roll(0, 0)
for o in sim.meshes():
    me = o.data
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(32))
    o['type'] = type_of(o.name)
for o in bpy.data.objects:
    o.select_set(o.name == 'orbot' or o.parent is not None)
bpy.ops.export_scene.gltf(filepath=os.path.join(WEB, 'models', 'orbot.glb'), export_format='GLB', use_selection=True, export_yup=True,
                          export_extras=True, export_apply=False, export_cameras=False, export_lights=False, export_animations=False)
print('WEB parts', len(parts), 'designs', len(types), 'frames', len(frames), 'mass', round(tot), 'glb MB', round(os.path.getsize(os.path.join(WEB, 'models', 'orbot.glb')) / 1e6, 2))
