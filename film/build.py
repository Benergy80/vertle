"""Cuts the film: rendered shots + title cards + the music (a Mureka take, film/music/; make_audio.py is the older synth track) -> film/vertle.mp4 (1920x1080, 24 fps).

    python3 build.py            (needs film/out/f_*/ frames and work/track.wav)
"""
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
WORK = os.path.join(HERE, "work")
W, H, FPS = 1920, 1080, 24
GREY, INK, ORANGE = (230, 230, 226), (29, 31, 35), (255, 79, 18)
HELV = "/System/Library/Fonts/HelveticaNeue.ttc"


def font(size, bold=False):
    return ImageFont.truetype(HELV, size, index=1 if bold else 0)


def card(name, lines, big=None):
    im = Image.new("RGB", (W, H), GREY); d = ImageDraw.Draw(im)
    y = H // 2 - (len(lines) * 52) // 2
    if big:
        f = font(150, True); w = d.textlength(big, font=f)
        d.text(((W - w) / 2, H / 2 - 190), big, font=f, fill=ORANGE)
        y = H // 2 + 20
    for ln in lines:
        f = font(34); w = d.textlength(ln, font=f)
        d.text(((W - w) / 2, y), ln, font=f, fill=INK); y += 52
    p = os.path.join(WORK, name + ".png"); im.save(p)
    return p


# (kind, source, frames)
CUT = [
    ("shot", "f_roll_in", 72),
    ("shot", "f_tread", 60),
    ("card", card("card1", ["top speed 0.36 metres a second.", "fast, for a turtle."]), 54),
    ("shot", "f_park", 84),
    ("shot", "f_open", 96),
    ("shot", "f_head", 72),
    ("card", card("card2", ["four petals. twelve servos.", "one head, in two halves."]), 54),
    ("shot", "f_walk", 120),
    ("shot", "f_walk_low", 72),
    ("card", card("card3", ["then it folds up and rolls away.", "eventually."]), 48),
    ("shot", "f_fold", 84),
    ("shot", "f_roll_out", 48),
    ("card", card("card4", ["print it. build it."]), 44),
    ("shot", "f_explode", 120),
    ("shot", "f_finale", 216),
    ("shot", "f_hero", 60),
    ("card", card("end", ["fast, for a turtle.", "ChiLab"], big="vertle."), 96),
]
ENC = ["-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(FPS)]
parts, made = [], []
for i, (kind, src, n) in enumerate(CUT):
    seg = os.path.join(WORK, f"seg{i:02d}.mp4")
    if kind == "shot":
        d = os.path.join(OUT, src)
        have = len([f for f in os.listdir(d) if f.endswith(".png")]) if os.path.isdir(d) else 0
        if have < n:
            if "--partial" in sys.argv:        # a preview cut: leave out shots that are still rendering
                print("skipping", src, have, "of", n); continue
            sys.exit(f"{src}: {have} of {n} frames rendered")
        cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", os.path.join(d, "%04d.png"), "-vf", f"scale={W}:{H}:flags=lanczos", "-frames:v", str(n), *ENC, seg]
    elif kind == "zoom":
        vf = f"scale=3840:2160,zoompan=z='1+0.07*on/{n}':d={n}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS}"
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", vf, "-frames:v", str(n), *ENC, seg]
    else:
        cmd = ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", src, "-frames:v", str(n), *ENC, seg]
    subprocess.run(cmd, check=True); parts.append(seg); made.append(n)
lst = os.path.join(WORK, "list.txt")
open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
total = sum(made)
final = os.path.join(HERE, "vertle-preview.mp4" if "--partial" in sys.argv else "vertle.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", os.path.join(WORK, "track.wav"),
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", str(total / FPS), "-movflags", "+faststart", final], check=True)
print("wrote", final, total, "frames", round(total / FPS, 1), "s")
