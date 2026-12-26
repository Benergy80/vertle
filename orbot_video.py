"""Compose the split-screen explainer: outside view | cutaway, captions, live readouts, strip charts.
  python3 orbot_video.py        (needs frames/ext_####.png, frames/cut_####.png, frames_meta.json; writes orbot_simulation.mp4)
"""
import json, os, math, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
H = os.path.dirname(os.path.abspath(__file__))
meta = json.load(open(os.path.join(H, 'frames_meta.json'))); F = meta['frames']; fps = meta['fps']
rep = json.load(open(os.path.join(H, 'roll_report.json')))
def font(sz, bold=False):
    try:
        return ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', sz, index=1 if bold else 0)
    except Exception:
        return ImageFont.load_default()
f_big, f_med, f_sm, f_num = font(40, True), font(26), font(20), font(46, True)
BG = (24, 26, 30); INK = (240, 240, 236); DIM = (150, 154, 160); ORANGE = (240, 130, 40); BLUE = (90, 170, 240)
CAP = {
    'rest': ('Two shell halves, one hanging core', 'The battery, drive motors and a steel keel hang from the axle. The halves (legs folded inside) can turn around them.'),
    'spin': ('Spin on the spot', 'The two halves turn in opposite directions. The core stays hanging.'),
    'drive': ('Rolling', 'The motors turn the shell. The core swings forward, and its weight is what pushes the ball along.'),
    'steer': ('Steering', 'One half turns slightly faster than the other, so the ball curves.'),
    'brake': ('Braking', 'The core swings back and the ball slows. The controller damps the rocking.'),
    'align': ('Lining up', 'Each half turns until its legs are underneath. That takes a pirouette.'),
    'legs': ('Unfold and walk', 'The drive motors hold the halves still. Four petals open into legs, and two half heads swing round the front and close into one.'),
}
LEG = {'head out': 'Head out', 'head in': 'Head in', 'bloom': 'Petals open', 'spread': 'Legs swing out', 'stand': 'Stand up', 'shift body': 'Shift weight', 'crouch': 'Sit down', 'gather': 'Legs swing in', 'closed': 'Close up'}
W_, H_ = 1920, 1080; PH = 810
tmax = F[-1]['t']; vmax = max(0.4, max(f['v'] for f in F)); pmax = max(25.0, max(abs(f['phi']) for f in F))
out = os.path.join(H, 'frames', 'out'); os.makedirs(out, exist_ok=True)

def chart(d, x0, y0, w, h, key, lo, hi, col, label, unit, i):
    d.rectangle((x0, y0, x0 + w, y0 + h), outline=(70, 74, 80))
    if lo < 0:
        yz = y0 + h - (0 - lo) / (hi - lo) * h; d.line((x0, yz, x0 + w, yz), fill=(70, 74, 80))
    pts = [(x0 + f['t'] / tmax * w, y0 + h - (f[key] - lo) / (hi - lo) * h) for f in F[:i + 1]]
    if len(pts) > 1:
        d.line(pts, fill=col, width=3)
    d.ellipse((pts[-1][0] - 5, pts[-1][1] - 5, pts[-1][0] + 5, pts[-1][1] + 5), fill=col)
    d.text((x0 + 8, y0 + 4), label, font=f_sm, fill=DIM)

def wrap(d, text, fnt, width):
    lines = []; cur = ''
    for w in text.split():
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=fnt) > width and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    return lines + [cur]

prev_yaw_phase = None
for i, f in enumerate(F):
    n = i + 1
    dst = os.path.join(out, 'o_%04d.png' % n)
    a = os.path.join(H, 'frames', 'ext_%04d.png' % n); b = os.path.join(H, 'frames', 'cut_%04d.png' % n)
    if not (os.path.exists(a) and os.path.exists(b)):
        print('missing frame', n); sys.exit(1)
    im = Image.new('RGB', (W_, H_), BG)
    im.paste(Image.open(a).convert('RGB'), (0, 0)); im.paste(Image.open(b).convert('RGB'), (960, 0))
    d = ImageDraw.Draw(im)
    d.line((960, 0, 960, PH), fill=BG, width=4)
    d.text((24, 18), 'OUTSIDE', font=f_sm, fill=(60, 60, 60)); d.text((984, 18), 'CUTAWAY  (right shell removed, camera rides alongside)', font=f_sm, fill=(60, 60, 60))
    ph = f['phase']
    if ph == 'drive' and (6.2 <= f['t'] < 9.0 or 10.5 <= f['t'] < 12.3):
        ph = 'steer'
    title, body = CAP[ph]
    if ph == 'legs':
        lab = f['label']
        title = LEG.get(lab, 'Step: ' + lab.split()[-1] if lab.split()[0] in ('lift', 'swing', 'plant') else lab)
    d.text((32, PH + 22), title, font=f_big, fill=INK)
    for k, line in enumerate(wrap(d, body, f_med, 760)):
        d.text((32, PH + 80 + k * 34), line, font=f_med, fill=DIM)
    # readouts
    x = 830
    for val, unit, lab, col in (('%.2f' % f['v'], 'm/s', 'speed', BLUE), ('%+.0f' % f['phi'], 'deg', 'core swing', ORANGE),
                                ('%.0f' % (100 * f['tau'] / rep['ring_stall_torque_Nm']), '%', 'motor effort', INK)):
        d.text((x, PH + 26), lab, font=f_sm, fill=DIM)
        d.text((x, PH + 54), val, font=f_num, fill=col)
        d.text((x + d.textlength(val, font=f_num) + 6, PH + 74), unit, font=f_sm, fill=DIM)
        x += 170
    d.text((830, PH + 124), 't = %4.1f s' % f['t'], font=f_sm, fill=DIM)
    # swing gauge: the core as a pendulum
    cx, cy, L = 1010, PH + 170, 70
    cy2 = cy
    ang = math.radians(f['phi'])
    d.arc((cx - L, cy2 - L, cx + L, cy2 + L), 60, 120, fill=(70, 74, 80), width=2)
    d.line((cx, cy2, cx + L * math.sin(ang), cy2 + L * math.cos(ang)), fill=ORANGE, width=5)
    d.ellipse((cx + L * math.sin(ang) - 9, cy2 + L * math.cos(ang) - 9, cx + L * math.sin(ang) + 9, cy2 + L * math.cos(ang) + 9), fill=ORANGE)
    d.ellipse((cx - 5, cy2 - 5, cx + 5, cy2 + 5), fill=INK)
    d.text((cx + 90, cy2 + 30), 'forward ->', font=f_sm, fill=DIM)
    chart(d, 1340, PH + 22, 550, 108, 'v', 0.0, vmax, BLUE, 'speed  0 to %.1f m/s' % vmax, 'm/s', i)
    chart(d, 1340, PH + 142, 550, 108, 'phi', -pmax, pmax, ORANGE, 'core swing  +/-%d deg' % pmax, 'deg', i)
    im.save(dst)
    if n % 100 == 0:
        print('composed', n)
mp4 = os.path.join(H, 'orbot_simulation.mp4')
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(out, 'o_%04d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', mp4], check=True)
print('wrote', mp4, len(F), 'frames', round(len(F) / fps, 1), 's')
