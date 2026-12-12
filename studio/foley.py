"""Ambience and spot effects.

Where studio.samples has a CC0 field recording on disk it is used; everything
else (and everything, when nothing has been downloaded) is synthesised here
from noise, sines and simple physical models, reproducibly from a seed.

    amb(name, seconds, seed)  -> stereo float32 bed
    sfx(name, seed)           -> (stereo float32 one-shot, anchor_seconds)

``anchor`` is the moment inside the one-shot that should land on the cue
time (e.g. the boom at the end of a stone-grind).
"""
import zlib

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.signal import fftconvolve

from . import samples

SR = 48000


# ---------------------------------------------------------------- helpers
def _rng(seed):
    return np.random.default_rng(seed)


def shaped_noise(n, rng, lo=20.0, hi=20000.0, tilt=-1.0, order=4):
    """Noise with a band-pass [lo, hi] and a spectral tilt (dB/oct ~ 3*tilt)."""
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = 1e-6
    g = f ** (tilt / 2.0)
    g *= 1.0 / np.sqrt(1.0 + (lo / f) ** (2 * order))
    g *= 1.0 / np.sqrt(1.0 + (f / hi) ** (2 * order))
    x = np.fft.irfft(spec * g, n)
    return (x / (np.abs(x).max() + 1e-9)).astype(np.float32)


def lfo(n, rng, rate=0.2, depth=1.0, floor=0.0):
    """Smooth random modulator in [floor, 1] moving at about ``rate`` Hz."""
    m = max(4, int(n / SR * rate * 2) + 4)
    x = CubicSpline(np.arange(m), rng.random(m))(np.linspace(0, m - 1, n))
    x = (x - x.min()) / (x.max() - x.min() + 1e-9)
    return (floor + (1 - floor) * (1 - depth + depth * x)).astype(np.float32)


def stereo(mono_l, mono_r=None, width=1.0):
    if mono_r is None:
        mono_r = mono_l
    mid = (mono_l + mono_r) / 2
    side = (mono_l - mono_r) / 2 * width
    return np.stack([mid + side, mid - side], 1).astype(np.float32)


def pan(mono, p):
    """Constant-power pan, p in [-1, 1] (scalar or array)."""
    a = (np.asarray(p) + 1) * np.pi / 4
    return np.stack([mono * np.cos(a), mono * np.sin(a)], 1).astype(np.float32)


def env_ad(n, attack, decay, curve=4.0):
    t = np.arange(n) / SR
    e = np.minimum(t / max(attack, 1e-4), 1.0) * np.exp(-np.maximum(t - attack, 0) * curve / max(decay, 1e-3))
    return e.astype(np.float32)


def fade(x, fin=0.01, fout=0.05):
    n = len(x)
    a, b = int(fin * SR), int(fout * SR)
    w = np.ones(n, np.float32)
    if a > 0:
        w[:a] = np.linspace(0, 1, a)
    if b > 0:
        w[-b:] *= np.linspace(1, 0, b)
    return x * (w[:, None] if x.ndim == 2 else w)


def norm(x, peak=0.7):
    return (x / (np.abs(x).max() + 1e-9) * peak).astype(np.float32)


_IR = {}


def impulse(kind):
    if kind in _IR:
        return _IR[kind]
    rng = _rng({"room": 1, "hall": 2, "valley": 3, "cave": 4}[kind])
    rt, pre, hi = {"room": (0.5, 0.005, 6000), "hall": (2.6, 0.02, 5000), "valley": (3.5, 0.06, 3500),
                   "cave": (4.5, 0.03, 2500)}[kind]
    n = int(SR * rt * 1.2)
    ir = np.stack([shaped_noise(n, rng, 80, hi, -0.6), shaped_noise(n, rng, 80, hi, -0.6)], 1)
    t = np.arange(n) / SR
    ir *= np.exp(-6.9 * t / rt)[:, None]
    ir[: int(pre * SR)] = 0
    if kind == "valley":
        for d, g in ((0.33, 0.5), (0.71, 0.35), (1.24, 0.22)):
            k = int(d * SR)
            ir[k:k + 200] += g * np.hanning(200)[:, None] * rng.choice([-1, 1])
    ir /= np.sqrt((ir ** 2).sum(0)).max()
    _IR[kind] = ir.astype(np.float32)
    return _IR[kind]


def reverb(x, kind="hall", wet=0.3, tail=True):
    if x.ndim == 1:
        x = stereo(x)
    ir = impulse(kind)
    w = np.stack([fftconvolve(x[:, c], ir[:, c]) for c in (0, 1)], 1)
    n = len(w) if tail else len(x)
    out = np.zeros((n, 2), np.float32)
    out[: len(x)] += x * (1 - wet * 0.5)
    out += w[:n] * wet
    return out


def _tone(freq, n, phase=0.0):
    """Sine with a (possibly time-varying) frequency."""
    f = np.broadcast_to(np.asarray(freq, np.float64), (n,))
    return np.sin(2 * np.pi * np.cumsum(f) / SR + phase).astype(np.float32)


def _scatter(n, rng, rate, make, gain=(0.3, 1.0)):
    """Lay down randomly timed grains; make(rng) -> mono grain."""
    out = np.zeros((n, 2), np.float32)
    t = 0.0
    while True:
        t += rng.exponential(1.0 / rate)
        i = int(t * SR)
        if i >= n:
            break
        g = make(rng) * rng.uniform(*gain)
        g = pan(g, rng.uniform(-0.8, 0.8))
        j = min(n, i + len(g))
        out[i:j] += g[: j - i]
    return out


# ---------------------------------------------------------------- ambience
def _wind(n, rng, lo, hi, gust=0.12, whistle=0.0, low=0.0):
    out = np.zeros((n, 2), np.float32)
    for ch in (0, 1):
        a = shaped_noise(n, rng, lo, hi, -1.2) * lfo(n, rng, gust, 0.8, 0.15)
        b = shaped_noise(n, rng, lo * 2.5, hi * 1.8, -1.0) * lfo(n, rng, gust * 1.7, 0.9, 0.0) * 0.5
        out[:, ch] = a + b
    if whistle:
        f = 500 + 500 * lfo(n, rng, 0.15, 1.0)
        res = _tone(f, n) * shaped_noise(n, rng, 2, 30, 0) * lfo(n, rng, 0.2, 1.0) * whistle
        w = shaped_noise(n, rng, 400, 1400, 0) * lfo(n, rng, 0.25, 1.0) * whistle
        out += pan(res * 0.4 + w * 0.6, lfo(n, rng, 0.05) * 1.2 - 0.6)
    if low:
        out += stereo(shaped_noise(n, rng, 25, 120, -1.5) * lfo(n, rng, 0.1, 0.7, 0.3)) * low
    return out


def _waves(n, rng, period, lo, hi, rough=0.3):
    out = np.zeros((n, 2), np.float32)
    t = np.arange(n) / SR
    for ch in (0, 1):
        ph = rng.uniform(0, 1)
        per = period * (1 + 0.15 * (lfo(n, rng, 0.03) - 0.5))
        cyc = (np.cumsum(1.0 / (per * SR)) + ph) % 1.0
        e = np.where(cyc < 0.35, (cyc / 0.35) ** 2, np.exp(-(cyc - 0.35) * 5.0))
        wash = shaped_noise(n, rng, lo, hi, -1.3) * (0.15 + e)
        hiss = shaped_noise(n, rng, 2000, 9000, -0.5) * np.clip(e - 0.5, 0, 1) * rough
        out[:, ch] = wash + hiss
    return out


def _bubbles(n, rng, rate, f0=(500, 3000), gain=1.0):
    def blip(r):
        d = int(r.uniform(0.008, 0.04) * SR)
        f = r.uniform(*f0)
        x = _tone(np.linspace(f, f * r.uniform(1.1, 1.6), d), d) * env_ad(d, 0.002, d / SR, 5)
        return x
    return _scatter(n, rng, rate, blip) * gain


def _crickets(n, rng, voices=5):
    out = np.zeros((n, 2), np.float32)
    for _ in range(voices):
        f = rng.choice([2600, 3100, 4300, 4700, 5200]) * rng.uniform(0.97, 1.03)
        rate = rng.uniform(1.2, 2.6)
        t = np.arange(n) / SR
        ph = (t * rate + rng.uniform()) % 1.0
        pulses = np.zeros(n, np.float32)
        for k in range(rng.integers(2, 5)):
            c = 0.05 + k * 0.035 / rate * 2.2
            pulses += np.exp(-((ph - c) * rate / 0.012 / rate) ** 2 * 0.5 / (0.6 ** 2)).astype(np.float32)
        sig = _tone(f, n) * pulses * lfo(n, rng, 0.08, 0.9, 0.0)
        out += pan(sig, rng.uniform(-0.9, 0.9)) * rng.uniform(0.2, 0.6)
    return out


def _birds(n, rng, rate=0.8):
    def chirp(r):
        notes = r.integers(2, 7)
        f = r.uniform(2200, 5200)
        parts = []
        for _ in range(notes):
            d = int(r.uniform(0.04, 0.16) * SR)
            f1 = f * r.uniform(0.8, 1.3)
            sweep = np.linspace(f1, f1 * r.uniform(0.7, 1.4), d)
            sweep = sweep * (1 + 0.03 * np.sin(np.arange(d) / SR * 2 * np.pi * r.uniform(20, 45)))
            x = _tone(sweep, d) * np.hanning(d).astype(np.float32)
            parts += [x, np.zeros(int(r.uniform(0.02, 0.09) * SR), np.float32)]
        return np.concatenate(parts)
    dry = _scatter(n, rng, rate, chirp, gain=(0.15, 0.8))
    return reverb(dry, "valley", 0.35, tail=False)


def _creaks(n, rng, rate=0.25):
    def creak(r):
        d = int(r.uniform(0.25, 0.8) * SR)
        f = np.linspace(r.uniform(70, 160), r.uniform(90, 260), d)
        saw = 2 * ((np.cumsum(f) / SR) % 1.0) - 1
        x = saw.astype(np.float32) * shaped_noise(d, r, 300, 2500, -0.5) * np.hanning(d)
        return x * 3
    return reverb(_scatter(n, rng, rate, creak, gain=(0.2, 0.7)), "room", 0.2, tail=False)


def _drops(n, rng, rate):
    def drop(r):
        d = int(r.uniform(0.004, 0.02) * SR)
        return shaped_noise(d, r, 1500, 12000, 0) * env_ad(d, 0.0005, d / SR, 6)
    return _scatter(n, rng, rate, drop, gain=(0.1, 0.9))


def amb(name, seconds, seed=0):
    """Return a stereo ambience bed of the given length, RMS-normalised.

    A field recording is used when studio.samples has one on disk; otherwise the bed is synthesised.
    """
    n = int(seconds * SR)
    if samples.has_amb(name):
        return fade(samples.amb(name, seconds, seed), 0.02, 0.02)
    rng = _rng(zlib.crc32(name.encode()) % 100000 + seed * 7919)
    N = shaped_noise
    if name == "wind_soft":
        x = _wind(n, rng, 120, 1100, 0.1)
    elif name == "wind_cold":
        x = _wind(n, rng, 150, 1500, 0.14, whistle=0.5)
    elif name == "wind_high":
        x = _wind(n, rng, 90, 1800, 0.16, whistle=0.3, low=0.5)
    elif name == "wind_strong":
        x = _wind(n, rng, 70, 2400, 0.3, whistle=0.6, low=0.9) * 1.4
    elif name == "wind_flight":
        x = _wind(n, rng, 250, 3200, 0.5, whistle=0.2)
    elif name == "forest_roar":
        x = _wind(n, rng, 180, 5200, 0.35, low=0.4) + stereo(N(n, rng, 2500, 9000, -0.3) * lfo(n, rng, 0.6, 1.0)) * 0.5
    elif name == "sea_calm":
        x = _waves(n, rng, 7.0, 80, 1800, 0.25) + _bubbles(n, rng, 6, (300, 1200), 0.1)
    elif name == "sea_swell":
        x = _waves(n, rng, 9.5, 40, 1400, 0.4) * 1.3 + stereo(N(n, rng, 25, 90, -1.5)) * 0.4
    elif name == "water_lap":
        x = _waves(n, rng, 3.2, 300, 2600, 0.15) * 0.5 + _bubbles(n, rng, 10, (400, 1800), 0.25)
    elif name == "water_heavy":
        x = _waves(n, rng, 4.5, 40, 900, 0.2) * 1.2 + stereo(N(n, rng, 20, 70, -1.5) * lfo(n, rng, 0.2, 1.0)) * 0.7
    elif name == "stream":
        x = stereo(N(n, rng, 700, 7000, -0.8), N(n, rng, 700, 7000, -0.8)) * 0.35 + _bubbles(n, rng, 90, (500, 3200), 0.45)
    elif name == "river":
        x = stereo(N(n, rng, 90, 2600, -1.2) * lfo(n, rng, 0.1, 0.3, 0.6), N(n, rng, 90, 2600, -1.2) * lfo(n, rng, 0.1, 0.3, 0.6)) \
            + _bubbles(n, rng, 25, (300, 1500), 0.15)
    elif name == "waterfall_far":
        x = stereo(N(n, rng, 60, 1300, -1.5), N(n, rng, 60, 1300, -1.5))
    elif name == "waterfall_near":
        x = stereo(N(n, rng, 50, 9000, -0.9) * lfo(n, rng, 0.5, 0.15, 0.8), N(n, rng, 50, 9000, -0.9) * lfo(n, rng, 0.5, 0.15, 0.8))
    elif name == "rain_light":
        x = stereo(N(n, rng, 2500, 11000, -0.2), N(n, rng, 2500, 11000, -0.2)) * 0.12 + _drops(n, rng, 60)
    elif name == "rain_heavy":
        x = stereo(N(n, rng, 900, 12000, -0.4), N(n, rng, 900, 12000, -0.4)) * 0.5 + _drops(n, rng, 400) \
            + stereo(N(n, rng, 40, 200, -1.5)) * 0.25
    elif name == "night_insects":
        x = _crickets(n, rng, 6) + stereo(N(n, rng, 5000, 9000, 0)) * 0.02
    elif name == "birds_day":
        x = _birds(n, rng, 1.2)
    elif name == "birds_dawn":
        x = _birds(n, rng, 2.2)
    elif name == "birds_dawn_sparse":
        x = _birds(n, rng, 0.25)
    elif name == "room_hall":
        x = stereo(N(n, rng, 30, 350, -2.0), N(n, rng, 30, 350, -2.0)) + stereo(N(n, rng, 3000, 9000, 0)) * 0.02
        x = reverb(x, "hall", 0.5, tail=False)
    elif name == "room_warm":
        def crack(r):
            d = int(0.004 * SR)
            return N(d, r, 800, 9000, 0) * env_ad(d, 0.0003, 0.003, 6)
        x = stereo(N(n, rng, 40, 400, -2.0)) * 0.6 + _scatter(n, rng, 3, crack, (0.05, 0.4)) * 0.6
    elif name == "room_cold":
        x = stereo(N(n, rng, 40, 300, -2.0), N(n, rng, 40, 300, -2.0)) * 0.7 + stereo(N(n, rng, 4000, 9000, 0)) * 0.015
    elif name == "wood_creak":
        x = _creaks(n, rng, 0.3)
    elif name == "rumble_bed":
        t = np.arange(n) / SR
        sub = np.sin(2 * np.pi * 36.7 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.11 * t)) + 0.5 * np.sin(2 * np.pi * 55 * t + 1)
        x = stereo(sub.astype(np.float32) * 0.6 + N(n, rng, 20, 90, -1.5) * lfo(n, rng, 0.15, 0.7, 0.3))
    elif name == "air_celestial":
        t = np.arange(n) / SR
        x = np.zeros((n, 2), np.float32)
        for f, g in ((146.83, 0.5), (220.0, 0.45), (293.66, 0.5), (440.0, 0.3), (587.33, 0.28), (880.0, 0.14), (1174.66, 0.1)):
            for det in (-0.35, 0.35):
                ph = rng.uniform(0, 6.28)
                s = np.sin(2 * np.pi * (f + det) * t + ph).astype(np.float32) * lfo(n, rng, 0.08, 0.9, 0.05) * g
                x += pan(s, rng.uniform(-0.7, 0.7))
        x = x * 0.25 + stereo(N(n, rng, 6000, 12000, 0) * lfo(n, rng, 0.3, 1.0), N(n, rng, 6000, 12000, 0) * lfo(n, rng, 0.3, 1.0)) * 0.03
        x = reverb(x, "hall", 0.6, tail=False)
    else:
        raise KeyError(f"unknown ambience {name!r}")
    x = x[:n]
    rms = np.sqrt((x ** 2).mean()) + 1e-9
    return fade((x * (0.08 / rms)).clip(-1, 1).astype(np.float32), 0.02, 0.02)


# ---------------------------------------------------------------- one-shots
def _modal(freqs, decays, gains, seconds, rng=None, jitter=0.0):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    x = np.zeros(n, np.float32)
    for f, d, g in zip(freqs, decays, gains):
        if rng is not None and jitter:
            f = f * (1 + rng.uniform(-jitter, jitter))
        x += (np.sin(2 * np.pi * f * t) * np.exp(-t * 6.9 / d) * g).astype(np.float32)
    return x


def _pluck(freq, seconds, rng, bright=0.5, bend=0.0):
    """Karplus-Strong string."""
    n = int(seconds * SR)
    period = int(SR / freq)
    buf = shaped_noise(period, rng, 60, 2000 + 9000 * bright, -0.5)
    out = np.empty(n, np.float32)
    for i in range(0, n, period):
        out[i:i + period] = buf[: min(period, n - i)]
        buf = 0.996 * 0.5 * (buf + np.roll(buf, 1))
    if bend:
        t = np.arange(n) / SR
        idx = np.clip(np.arange(n) * (1 + bend * np.exp(-t * 6)), 0, n - 1)
        out = np.interp(idx, np.arange(n), out).astype(np.float32)
    return out * env_ad(n, 0.002, seconds, 3)


def _voice(f0, n, rng, formants, rough=0.0, breath=0.05):
    """Crude animal voice: harmonic source through formant resonators."""
    f = np.broadcast_to(np.asarray(f0, np.float64), (n,)).copy()
    if rough:
        f *= 1 + rough * shaped_noise(n, rng, 15, 90, 0)
    ph = np.cumsum(f) / SR
    src = (2 * (ph % 1.0) - 1).astype(np.float32) + breath * rng.standard_normal(n).astype(np.float32)
    spec = np.fft.rfft(src)
    fr = np.fft.rfftfreq(n, 1 / SR)
    g = np.zeros_like(fr)
    for fc, bw, a in formants:
        g += a / (1 + ((fr - fc) / bw) ** 2)
    return np.fft.irfft(spec * g, n).astype(np.float32)


def sfx(name, seed=0):
    """(stereo one-shot peaking at 0.8, anchor seconds); a real recording when studio.samples has one."""
    if samples.has_sfx(name):
        x, anchor = samples.sfx(name, seed)
        return fade(norm(x, 0.8), 0.002, 0.05), anchor
    rng = _rng(zlib.crc32(name.encode()) % 100000 + seed * 104729)
    N = shaped_noise
    anchor = 0.0
    if name == "drum_deep":
        n = int(2.6 * SR)
        t = np.arange(n) / SR
        body = _tone(55 + 45 * np.exp(-t * 30), n) * np.exp(-t * 3.2)
        skin = _tone(148 + 30 * np.exp(-t * 40), n) * np.exp(-t * 7) * 0.4
        hit = N(n, rng, 200, 3500, -0.5) * np.exp(-t * 70) * 0.7
        x = reverb(body + skin + hit, "hall", 0.35)
    elif name == "bell_temple":
        base = 98.0
        r = [0.5, 1.0, 1.19, 1.5, 2.0, 2.51, 3.01, 4.17, 5.43, 6.8]
        x = _modal([base * k for k in r] + [base * k * 1.004 for k in r[:5]], [9, 8, 6, 5, 4.5, 3, 2.5, 1.8, 1.2, 0.9] + [9, 8, 6, 5, 4.5],
                   [0.5, 1, 0.6, 0.4, 0.7, 0.3, 0.3, 0.2, 0.15, 0.1] + [0.4, 0.8, 0.4, 0.3, 0.5], 9.0)
        x[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
        x = reverb(x, "valley", 0.4)
    elif name == "bell_bronze":
        base = rng.choice([293.66, 440.0, 587.33])
        r = [1.0, 1.2, 2.0, 2.4, 2.99, 4.02, 5.3]
        x = _modal([base * k for k in r] + [base * 1.003], [4, 3, 3, 2, 1.6, 1.1, 0.7, 4], [1, 0.5, 0.6, 0.25, 0.3, 0.2, 0.1, 0.7], 5.0)
        x = reverb(x + N(len(x), rng, 2000, 9000, 0) * env_ad(len(x), 0.0005, 0.02, 6) * 0.3, "hall", 0.45)
    elif name == "chime_stone":
        base = rng.choice([880.0, 1174.66, 1318.5])
        x = _modal([base, base * 2.76, base * 5.4, base * 8.9], [1.6, 0.8, 0.35, 0.15], [1, 0.45, 0.25, 0.1], 2.2)
        x = reverb(x + N(len(x), rng, 3000, 12000, 0) * env_ad(len(x), 0.0003, 0.008, 6) * 0.5, "hall", 0.5)
    elif name == "gong":
        n = int(7 * SR)
        t = np.arange(n) / SR
        x = np.zeros(n, np.float32)
        for _ in range(70):
            f = rng.uniform(70, 3200)
            bloom = 1 - np.exp(-t * (2 + 6 * (300 / (f + 100))))
            x += (np.sin(2 * np.pi * f * (1 + 0.004 * np.exp(-t * 3)) * t + rng.uniform(0, 6.28))
                  * np.exp(-t * (0.5 + f / 900)) * bloom / (1 + f / 500)).astype(np.float32)
        x += _tone(73.4, n) * np.exp(-t * 0.7) * 2.5
        x = reverb(x, "hall", 0.4)
    elif name == "cloth_rustle":
        n = int(1.6 * SR)
        x = np.zeros(n, np.float32)
        for _ in range(7):
            d = int(rng.uniform(0.2, 0.6) * SR)
            i = rng.integers(0, n - d)
            x[i:i + d] += N(d, rng, 1200, 7000, -0.4) * np.hanning(d) * rng.uniform(0.3, 1)
        x = reverb(x, "hall", 0.4)
    elif name == "gate_boom":
        n = int(3 * SR)
        t = np.arange(n) / SR
        x = _tone(40 + 22 * np.exp(-t * 18), n) * np.exp(-t * 2.4) + N(n, rng, 80, 900, -1) * np.exp(-t * 14) * 0.9 \
            + N(n, rng, 600, 4000, -0.5) * np.exp(-t * 60) * 0.3
        x = reverb(x, "cave", 0.5)
    elif name == "cup_clink":
        a = _modal([2350, 5210, 7900], [0.25, 0.15, 0.08], [1, 0.5, 0.3], 0.5)
        b = _modal([2610, 5630, 8400], [0.22, 0.14, 0.07], [1, 0.5, 0.3], 0.5)
        x = np.concatenate([a, np.zeros(int(0.11 * SR), np.float32), b * 0.8])
        x = reverb(x, "room", 0.25)
    elif name == "whoosh_soft":
        n = int(1.8 * SR)
        t = np.linspace(0, 1, n)
        e = np.sin(np.pi * t) ** 2
        lo = N(n, rng, 200, 900, -1) * (1 - t) + N(n, rng, 700, 4000, -0.8) * np.sin(np.pi * t) + N(n, rng, 300, 1500, -1) * t
        x = reverb(pan(lo * e, np.linspace(-0.7, 0.7, n)), "hall", 0.3)
        anchor = 0.9
    elif name == "rumble_low":
        n = int(4.5 * SR)
        t = np.linspace(0, 1, n)
        x = (N(n, rng, 20, 110, -1.5) + 0.5 * _tone(33 + 4 * np.sin(np.arange(n) / SR * 3), n)) * np.sin(np.pi * t) ** 1.5
        x = stereo(x)
    elif name == "gibbon":
        # a gibbon's song heard across a gorge: rising whoops, each a little higher and shorter than the last
        parts = []
        for i in range(int(rng.integers(5, 8))):
            d = int(rng.uniform(0.5, 0.85) * (1 - 0.05 * i) * SR)
            t = np.linspace(0, 1, d)
            f0 = rng.uniform(430, 520) + 22 * i
            f = f0 * (1 + rng.uniform(0.9, 1.4) * t ** rng.uniform(1.3, 2.2))
            f = f * (1 + 0.006 * np.sin(2 * np.pi * rng.uniform(5, 8) * t * d / SR) + 0.004 * N(d, rng, 3, 25, 0))
            tone = _tone(f, d) + 0.18 * _tone(2 * f, d) + 0.05 * _tone(3 * f, d)
            e = np.minimum(t / 0.12, 1) ** 1.5 * np.minimum((1 - t) / 0.2, 1) ** 0.8 * (0.85 + 0.15 * N(d, rng, 4, 20, 0))
            parts += [(tone + 0.06 * N(d, rng, 500, 2500, -0.5)) * e * rng.uniform(0.7, 1.0),
                      np.zeros(int(rng.uniform(0.12, 0.3) * SR), np.float32)]
        x = np.concatenate(parts).astype(np.float32)
        spec = np.fft.rfft(x)
        x = np.fft.irfft(spec / (1 + (np.fft.rfftfreq(len(x), 1 / SR) / 2600) ** 4), len(x)).astype(np.float32)
        x = reverb(x, "valley", 0.8)
    elif name == "wood_knock":
        x = _modal([720, 1160, 1890], [0.09, 0.06, 0.04], [1, 0.6, 0.3], 0.3) + N(int(0.3 * SR), rng, 800, 6000, 0) * env_ad(int(0.3 * SR), 0.0003, 0.006, 6) * 0.6
        x = reverb(x, "valley", 0.25)
    elif name in ("rooster", "rooster_far"):
        syl = [(0.16, 520, 640), (0.14, 640, 700), (0.22, 700, 820), (0.95, 830, 560)]
        parts = []
        for d, f1, f2 in syl:
            m = int(d * SR)
            f = np.linspace(f1, f2, m)
            if d > 0.5:
                f = np.concatenate([np.linspace(f1, f1 * 1.04, m // 4), np.linspace(f1 * 1.04, f2, m - m // 4)])
            v = _voice(f, m, rng, [(1150, 220, 1.0), (2500, 350, 0.7), (3600, 500, 0.3)], rough=0.035, breath=0.08)
            e = np.hanning(m) ** 0.45 if d < 0.5 else np.concatenate([np.hanning(m // 3 * 2)[: m // 3] ** 0.5, np.linspace(1, 0, m - m // 3) ** 1.5])
            parts += [v * e, np.zeros(int(0.035 * SR), np.float32)]
        x = np.concatenate(parts)
        x = reverb(norm(x), "valley", 0.6 if name == "rooster" else 0.9)
        if name == "rooster_far":
            spec = np.fft.rfft(x, axis=0)
            fr = np.fft.rfftfreq(len(x), 1 / SR)
            x = np.fft.irfft(spec * (1 / (1 + (fr / 1800) ** 2))[:, None], len(x), axis=0).astype(np.float32)
    elif name == "bear_roar":
        n = int(2.4 * SR)
        t = np.linspace(0, 1, n)
        f = 95 - 30 * t + 18 * np.sin(np.pi * t)
        v = _voice(f, n, rng, [(420, 160, 1.0), (950, 260, 0.6), (2300, 600, 0.25)], rough=0.12, breath=0.35)
        trem = 0.55 + 0.45 * np.abs(np.sin(2 * np.pi * (28 + 10 * t) * t * 2.4))
        e = np.minimum(t / 0.08, 1) * (1 - t) ** 0.6
        x = reverb(norm(v * trem * e) + stereo(N(n, rng, 30, 100, -1.5) * e)[:, 0] * 0.3, "valley", 0.45)
    elif name == "dragon_moan":
        n = int(5.5 * SR)
        t = np.linspace(0, 1, n)
        f = 52 + 30 * np.sin(np.pi * t) ** 2 - 12 * t + 1.5 * np.sin(2 * np.pi * 4.2 * t * 5.5)
        v = _voice(f, n, rng, [(180 + 200 * t.mean(), 120, 1.0), (520, 200, 0.6), (1300, 400, 0.2)], rough=0.05, breath=0.15)
        e = np.sin(np.pi * t) ** 0.8
        sub = _tone(f / 2, n) * e * 0.8
        x = reverb(norm(v * e) * 0.8 + sub * 0.5, "cave", 0.6)
        anchor = 0.6
    elif name == "rockfall":
        n = int(5 * SR)
        t = np.linspace(0, 1, n)
        dens = np.exp(-((t - 0.25) / 0.25) ** 2)

        def rock(r):
            f = r.uniform(90, 900)
            return _modal([f, f * 2.3, f * 3.7], [0.12, 0.07, 0.04], [1, 0.5, 0.3], 0.25) + N(int(0.25 * SR), r, 300, 5000, -0.5) * env_ad(int(0.25 * SR), 0.0005, 0.03, 5)
        x = _scatter(n, rng, 45, rock) * dens[:, None]
        x += stereo(N(n, rng, 25, 160, -1.3) * dens ** 0.5) * 2.0 + stereo(N(n, rng, 1500, 8000, -0.5) * dens) * 0.3
        x = reverb(x, "valley", 0.35)
        anchor = 0.3
    elif name in ("thunder_far", "thunder_crack"):
        n = int(7.5 * SR)
        t = np.arange(n) / SR
        roll = N(n, rng, 22, 260, -1.6) * lfo(n, rng, 1.6, 1.0) * np.exp(-t * 0.55)
        if name == "thunder_crack":
            crack = np.zeros(n, np.float32)
            for d0, g in ((0.0, 1.0), (0.07, 0.6), (0.16, 0.8), (0.33, 0.5), (0.58, 0.35)):
                i = int(d0 * SR)
                m = int(0.25 * SR)
                crack[i:i + m] += N(m, rng, 150, 9000, -0.7) * np.exp(-np.arange(m) / SR * 22) * g
            x = stereo(crack * 1.3 + roll * 1.4, crack * 1.3 + N(n, rng, 22, 260, -1.6) * lfo(n, rng, 1.6, 1.0) * np.exp(-t * 0.55) * 1.4)
        else:
            x = stereo(roll * np.minimum(t / 0.6, 1))
        x = reverb(x, "valley", 0.5)
    elif name == "stone_boom":
        g = int(2.6 * SR)
        tt = np.linspace(0, 1, g)
        grind = N(g, rng, 35, 700, -1.2) * (0.3 + 0.7 * lfo(g, rng, 9, 1.0)) * tt ** 1.5
        n = int(5 * SR)
        t = np.arange(n) / SR
        boom = _tone(32 + 26 * np.exp(-t * 9), n) * np.exp(-t * 1.3) * 1.6 + N(n, rng, 40, 1200, -1.1) * np.exp(-t * 5) + N(n, rng, 500, 6000, -0.6) * np.exp(-t * 28) * 0.5
        x = reverb(np.concatenate([grind * 0.6, boom]), "cave", 0.55)
        anchor = 2.6
    elif name == "zither_pluck":
        f = rng.choice([73.42, 98.0, 110.0, 146.83])
        x = _pluck(f, 3.2, rng, 0.35, bend=0.012)
        hi = _pluck(f * 2, 2.5, rng, 0.5)
        x[: len(hi)] += 0.4 * hi
        x = reverb(x, "hall", 0.45)
    elif name == "phoenix_cry":
        n = int(1.9 * SR)
        t = np.linspace(0, 1, n)
        f = 2300 + 1300 * np.sin(np.pi * t) ** 2 - 500 * t + 40 * np.sin(2 * np.pi * 9 * t * 1.9)
        x = (_tone(f, n) + 0.35 * _tone(2 * f, n) + 0.12 * _tone(3 * f, n)) * np.sin(np.pi * t) ** 0.6
        x = reverb(x, "valley", 0.7)
    elif name == "shatter":
        n = int(2.2 * SR)

        def ping(r):
            f = r.uniform(2200, 11000)
            return _modal([f, f * 1.7], [r.uniform(0.05, 0.5), 0.05], [1, 0.4], 0.6)
        t = np.linspace(0, 1, n)
        x = _scatter(n, rng, 140, ping, (0.1, 1.0)) * np.exp(-t * 6)[:, None]
        x[: int(0.03 * SR)] += stereo(N(int(0.03 * SR), rng, 800, 14000, 0) * np.exp(-np.arange(int(0.03 * SR)) / SR * 120)) * 3
        x = reverb(x, "hall", 0.5)
    elif name == "heartbeat":
        n = int(0.7 * SR)
        t = np.arange(n) / SR
        x = _tone(58, n) * np.exp(-((t - 0.05) / 0.035) ** 2) + 0.8 * _tone(46, n) * np.exp(-((t - 0.33) / 0.04) ** 2)
        x = stereo(x)
    else:
        raise KeyError(f"unknown effect {name!r}")
    if x.ndim == 1:
        x = stereo(x)
    return fade(norm(x, 0.8), 0.002, 0.05), anchor


AMBIENCES = ["wind_soft", "wind_cold", "wind_high", "wind_strong", "wind_flight", "forest_roar", "sea_calm", "sea_swell",
             "water_lap", "water_heavy", "stream", "river", "waterfall_far", "waterfall_near", "rain_light", "rain_heavy",
             "night_insects", "birds_day", "birds_dawn", "birds_dawn_sparse", "room_hall", "room_warm", "room_cold",
             "wood_creak", "rumble_bed", "air_celestial"]
EFFECTS = ["drum_deep", "bell_temple", "bell_bronze", "chime_stone", "gong", "cloth_rustle", "gate_boom", "cup_clink",
           "whoosh_soft", "rumble_low", "gibbon", "wood_knock", "rooster", "rooster_far", "bear_roar", "dragon_moan",
           "rockfall", "thunder_far", "thunder_crack", "stone_boom", "zither_pluck", "phoenix_cry", "shatter", "heartbeat"]

if __name__ == "__main__":
    import sys
    import soundfile as sf
    out = sys.argv[1]
    for a in AMBIENCES:
        sf.write(f"{out}/amb_{a}.wav", amb(a, 8.0), SR)
    for e in EFFECTS:
        x, an = sfx(e)
        sf.write(f"{out}/sfx_{e}.wav", x, SR)
        print(e, round(len(x) / SR, 2), "s anchor", an)
