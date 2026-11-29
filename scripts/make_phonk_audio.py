#!/usr/bin/env python3
"""Generate a 10 s dark phonk-style instrumental at 128 BPM (no vocals).

Pure stdlib (wave, math, random). Adds the edit cues:
  click at 1.18 s (headlights), whooshes at 4.5 s and 7.0 s (whip pans),
  deep bass hit at 5.5 s (beat drop).
"""
import math
import random
import struct
import wave

SR = 44100
DUR = 10.0
BPM = 128
BEAT = 60.0 / BPM
SIXTEENTH = BEAT / 4
N = int(SR * DUR)
random.seed(128)


def clip(v, lo=-1.0, hi=1.0):
    return max(lo, min(hi, v))


def env(t, attack, decay):
    if t < 0 or t > attack + decay:
        return 0.0
    if t < attack:
        return t / attack
    return math.exp(-(t - attack) / decay)


buf = [0.0] * N

# --- Kick on every beat ---
kicks = [i * BEAT for i in range(int(DUR / BEAT))]
# --- Sub bass: dark minor pattern on 8ths ---
bass_notes = [43.65, 43.65, 51.91, 43.65, 38.89, 43.65, 51.91, 46.25] * 6
# --- Hats on 16ths ---
hat_times = [i * SIXTEENTH for i in range(int(DUR / SIXTEENTH))]

# Precompute index ranges for events to keep the pure-Python loop cheap.
def add_event(start, length, fn):
    s = max(0, int(start * SR))
    e = min(N, int((start + length) * SR))
    for i in range(s, e):
        buf[i] += fn((i - s) / SR)


for kt in kicks:
    phase = 0.0
    def kick(t, phase_holder=[0.0]):
        phase_holder[0] += 2 * math.pi * (48 + 110 * math.exp(-t / 0.045)) / SR
        return 0.72 * math.exp(-t / 0.16) * math.sin(phase_holder[0])
    phase_holder = [0.0]
    def k(t, ph=phase_holder):
        ph[0] += 2 * math.pi * (48 + 110 * math.exp(-t / 0.045)) / SR
        return 0.72 * math.exp(-t / 0.16) * math.sin(ph[0])
    add_event(kt, 0.32, k)

for idx, note in enumerate(bass_notes):
    start = idx * BEAT / 2
    if start >= DUR:
        break
    def b(t, f=note):
        e = env(t, 0.008, 0.20)
        raw = math.sin(2 * math.pi * f * t) + 0.22 * math.sin(2 * math.pi * 2 * f * t)
        return 0.34 * e * math.tanh(2.4 * raw)
    add_event(start, 0.26, b)

for idx, ht in enumerate(hat_times):
    if ht >= DUR:
        break
    gain = 0.055 if idx % 4 == 0 else (0.03 if idx % 2 == 0 else 0.014)
    prev = [0.0]
    def h(t, g=gain, p=prev):
        n = random.uniform(-1, 1)
        hp = n - p[0]
        p[0] = n
        return g * hp * math.exp(-t / 0.022)
    add_event(ht, 0.06, h)

# --- Dark detuned pad (minor triad, slow swell) ---
pad_notes = [87.31, 103.83, 130.81]
for note in pad_notes:
    for det in (-0.4, 0.4):
        def p(t, f=note + det):
            swell = min(1.0, t / 1.2) * min(1.0, (DUR - t) / 1.0)
            raw = (math.sin(2 * math.pi * f * t)
                   + 0.35 * math.sin(2 * math.pi * 2 * f * t)
                   + 0.12 * math.sin(2 * math.pi * 3 * f * t))
            return 0.018 * swell * raw
        add_event(0.0, DUR, p)

# --- Cue: headlight click at 1.18 s ---
def click(t):
    return 0.30 * math.exp(-t / 0.006) * (random.uniform(-1, 1) * 0.6 + math.sin(2 * math.pi * 2600 * t) * 0.4)
add_event(1.18, 0.03, click)

# --- Cues: whip-pan whooshes at 4.5 s and 7.0 s ---
def whoosh(t):
    lp = [0.0]
    def f(x):
        cutoff = 0.05 + 0.85 * min(1.0, x / 0.28)
        lp[0] += cutoff * (random.uniform(-1, 1) - lp[0])
        return lp[0]
    # one-pole sweep with amplitude swell
    return 0.0
for start in (4.5, 7.0):
    lp = [0.0]
    def w(t, l=lp):
        cutoff = 0.04 + 0.72 * min(1.0, t / 0.30)
        l[0] += cutoff * (random.uniform(-1, 1) - l[0])
        amp = math.sin(math.pi * min(1.0, t / 0.36)) ** 1.5
        return 0.32 * amp * l[0]
    add_event(start, 0.36, w)

# --- Cue: deep bass hit at 5.5 s ---
def bass_hit(t):
    e = math.exp(-t / 0.55)
    return 0.78 * e * (math.sin(2 * math.pi * 34 * t) + 0.3 * math.sin(2 * math.pi * 68 * t))
add_event(5.5, 1.2, bass_hit)

# --- Soft fade at the very end ---
for i in range(N):
    t = i / SR
    if t > 9.55:
        buf[i] *= max(0.0, (DUR - t) / 0.45)

peak = max(1e-6, max(abs(v) for v in buf))
scale = 0.92 / peak
frames = bytearray()
for v in buf:
    s = int(clip(v * scale) * 32767)
    frames += struct.pack('<hh', s, s)

with wave.open('/tmp/opencode/phonk128.wav', 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(bytes(frames))
print('/tmp/opencode/phonk128.wav')
