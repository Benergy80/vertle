"""Copy finished pictures into the page's media folder.  python3 publish.py
Uses the Vectary-finished composite (vectary/final/<shot>.jpg) when there is one, else the plain Cycles still."""
import os
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); M = os.path.join(H, '..', 'web', 'media')
MAP = dict(hero='walk_stand', roll_poster='roll_hero', roll_1='roll_hero', roll_2='roll_close', roll_3='roll_top',
           walk_poster='walk_front', walk_1='walk_bloom', walk_2='walk_head', walk_3='walk_stand', walk_4='walk_leg', walk_5='walk_step', walk_6='walk_front', neck='walk_neck')
for dst, shot in MAP.items():
    a = os.path.join(H, 'vectary', 'final', shot + '.jpg'); b = os.path.join(H, 'out', shot + '.png')
    src = a if os.path.exists(a) else b if os.path.exists(b) else None
    if not src: print('waiting for', shot); continue
    im = Image.open(src).convert('RGB')
    if im.width > 2200: im = im.resize((2200, round(im.height * 2200 / im.width)), Image.LANCZOS)
    im.save(os.path.join(M, dst + '.jpg'), quality=88); print(dst, '<-', os.path.relpath(src, H))
for c in ('olive', 'droid', 'armour', 'cyan'):
    p = os.path.join(H, 'ways', c, 'roll_close.png')
    if os.path.exists(p):
        im = Image.open(p).convert('RGB'); s = im.height; x0 = (im.width - s) // 2
        im.crop((x0, 0, x0 + s, s)).resize((1100, 1100), Image.LANCZOS).save(os.path.join(M, 'way_%s.jpg' % c), quality=88); print('way', c)
