#!/usr/bin/env python3
"""Synthesises an original 16 s soundtrack (music + effects) for each concept trailer and muxes it into the video.

   python3 sound_steam.py [game ...]        (default: all four)

Reads  out_steam/<game>/trailer.mp4  (silent video from run_steam.js)
Writes out_steam/<game>/trailer_sound.mp4, plus the raw track as out_steam/<game>/track.wav

Everything is generated from sine/saw/noise in numpy, so there is nothing to license. It is a simple synthesised
score, not a composed one: good for a concept trailer, not a replacement for a real composer on a shipped game.
Timing matches the video: title beats at 1 s, 5 s, 8.6 s, logo reveal at 12.6 s, end card at 14.4 s, fade out 15.4 s.
"""
import os
import subprocess
import sys
import wave

import numpy as np

SR, T = 44100, 16.0
N = int(SR * T)
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out_steam")
RS = np.random.RandomState


def tt(d):
    return np.arange(int(d * SR)) / SR


def noise(d, seed):
    return RS(seed).randn(int(d * SR))


# ---------------------------------------------------------------- filters (FFT, zero phase)
def _filt(x, gain):
    X = np.fft.rfft(x)
    return np.fft.irfft(X * gain(np.fft.rfftfreq(len(x), 1 / SR)), len(x))


def lp(x, fc, order=2):
    return _filt(x, lambda f: 1 / (1 + (f / fc) ** (2 * order)))


def hp(x, fc, order=2):
    return _filt(x, lambda f: 1 - 1 / (1 + (f / fc) ** (2 * order)))


def bp(x, lo, hi):
    return hp(lp(x, hi), lo)


def fftconv(x, ir):
    n = len(x) + len(ir) - 1
    nf = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(ir, nf), nf)[: len(x)]


# ---------------------------------------------------------------- voices (mono arrays)
def env(d, tau, att=0.004):
    x = tt(d)
    return np.exp(-x / tau) * np.minimum(1, x / att)


def sine(f, d):
    return np.sin(2 * np.pi * f * tt(d))


def sweep(f0, f1, d):
    x = tt(d)
    f = f0 * (f1 / f0) ** (x / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def saw(f, d, nh=14):
    x = tt(d)
    s = np.zeros_like(x)
    for k in range(1, nh + 1):
        if f * k > SR * 0.45:
            break
        s += np.sin(2 * np.pi * f * k * x + k) / k
    return s * 0.6


def boom(d=2.6):
    x = tt(d)
    f = 38 + 80 * np.exp(-x / 0.1)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x / 0.8)
    n = lp(noise(d, 5), 350) * np.exp(-x / 0.3) * 0.7
    return s + n


def kick():
    d = 0.38
    x = tt(d)
    f = 46 + 120 * np.exp(-x / 0.028)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x / 0.13) * np.minimum(1, x / 0.002)


def snare():
    d = 0.28
    x = tt(d)
    return hp(noise(d, 7), 1400) * np.exp(-x / 0.07) * 0.8 + np.sin(2 * np.pi * 190 * x) * np.exp(-x / 0.05) * 0.5


def clap():
    d = 0.3
    x = tt(d)
    n = bp(noise(d, 11), 900, 5000)
    e = np.exp(-x / 0.09)
    for k in (0.012, 0.024):
        e = e + np.where(x > k, np.exp(-(x - k) / 0.02), 0) * 0.5
    return n * e * 0.9


def hat(d=0.1, tau=0.02, seed=3):
    return hp(noise(d, seed), 6500) * env(d, tau, 0.001)


def zap():
    d = 0.24
    return sweep(2400, 240, d) * env(d, 0.09, 0.002)


def whoosh(d, seed=2):
    n = noise(d, seed)
    low, mid, hi = lp(n, 500), bp(n, 500, 2600), hp(n, 2600)
    u = tt(d) / d
    g = lambda c: np.exp(-(((u - c) / 0.22) ** 2))
    return (low * g(0.2) + mid * g(0.5) + hi * g(0.8) * 0.8) * np.sin(np.pi * u) ** 1.4


def riser(d, seed=9):
    n = noise(d, seed)
    u = tt(d) / d
    return (bp(n, 300, 3000) * (1 - u) + hp(n, 3000) * u) * u ** 2.2


def crash(d=2.6):
    return hp(noise(d, 13), 3500) * env(d, 0.9, 0.003)


def bell(f, d=2.8):
    x = tt(d)
    s = np.zeros_like(x)
    for r, a, tau in [(1, 1, 1.3), (2.76, 0.5, 0.7), (5.4, 0.25, 0.4), (8.9, 0.1, 0.2)]:
        s += a * np.sin(2 * np.pi * f * r * x) * np.exp(-x / tau)
    return s * np.minimum(1, x / 0.003)


def pluck(f, d=1.6):
    x = tt(d)
    s = np.zeros_like(x)
    for k in range(1, 9):
        if f * k > SR * 0.45:
            break
        s += np.sin(2 * np.pi * f * k * x + k * 0.3) / k * np.exp(-x / (0.9 / k ** 0.75))
    return s * np.minimum(1, x / 0.002) * 0.8


def pad(freqs, d, kind="saw", detune=0.004, cut=1100):
    s = np.zeros(int(d * SR))
    for f in freqs:
        for dt in (-detune, 0, detune):
            s += saw(f * (1 + dt), d, 10) if kind == "saw" else sine(f * (1 + dt), d)
    x = tt(d)
    e = np.minimum(1, x / 1.2) * np.minimum(1, np.maximum(0, d - x) / 1.2)
    return lp(s, cut) * e / (len(freqs) * 3) * 2.2


def chirp(d=0.18):
    x = tt(d)
    f = 3200 + 1300 * np.sin(np.pi * x / d) + 120 * np.sin(2 * np.pi * 38 * x)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * x / d) ** 2


def slow_mod(seed, hz=0.5):
    m = lp(noise(T, seed), hz, 2)
    return (m - m.min()) / (m.max() - m.min())


# ---------------------------------------------------------------- mixer
class Mix:
    def __init__(self):
        self.dry = np.zeros((2, N))
        self.wet = np.zeros((2, N))

    def add(self, sig, t0, pan=0.0, g=1.0, send=0.0):
        i = int(t0 * SR)
        if i >= N or i < 0:
            return
        n = min(len(sig), N - i)
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        for bus, amt in ((self.dry, 1.0), (self.wet, send)):
            if amt:
                bus[0, i:i + n] += sig[:n] * g * amt * l
                bus[1, i:i + n] += sig[:n] * g * amt * r

    def render(self, decay=2.4, wet=0.9, damp=4500):
        out = self.dry.copy()
        n = int(decay * SR)
        for ch in range(2):
            ir = RS(40 + ch).randn(n) * np.exp(-np.arange(n) / SR / (decay / 5.5))
            ir = lp(ir, damp, 1)
            ir[: int(0.015 * SR)] *= np.linspace(0, 1, int(0.015 * SR))
            ir /= np.sqrt(np.sum(ir ** 2))
            out[ch] += fftconv(self.wet[ch], ir) * wet
        return out


def master(y, path):
    y = np.tanh(y * 1.15)
    y /= max(1e-9, np.abs(y).max()) * 1.06
    fade = np.minimum(1, np.arange(N) / (0.12 * SR)) * np.minimum(1, np.maximum(0, (N - np.arange(N))) / (0.8 * SR))
    y = y * fade
    pcm = (y.T * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- the four scores
def hollow_lantern():
    m = Mix()
    t = np.arange(N) / SR
    drone = lp(sine(55, T) + 0.6 * sine(55.3, T) + 0.5 * sine(82.41, T) + 0.25 * sine(110.1, T), 320) * np.minimum(1, t / 3) * (0.8 + 0.2 * np.sin(2 * np.pi * t / 8))
    m.add(drone, 0, g=0.5)
    for fr, t0, d in [([220, 261.63, 329.63], 2.5, 6.5), ([174.61, 220, 261.63], 8.0, 4.8), ([220, 261.63, 329.63, 440], 12.6, 3.4)]:
        m.add(pad(fr, d, cut=900), t0, g=0.2, send=0.5)
    wind = bp(noise(T, 1), 180, 900) * slow_mod(2) * np.minimum(1, t / 2)
    m.add(wind, 0, g=0.35, send=0.2)
    for t0, f, p in [(2.0, 659.26, -0.3), (3.4, 880, 0.4), (6.4, 523.25, 0.2), (7.3, 659.26, -0.4), (9.6, 783.99, 0.3), (10.5, 987.77, -0.2)]:
        m.add(bell(f), t0, pan=p, g=0.15, send=0.9)
    rs = RS(4)
    for _ in range(30):
        t0 = 5 + rs.rand() * 6.5
        m.add(hp(noise(0.03, int(rs.rand() * 1e6)), 2000) * env(0.03, 0.006, 0.0005), t0, pan=rs.rand() - 0.5, g=0.07)
    for t0 in (1.0, 5.2, 8.6):
        m.add(whoosh(1.4), t0 - 0.4, g=0.14, send=0.4)
        m.add(bell(440, 2.0), t0, g=0.08, send=1.0)
    m.add(riser(2.2), 10.4, g=0.22, send=0.3)
    m.add(boom(), 12.6, g=0.9, send=0.5)
    m.add(crash(2.2), 12.6, g=0.12, send=0.6)
    for f in (440, 659.26, 880):
        m.add(bell(f, 3.2), 12.6, g=0.14, send=1.0)
    m.add(bell(880, 2.0), 14.4, g=0.1, send=1.0)
    return m.render(decay=3.2, wet=1.0)


def mossglen():
    m = Mix()
    e = 60 / 90 / 2
    C, Am, F, G = ([261.63, 329.63, 392.0, 523.25], [220.0, 261.63, 329.63, 440.0], [174.61, 220.0, 261.63, 349.23], [196.0, 246.94, 293.66, 392.0])
    chords = [C, Am, F, G, F, C]
    pat = [0, 1, 2, 3, 2, 1, 2, 3]
    for step in range(1, int(T / e)):
        ch = chords[min(step // 8, 5)]
        if step * e >= 12.6 and step * e < 14.5:
            continue
        m.add(pluck(ch[pat[step % 8]]), step * e, pan=-0.35 if step % 2 else 0.35, g=0.2, send=0.35)
    for i, ch in enumerate(chords):
        t0 = i * 8 * e
        m.add(pluck(ch[0] / 2, 2.2), t0, g=0.34, send=0.2)
        m.add(pad(ch[:3], 8 * e + 1.2, kind="sine", cut=900), max(0, t0 - 0.6), g=0.14, send=0.5)
    for t0, f in [(4.0, 659.26), (4.67, 783.99), (5.33, 880), (6.67, 783.99), (8.0, 659.26), (8.67, 587.33), (9.33, 659.26), (10.67, 880), (11.33, 783.99)]:
        m.add(pluck(f, 1.8), t0, pan=0.3, g=0.17, send=0.5)
    for k in range(int(2.7 / e), int(12.4 / e)):
        if k % 2:
            m.add(hp(noise(0.05, 20 + k), 5500) * env(0.05, 0.014, 0.001), k * e, pan=0.2, g=0.05)
    for t0 in (1.2, 6.5, 10.9):
        m.add(chirp(), t0, pan=-0.4, g=0.1, send=0.4)
        m.add(chirp(0.14), t0 + 0.26, pan=-0.3, g=0.08, send=0.4)
    for t0 in (1.0, 5.0, 8.6):
        for j, f in enumerate([523.25, 659.26, 783.99, 1046.5]):
            m.add(pluck(f, 1.2), t0 + j * 0.07, g=0.1, send=0.7)
    m.add(riser(2.0), 10.6, g=0.1, send=0.3)
    m.add(boom() * 0.35, 12.6, g=0.7, send=0.4)
    for f in (523.25, 659.26, 783.99, 1046.5):
        m.add(bell(f, 3.4), 12.6, g=0.13, send=1.0)
    m.add(pad([261.63, 329.63, 392.0], 3.4, kind="sine", cut=1200), 12.6, g=0.2, send=0.5)
    return m.render(decay=2.0, wet=0.8)


def starfall_drifters():
    m = Mix()
    t = np.arange(N) / SR
    m.add(lp(noise(T, 6), 260) * np.minimum(1, t / 2) * 0.35, 0, g=0.35)
    roots = [73.42, 58.27, 87.31, 65.41]
    tones = [[293.66, 349.23, 440.0, 587.33], [233.08, 293.66, 349.23, 466.16], [349.23, 440.0, 523.25, 698.46], [261.63, 329.63, 392.0, 523.25]]
    for i in range(int(T / 0.25)):
        t0 = i * 0.25
        if t0 < 1.0 or t0 >= 12.5:
            continue
        r = roots[int(t0 // 2) % 4]
        m.add(lp(saw(r, 0.3, 10), 600) * env(0.3, 0.16, 0.003), t0, g=0.34)
    pat = [0, 1, 2, 3, 2, 1, 3, 2]
    for i in range(int(T / 0.125)):
        t0 = i * 0.125
        if t0 < 2.0 or t0 >= 12.5:
            continue
        f = tones[int(t0 // 2) % 4][pat[i % 8]]
        v = lp(saw(f, 0.25, 10), 2800) * env(0.25, 0.1, 0.002)
        m.add(v, t0, pan=-0.3, g=0.13, send=0.2)
        m.add(v, t0 + 0.375, pan=0.4, g=0.06, send=0.3)
    for b in range(int((12.4 - 4.0) / 0.5) + 1):
        t0 = 4.0 + b * 0.5
        m.add(kick(), t0, g=0.8)
        if b % 2:
            m.add(snare(), t0, g=0.45, send=0.2)
        m.add(hat(), t0 + 0.25, pan=0.3, g=0.1)
    for t0 in (1.4, 2.6, 3.1, 5.6, 6.1, 6.6, 7.0, 9.0, 9.3, 9.7):
        m.add(zap(), t0, pan=RS(int(t0 * 10)).rand() * 1.4 - 0.7, g=0.2, send=0.3)
    for t0 in (5.7, 9.4):
        m.add(boom(1.8), t0, g=0.55, send=0.4)
    for t0 in (1.0, 5.0, 8.6):
        m.add(whoosh(1.3), t0 - 0.4, g=0.16, send=0.4)
    m.add(riser(2.2), 10.4, g=0.28, send=0.3)
    m.add(boom(), 12.6, g=0.95, send=0.5)
    m.add(crash(), 12.6, g=0.22, send=0.6)
    m.add(pad([146.83, 220.0, 293.66, 349.23], 3.4, cut=1400), 12.6, g=0.28, send=0.6)
    return m.render(decay=2.6, wet=0.9)


def neon_overdrive():
    m = Mix()
    beat = 0.525
    t = np.arange(N) / SR
    roots = [55.0, 43.65, 65.41, 49.0]
    tones = [[220.0, 261.63, 329.63, 440.0], [174.61, 220.0, 261.63, 349.23], [261.63, 329.63, 392.0, 523.25], [196.0, 246.94, 293.66, 392.0]]
    whine = lp(saw(70, T, 6), 700) * np.minimum(1, t / 2)
    m.add(whine * 0.0 + lp(noise(T, 8), 200) * 0.25 * np.minimum(1, t / 1.5), 0, g=0.4)
    for i in range(int(12.6 / (beat / 2))):
        t0 = i * beat / 2
        r = roots[int(t0 // (beat * 4)) % 4]
        m.add(lp(saw(r, 0.3, 12), 500 + 700 * (i % 2)) * env(0.3, 0.17, 0.003), t0, g=0.36)
    for i in range(int(12.6 / (beat / 4))):
        t0 = i * beat / 4
        if t0 < beat * 4:
            continue
        f = tones[int(t0 // (beat * 4)) % 4][[0, 1, 2, 3, 2, 1, 3, 2][i % 8]]
        v = (lp(saw(f * 0.997, 0.24, 10), 3200) + lp(saw(f * 1.003, 0.24, 10), 3200)) * env(0.24, 0.1, 0.002)
        m.add(v, t0, pan=-0.35, g=0.1, send=0.2)
        m.add(v, t0 + beat * 0.75, pan=0.4, g=0.05, send=0.3)
    for i, c in enumerate([0, 1, 2, 3, 0, 1]):
        if i >= 1:
            m.add(pad(tones[c][:3], beat * 4 + 0.8, cut=1500, detune=0.006), i * beat * 4 - 0.3, g=0.12, send=0.5)
    for b in range(int(12.6 / beat)):
        t0 = b * beat
        m.add(kick(), t0, g=0.85)
        if t0 >= beat * 4:
            m.add(hat(0.1), t0 + beat / 2, pan=0.3, g=0.1)
            m.add(hat(0.06, 0.012, 5), t0 + beat / 4, pan=-0.2, g=0.05)
            m.add(hat(0.06, 0.012, 6), t0 + beat * 0.75, pan=0.2, g=0.05)
            if b % 2:
                m.add(clap(), t0, g=0.5, send=0.3)
    for t0 in (6.0, 9.8):
        m.add(whoosh(1.2, 31), t0 - 0.3, pan=0.5, g=0.3, send=0.3)
    for t0 in (1.0, 5.0, 8.6):
        m.add(whoosh(1.3), t0 - 0.4, g=0.16, send=0.4)
    m.add(riser(2.1, 12), 10.5, g=0.3, send=0.3)
    m.add(boom(), 12.6, g=0.95, send=0.5)
    m.add(crash(), 12.6, g=0.24, send=0.6)
    m.add(pad([110.0, 220.0, 261.63, 329.63, 440.0], 3.4, cut=1800, detune=0.007), 12.6, g=0.3, send=0.6)
    return m.render(decay=2.4, wet=0.9)



def ember_deck():
    m = Mix()
    t = np.arange(N) / SR
    chords = [[146.83, 174.61, 220.0], [116.54, 146.83, 174.61], [174.61, 220.0, 261.63], [110.0, 138.59, 164.81], [146.83, 174.61, 220.0]]
    for i, ch in enumerate(chords):
        m.add(pad(ch, 4.2, cut=1300, detune=0.005), i * 3.0 - 0.3 if i else 0.0, g=0.22, send=0.5)
        m.add(lp(saw(ch[0] / 2, 3.2, 8), 400) * np.minimum(1, tt(3.2) / 0.6) * np.minimum(1, np.maximum(0, 3.2 - tt(3.2)) / 0.6), i * 3.0, g=0.3)
    tones = [[293.66, 349.23, 440.0, 587.33], [233.08, 293.66, 349.23, 466.16], [349.23, 440.0, 523.25, 698.46], [220.0, 277.18, 329.63, 440.0], [293.66, 349.23, 440.0, 587.33]]
    for i in range(int(12.4 / 0.375)):
        t0 = 1.0 + i * 0.375
        if t0 >= 12.4:
            break
        f = tones[min(int(t0 // 3), 4)][[0, 1, 2, 3, 2, 1, 2, 1][i % 8]]
        m.add(pluck(f, 1.5), t0, pan=-0.3 if i % 2 else 0.3, g=0.17, send=0.6)
    for b in range(int((12.2 - 4.0) / 0.75) + 1):
        t0 = 4.0 + b * 0.75
        d = kick() * 1.0
        m.add(lp(d, 160), t0, g=1.1 if b % 4 == 0 else 0.7, send=0.3)
    rs = RS(14)
    for _ in range(46):
        m.add(bp(noise(0.04, int(rs.rand() * 1e6)), 900, 5000) * env(0.04, 0.008, 0.0005), rs.rand() * 12, pan=rs.rand() - 0.5, g=0.09, send=0.1)
    for t0 in (1.0, 5.0, 8.6):
        m.add(whoosh(1.2, 4), t0 - 0.35, g=0.16, send=0.4)
        for j in range(3):
            m.add(bp(noise(0.18, 50 + j), 1200, 6000) * env(0.18, 0.05, 0.002), t0 + 0.1 + j * 0.11, pan=-0.4 + j * 0.4, g=0.22, send=0.2)
    m.add(riser(2.2), 10.4, g=0.26, send=0.3)
    m.add(boom(), 12.6, g=0.95, send=0.5)
    m.add(crash(2.4), 12.6, g=0.16, send=0.6)
    for f in (293.66, 440.0, 587.33):
        m.add(bell(f, 3.4), 12.6, g=0.15, send=1.0)
    m.add(pad([146.83, 220.0, 293.66, 349.23], 3.4, cut=1500), 12.6, g=0.3, send=0.6)
    return m.render(decay=3.0, wet=0.95)


def pale_corridor():
    m = Mix()
    t = np.arange(N) / SR
    low = lp(sine(55, T) + 0.8 * sine(77.8, T) + 0.5 * sine(41.2, T), 220)
    m.add(low * np.minimum(1, t / 2.5) * (0.7 + 0.3 * slow_mod(21, 0.3)), 0, g=0.5)
    flick = (slow_mod(5, 4) > 0.55).astype(float)
    flick = lp(flick, 40, 1)
    m.add(lp(saw(100, T, 8), 700) * flick * 0.12 * np.minimum(1, t / 1.5), 0, g=0.5)
    rs = RS(8)
    for _ in range(34):
        m.add(hp(noise(0.012, int(rs.rand() * 1e6)), 1500) * env(0.012, 0.003, 0.0003), rs.rand() * 11.5, pan=rs.rand() * 1.2 - 0.6, g=0.12)
    for tint in (3000.0,):
        for t0, d in ((4.6, 1.4), (8.2, 1.0)):
            m.add(sine(7100, d) * np.sin(np.pi * tt(d) / d) ** 2, t0, g=0.02, send=0.2)
    # heartbeat that speeds up, stops before the stinger
    t0, per = 1.0, 1.05
    while t0 < 10.8:
        th = lp(kick(), 90)
        m.add(th, t0, g=0.9, send=0.3)
        m.add(th, t0 + 0.2, g=0.55, send=0.3)
        per = max(0.52, per - 0.028)
        t0 += per
    # footsteps approaching
    for i in range(10):
        t0 = 3.0 + i * 0.92
        step = (lp(noise(0.2, 60 + i), 380) * env(0.2, 0.035, 0.002) + sine(68, 0.2) * env(0.2, 0.06))
        m.add(step, t0, pan=0.1 * (-1) ** i, g=0.1 + 0.05 * i, send=0.5)
    m.add(bp(noise(2.0, 17), 1800, 5200) * np.sin(np.pi * tt(2.0) / 2.0) ** 2 * 0.5, 5.9, pan=0.5, g=0.2, send=0.5)
    for t0 in (1.0, 5.2, 8.6):
        m.add(whoosh(1.5, 6), t0 - 0.4, g=0.1, send=0.5)
    m.add(riser(1.5, 3), 9.4, g=0.2, send=0.3)
    stinger = sum(lp(saw(f, 1.0, 12), 3500) for f in (220.0, 233.08, 311.13, 329.63)) * env(1.0, 0.3, 0.003)
    m.add(stinger, 10.9, g=0.2, send=0.6)
    m.add(boom(3.2) * 0.6, 10.9, g=0.7, send=0.4)
    # a held breath, then the logo hit
    m.add(boom(3.4), 12.6, g=1.0, send=0.6)
    m.add(pad([55, 77.8, 110, 155.6], 3.4, cut=500), 12.6, g=0.28, send=0.5)
    m.add(bell(220.0, 3.4), 12.6, g=0.12, send=1.0)
    m.add(bell(233.08, 3.4), 12.65, g=0.1, send=1.0)
    return m.render(decay=3.6, wet=1.1)


def skyhop():
    m = Mix()
    beat = 0.525
    chords = [[261.63, 329.63, 392.0, 523.25], [196.0, 246.94, 293.66, 392.0], [220.0, 261.63, 329.63, 440.0], [174.61, 220.0, 261.63, 349.23]]
    roots = [65.41, 49.0, 55.0, 43.65]
    for i in range(int(12.6 / (beat / 2))):
        t0 = i * beat / 2
        if i % 2 == 0 or i % 4 == 3:
            m.add(lp(saw(roots[int(t0 // (beat * 4)) % 4] * 2, 0.3, 8), 700) * env(0.3, 0.12, 0.003), t0, g=0.3)
    pat = [0, 1, 2, 3, 2, 1, 3, 2]
    for i in range(int(12.6 / (beat / 2))):
        t0 = i * beat / 2
        ch = chords[int(t0 // (beat * 4)) % 4]
        m.add(pluck(ch[pat[i % 8]] * 2, 0.9), t0, pan=-0.3 if i % 2 else 0.3, g=0.17, send=0.3)
    for b in range(int(12.6 / beat)):
        t0 = b * beat
        m.add(lp(kick(), 200), t0, g=0.55)
        if t0 >= beat * 4:
            m.add(hat(0.08, 0.015, 4), t0 + beat / 2, pan=0.3, g=0.09)
            if b % 2:
                m.add(clap(), t0, g=0.35, send=0.3)
    for i, c in enumerate([0, 1, 2, 3, 0, 1]):
        m.add(pad(chords[c][:3], beat * 4 + 0.6, kind="sine", cut=1400), max(0, i * beat * 4 - 0.2), g=0.12, send=0.4)
    for t0 in (3.2, 3.7, 4.2, 8.3, 8.7, 9.1, 9.5):
        m.add(bell(1318.5, 0.7) * 0.7, t0, pan=0.4, g=0.12, send=0.5)
        m.add(bell(1975.5, 0.9), t0 + 0.07, pan=0.4, g=0.1, send=0.5)
    for t0 in (1.6, 4.9, 7.4, 10.2):
        m.add(sweep(300, 950, 0.16) * env(0.16, 0.1, 0.004), t0, g=0.2, send=0.2)
    for t0 in (1.0, 5.0, 8.6):
        m.add(whoosh(1.2, 8), t0 - 0.35, g=0.13, send=0.3)
        for j, f in enumerate([523.25, 659.26, 783.99, 1046.5]):
            m.add(pluck(f, 1.0), t0 + j * 0.07, g=0.1, send=0.7)
    m.add(riser(2.0, 5), 10.6, g=0.16, send=0.3)
    m.add(boom() * 0.4, 12.6, g=0.7, send=0.4)
    m.add(crash(2.0), 12.6, g=0.12, send=0.6)
    for f in (523.25, 659.26, 783.99, 1046.5, 1318.5):
        m.add(bell(f, 3.2), 12.6, g=0.12, send=1.0)
    m.add(pad([261.63, 329.63, 392.0, 523.25], 3.4, kind="sine", cut=1600), 12.6, g=0.22, send=0.5)
    return m.render(decay=2.0, wet=0.8)

SCORES = {"hollow-lantern": hollow_lantern, "mossglen": mossglen, "starfall-drifters": starfall_drifters, "neon-overdrive": neon_overdrive, "ember-deck": ember_deck, "pale-corridor": pale_corridor, "skyhop": skyhop}


def main(games):
    for g in games:
        d = os.path.join(OUT, g)
        wav, src, dst = os.path.join(d, "track.wav"), os.path.join(d, "trailer.mp4"), os.path.join(d, "trailer_sound.mp4")
        master(SCORES[g](), wav)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=9,afade=t=out:st=15.3:d=0.7", "-c:a", "aac", "-b:a", "192k", "-t", str(T), "-movflags", "+faststart", dst], check=True)
        print(g, "->", dst)


if __name__ == "__main__":
    main(sys.argv[1:] or list(SCORES))
