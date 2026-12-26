"""A small synth track for the vertle film, made from scratch: 112 bpm, 109 beats (58.4 s). Quiet under the title
cards, fullest through the fly-around.  python3 make_audio.py -> work/track.wav"""
import numpy as np, wave, os
SR = 44100; BPM = 112; beat = 60 / BPM
N = int(SR * 58.4); out = np.zeros(N); rng = np.random.default_rng(11)

def add(sig, t, gain=1.0):
    i = int(t * SR)
    if i >= N: return
    n = min(len(sig), N - i); out[i:i + n] += sig[:n] * gain
def env(n, a, d):
    t = np.arange(n) / SR; return np.minimum(1, t / a) * np.exp(-t / d)
def kick():
    n = int(SR * 0.36); t = np.arange(n) / SR; f = 44 + 120 * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.14)
def hat(d=0.03):
    n = int(SR * 0.1); x = np.diff(rng.standard_normal(n), prepend=0); return x * env(n, 0.001, d) * 0.3
def rim():
    n = int(SR * 0.09); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1700 * t) + 0.6 * np.sin(2 * np.pi * 2650 * t)) * np.exp(-t / 0.012) * 0.25
def note(freq, dur, kind="pluck"):
    n = int(SR * dur); t = np.arange(n) / SR
    if kind == "bass":
        x = np.convolve(np.sign(np.sin(2 * np.pi * freq * t)) * 0.45 + np.sin(2 * np.pi * freq * t), np.ones(72) / 72, mode="same")
        return x * env(n, 0.005, dur * 0.6) * 0.5
    if kind == "pad":
        x = sum(np.sin(2 * np.pi * freq * m * t + ph) / m for m, ph in ((1, 0), (2, 0.7), (3, 1.9)))
        return x * np.minimum(1, t / 0.25) * np.minimum(1, (dur - t) / 0.4) * 0.11
    x = np.sin(2 * np.pi * freq * t + 1.9 * np.sin(2 * np.pi * freq * 3 * t) * np.exp(-t / 0.05))
    return x * env(n, 0.002, 0.14) * 0.3
hz = lambda semi: 146.83 * 2 ** (semi / 12)                 # semitones above D3
BASS = [0, 0, -4, -4, -2, -2, 3, 3]                         # one note per bar: D, Bb, C, F
ARP = [12, 19, 15, 24, 22, 15, 19, 27]
CARDS = [(10.2, 14.0), (33.6, 37.8), (52.7, 56.1), (63.0, 66.4)]     # beats under the title cards
beats = 109
for b in range(beats):
    t = b * beat; bar = b // 4
    quiet = any(a <= b < c for a, c in CARDS) or b >= 100
    full = b >= 14; fly = 75 <= b < 93
    root = BASS[bar % len(BASS)]
    if b >= 4 and not quiet:
        if full or b % 2 == 0: add(kick(), t, 0.9)
    if b >= 8:
        add(hat(), t + beat / 2, 0.8)
        if full and not quiet:
            add(hat(0.018), t + beat / 4, 0.4); add(hat(0.018), t + 3 * beat / 4, 0.4)
    if full and not quiet and b % 4 in (1, 3): add(rim(), t, 1.0)
    if b >= 4:
        add(note(hz(root - 24), beat * 0.9, "bass"), t, 0.9 if not quiet else 0.45)
        if full and not quiet: add(note(hz(root - 24), beat * 0.35, "bass"), t + beat * 0.75, 0.55)
    if b % 4 == 0 and (quiet or fly or b < 14):
        for iv in (0, 7, 15): add(note(hz(root + iv), beat * 4.2, "pad"), t, 1.0)
    steps = 4 if (full and not quiet) else 2
    for k in range(steps):
        if b < 2 and k: continue
        semi = root + ARP[(b * steps + k) % len(ARP)]
        add(note(hz(semi), 0.28), t + k * beat / steps, 0.5 if full else 0.36)
        if fly: add(note(hz(semi + 12), 0.2), t + k * beat / steps + beat / 8, 0.22)
d = int(SR * beat * 0.75); wet = np.zeros(N); wet[d:] = out[:-d] * 0.26; out = out + wet
out /= np.max(np.abs(out)) * 1.12
fade = int(SR * 2.4); out[-fade:] *= np.linspace(1, 0, fade); out[:int(SR * 0.02)] *= np.linspace(0, 1, int(SR * 0.02))
pcm = (np.stack([out, out], 1) * 32767).astype(np.int16)
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work", "track.wav")
with wave.open(p, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print("wrote", p, round(N / SR, 1), "s")
