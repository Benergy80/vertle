"""Check every STL in stl/ and write stl/README.md: the components, how each is made, and where to buy the rest.
  python3 stl_readme.py     (after: blender -b orbot.blend --python orbot_export.py)"""
import json, os, urllib.parse
import trimesh
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, 'stl')
idx = json.load(open(os.path.join(S, 'index.json'))); data = json.load(open(os.path.join(H, 'web', 'data', 'parts.json')))
T = data['types']
def type_of(n):
    for pre, t in (('axle_hub', 'hub'), ('switch_tab', 'switchtab'), ('head_servo', 'headservo'), ('head_mount', 'headmount'), ('head_cowl', 'headcowl'), ('sternum', 'sternum'), ('tail_weight', 'tailweight'),
                   ('spar_thigh', 'thigh'), ('spar_shin', 'shin'), ('badge', 'badge'), ('petal', 'petal'), ('spar', 'spar'), ('yoke', 'yoke'), ('shield', 'shield'),
                   ('pod', 'pod'), ('tread', 'tread'), ('tire', 'tire'), ('spine', 'spine'), ('tray', 'tray'), ('pinion', 'pinion'), ('head', 'head'), ('visor', 'visor'),
                   ('eye', 'eye'), ('neck', 'neck'), ('keel', 'keel')):
        if n.startswith(pre): return t
SIDE = {'FL': 'as drawn: front left and rear right', 'FR': 'mirror: front right and rear left', 'L': 'left', 'R': 'right'}
rows = []; bad = []
def heal(path):
    """Weld the seams Blender leaves, then fuse overlapping closed bodies into one. Writes the file back only if the result is one closed body."""
    m = trimesh.load(path, force='mesh'); m.merge_vertices(digits_vertex=3); m.update_faces(m.nondegenerate_faces()); m.update_faces(m.unique_faces()); m.remove_unreferenced_vertices()
    bs = [b for b in m.split(only_watertight=False) if len(b.faces) >= 4]
    if len(bs) > 1 and all(b.is_watertight for b in bs):
        for b in bs:
            if b.volume < 0: b.invert()
        m = trimesh.boolean.union(bs, engine='manifold')
    elif len(bs) == 1: m = bs[0]
    if not m.is_watertight: trimesh.repair.fill_holes(m)
    if not (m.is_watertight and len(m.split(only_watertight=False)) == 1):
        try:
            import pymeshfix, numpy as np
            f = pymeshfix.MeshFix(np.asarray(m.vertices), np.asarray(m.faces)); f.repair(joincomp=True, remove_smallest_components=False)
            r = trimesh.Trimesh(f.points, f.faces)
            d = trimesh.proximity.closest_point(r, m.sample(4000))[1].max()          # the repaired skin must still be the same shape
            if r.is_watertight and d < 0.08 and abs(abs(r.volume) / max(abs(m.volume), 1) - 1) < 0.03: m = r
        except ImportError: pass
    ok = bool(m.is_watertight) and len(m.split(only_watertight=False)) == 1
    if ok:
        trimesh.repair.fix_normals(m); m.export(path)
    return ok
for n in sorted(idx, key=lambda k: (type_of(k), k)):
    healed = heal(os.path.join(S, n + '.stl'))
    m = trimesh.load(os.path.join(S, n + '.stl'), force='mesh'); m.merge_vertices(digits_vertex=3)
    bodies = len(m.split(only_watertight=False)) if len(m.faces) < 200000 else 1
    two = n.startswith('spar_thigh') and bodies == 2 and all(b.is_watertight for b in m.split(only_watertight=False))     # thigh cowl and knee plate: two separate pieces in one file
    ok = (bool(m.is_watertight) and bodies == 1) or two
    if not ok: bad.append(n)
    e = T[type_of(n)]; suf = n.rsplit('_', 1)[-1]
    ext = m.extents
    rows.append('| `%s.stl` | %s | %d | %s | %s | %.0f x %.0f x %.0f | %s |' % (
        n, e['label'] + (' (%s)' % SIDE[suf] if suf in SIDE and idx[n]['qty'] < e['qty'] else ''), idx[n]['qty'], e['material'], e['process'],
        *sorted(ext, reverse=True), 'yes, 2 pieces' if two else 'yes' if ok else ('no: %d bodies' % bodies if bodies > 1 else 'no: open edges')))
az = lambda q: 'https://www.amazon.com/s?k=' + urllib.parse.quote_plus(q)
BUY = [
    (8, 'Waveshare ST3215 serial bus servo, 12 V, 30 kg.cm (legs)', '[listing](https://www.amazon.com/waveshare-Servo-ST3215-Serial-Bus/dp/B0B6P9271Q) or [this one](https://www.amazon.com/waveshare-Precision-Programmable-Magnetic-Switchable/dp/B0CFY52HVV)', 'Four yaw, four lift. Buy the 12 V version.'),
    (2, 'Waveshare ST3215-HS serial bus servo, 12 V, 20 kg.cm, 106 rpm (drive)', '[listing](https://www.amazon.com/Waveshare-Precision-Magnetic-Feedback-Switchable/dp/B0CDC587BQ)', 'Same case as the ST3215; the fast one.'),
    (1, 'Waveshare ESP32 servo driver expansion board', '[listing](https://www.amazon.com/waveshare-Expansion-Bluetooth-Controlling-Simultaneously/dp/B0CFY34BX5)', 'One bus for all ten servos. Or the larger [general driver board for robots](https://www.amazon.com/Waveshare-Peripheral-Interfaces-Communications-Compatible/dp/B0BTYY43DM), which has a tilt sensor built in.'),
    (1, 'Tilt sensor (IMU), MPU6050 or similar', '[search](%s)' % az('MPU6050 module'), 'Not needed with the general driver board.'),
    (2, 'Micro servo, metal gear, MG90S class', '[search](%s)' % az('MG90S metal gear micro servo'), 'One per half, for the head.'),
    (2, 'Capsule slip ring, 12.5 mm, 6 wire, 2 A', '[search](%s)' % az('capsule slip ring 12.5mm 6 wire 2A'), 'Carries power and signal into each rolling half.'),
    (2, '5 V step-down regulator (UBEC), 3 A', '[search](%s)' % az('5V 3A UBEC step down'), 'One in each half for the head servo and eye LED.'),
    (1, '3S LiPo battery, 2200 mAh, about 105 x 34 x 24 mm, XT60', '[search](%s)' % az('3S 2200mAh lipo XT60'), 'Check the size before buying: the tray is 105 x 34 x 24 mm.'),
    (1, '3S battery protection board with balance, 12.6 V, 10 A or more', '[search](%s)' % az('3S 12.6V BMS balance 10A lithium protection board'), 'Lets the pack charge through the socket and stops over-discharge.'),
    (1, 'Electronic power switch board (MOSFET), 16 A or more, with pads for an outside switch', '[search](%s)' % az('Pololu big MOSFET slide switch reverse voltage protection'), 'Carries the current; the miniature slide switch controls it.'),
    (1, 'Miniature slide switch, SS12D00 or SS12F15', '[search](%s)' % az('SS12D00 mini slide switch'), 'Sits in the notch at the top of the spine rim.'),
    (1, 'DC panel socket, 5.5 x 2.1 mm', '[search](%s)' % az('5.5 x 2.1mm DC panel mount socket'), 'The charge socket, in the left half.'),
    (1, 'Charger for 3S lithium packs, 12.6 V, 1 to 2 A, 5.5 x 2.1 mm plug', '[search](%s)' % az('12.6V 2A 3S lithium battery charger 5.5 2.1'), 'Plugs into the charge socket.'),
    (1, 'XT60 pigtail and a 5.5 x 2.1 mm plug pigtail', '[search](%s)' % az('XT60 pigtail 16AWG'), 'Battery to protection board, switch board to driver board.'),
    (8, '625-2RS ball bearing, 5 x 16 x 5 mm', '[search](%s)' % az('625-2RS bearing 5x16x5'), 'Usually sold in tens.'),
    (2, 'Orange 3 mm LED and resistor', '[search](%s)' % az('3mm orange LED assortment resistor'), 'The eyes.'),
    (1, 'Metric screw and nut assortment, M2 to M5', '[search](%s)' % az('M2 M2.5 M3 M4 M5 socket head screw nut assortment kit'), 'See the fastener list below for exact sizes and counts.'),
    (1, 'M2 self-tapping screw assortment', '[search](%s)' % az('M2 self tapping screw assortment'), 'For the servo case bosses.'),
    (1, 'Creality Hyper PLA, olive or army green, 1 kg', '[search](%s)' % az('Creality Hyper PLA filament green 1kg'), 'Shells, half shells, armour, head. PETG also works.'),
    (1, 'Creality Hyper PLA, black, 1 kg', '[search](%s)' % az('Creality Hyper PLA filament black 1kg'), 'Tyre rings, yokes, spars, visor, spine.'),
    (1, 'PETG or nylon filament, black (small spool)', '[search](%s)' % az('PETG filament black'), 'The two drive pinions only: they sit on warm servos and carry the drive load.'),
    (1, 'TPU 95A filament, grey', '[search](%s)' % az('TPU 95A filament grey'), 'Tread bands.'),
    (1, 'Creality Hyper PLA, orange', '[search](%s)' % az('Creality Hyper PLA filament orange'), 'Ring inlays and eyes.'),
    (1, 'Mild steel sheet, 3 mm, about 120 x 300 mm (or have it laser cut)', '[search](%s)' % az('mild steel sheet 3mm'), 'Six keel plates and two tail weights.'),
]
out = ['# vertle. parts\n',
       'Everything needed to make one vertle: the printed and cut parts in this folder, and the parts to buy.',
       'This is a design draft. Nothing has been built or test-printed yet, and the files below marked "no" still need mesh repair before slicing.\n',
       '## Printed and cut parts (%d files, millimetres)\n' % len(rows),
       'Files are in the position they have in the closed robot, so they import already aligned. Reorient for printing as the "made by" column says.\n',
       '| file | part | qty | material | made by | size, mm | closed mesh |', '|---|---|---|---|---|---|---|'] + rows
out += ['', '**Material.** Hyper PLA (the fast-printing PLA from Creality) is fine for every printed part except the drive pinions; PLA+ is a little tougher if a part cracks. PLA is stiffer than PETG and prints cleaner, which suits the shells and armour. Its limits: it softens near 55 to 60 C, so do not leave the robot in a hot car, and it creeps under a tight screw, so use washers and do not over-tighten. Print the yokes and spars with 4 walls: they carry the leg loads. Print the pinions in PETG or nylon.']
out += ['', 'Not exported: the stencilled marking (paint or vinyl, not a solid). The tyre ring carries its 154 internal teeth (module 1.5) and the twist-lock lip; the pinion has 40 involute teeth.', '']
if bad:
    out += ['**Needs repair before slicing:** ' + ', '.join('`%s`' % b for b in bad) + '.', '']
out += ['## Parts to buy\n',
        'Amazon links. The servo and driver-board links are specific listings found on 25 December 2026; the rest are searches, because any brand will do.',
        'Check price, seller and stock before ordering.\n',
        '| qty | part | link | note |', '|---|---|---|---|'] + ['| %d | %s | %s | %s |' % b for b in BUY]
out += ['', '## Fasteners\n', 'Every joint is a screw and a nut. No glue, no heat-set inserts.\n', '| qty | fastener | where |', '|---|---|---|'] + ['| %d | %s | %s |' % (f['qty'], f['spec'], f['joint']) for f in data['fasteners']]
out += ['', '## What each part is\n'] + ['- **%s** (%d): %s' % (e['label'], e['qty'], e['note']) for e in T.values()]
open(os.path.join(S, 'README.md'), 'w').write('\n'.join(out) + '\n')
print('rows', len(rows), 'need repair', len(bad), bad)
