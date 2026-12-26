"""Check every STL in stl/ and write stl/README.md: the components, how each is made, and where to buy the rest.
  python3 stl_readme.py     (after: blender -b orbot.blend --python orbot_export.py)"""
import json, os, urllib.parse
import trimesh
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, 'stl')
idx = json.load(open(os.path.join(S, 'index.json'))); data = json.load(open(os.path.join(H, 'web', 'data', 'parts.json')))
T = data['types']
def type_of(n):
    for pre, t in (('head_servo', 'headservo'), ('head_mount', 'headmount'), ('head_cowl', 'headcowl'), ('sternum', 'sternum'), ('tail_weight', 'tailweight'),
                   ('spar_thigh', 'thigh'), ('spar_shin', 'shin'), ('badge', 'badge'), ('petal', 'petal'), ('spar', 'spar'), ('yoke', 'yoke'), ('shield', 'shield'),
                   ('pod', 'pod'), ('tread', 'tread'), ('tire', 'tire'), ('spine', 'spine'), ('tray', 'tray'), ('pinion', 'pinion'), ('head', 'head'), ('visor', 'visor'),
                   ('eye', 'eye'), ('neck', 'neck'), ('keel', 'keel')):
        if n.startswith(pre): return t
SIDE = {'FL': 'as drawn: front left and rear right', 'FR': 'mirror: front right and rear left', 'L': 'left', 'R': 'right'}
rows = []; bad = []
for n in sorted(idx, key=lambda k: (type_of(k), k)):
    m = trimesh.load(os.path.join(S, n + '.stl'), force='mesh')
    bodies = len(m.split(only_watertight=False)) if len(m.faces) < 200000 else 1
    ok = bool(m.is_watertight) and bodies == 1
    if not ok: bad.append(n)
    e = T[type_of(n)]; suf = n.rsplit('_', 1)[-1]
    ext = m.extents
    rows.append('| `%s.stl` | %s | %d | %s | %s | %.0f x %.0f x %.0f | %s |' % (
        n, e['label'] + (' (%s)' % SIDE[suf] if suf in SIDE and idx[n]['qty'] < e['qty'] else ''), idx[n]['qty'], e['material'], e['process'],
        *sorted(ext, reverse=True), 'yes' if ok else ('no: %d bodies' % bodies if bodies > 1 else 'no: open edges')))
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
    (1, 'LiPo balance charger', '[search](%s)' % az('3S lipo balance charger'), ''),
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
out += ['', 'Not exported: the stencilled marking (paint or vinyl, not a solid) and the ring gear teeth inside the tyre ring (154 teeth, module 1.5, not modelled yet).', '']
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
