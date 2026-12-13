"""2.5D motion from a key frame: depth-parallax camera moves plus atmosphere.

A still and its depth map are re-projected for every output frame (inverse
warp, fixed-point iteration on the depth-dependent displacement), then
depth-aware fog, light rays, bloom, weather and particles are composited and
the frame is graded.  Frames are piped straight into ffmpeg.

    python -m studio.motion films/tianmu            # all shots, 4 workers
    python -m studio.motion films/tianmu --only A05 --preview
"""
import argparse
import json
import math
import subprocess
import time
import zlib
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

from . import load_film, work_dir

W, H = 1920, 1080
HW, HH = W // 2, H // 2


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def seed_of(*parts):
    return zlib.crc32("|".join(map(str, parts)).encode()) & 0x7FFFFFFF


# ------------------------------------------------------------------ noise
class Noise:
    """Tileable fractal noise texture, sampled with scrolling and scaling."""

    def __init__(self, seed, size=512, beta=2.2):
        rng = np.random.default_rng(seed)
        f = np.fft.fftfreq(size)
        fx, fy = np.meshgrid(f, f)
        r = np.sqrt(fx * fx + fy * fy)
        r[0, 0] = 1
        spec = (rng.standard_normal((size, size)) + 1j * rng.standard_normal((size, size))) / r ** (beta / 2)
        spec[0, 0] = 0
        x = np.fft.ifft2(spec).real
        lo, hi = np.percentile(x, [2, 98])
        self.tex = np.clip((x - lo) / (hi - lo), 0, 1).astype(np.float32)
        self.size = size

    def sample(self, w, h, scale=1.0, ox=0.0, oy=0.0, aspect=16 / 9):
        """(h, w) float32; ``scale`` = how many texture tiles span the frame width."""
        xs = (np.arange(w, dtype=np.float32) / w * scale + ox) * self.size
        ys = (np.arange(h, dtype=np.float32) / h * scale / aspect + oy) * self.size
        mx, my = np.meshgrid(xs % self.size, ys % self.size)
        return cv2.remap(self.tex, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


# ------------------------------------------------------------------ camera
def camera(preset, u, rng_t=None):
    """Camera state at normalised time u in [0, 1]."""
    c = dict(z=1.0, px=0.0, py=0.0, sx=0.0, sy=0.0, k=0.0, roll=0.0)
    a = 2 * u - 1  # -1 .. 1
    if preset == "push":
        c.update(z=1.02 + 0.075 * u, k=0.07 * u)
    elif preset == "push_slow":
        c.update(z=1.02 + 0.04 * u, k=0.04 * u)
    elif preset == "pull":
        c.update(z=1.10 - 0.075 * u, k=0.07 * (1 - u))
    elif preset == "pull_big":
        c.update(z=1.22 - 0.19 * u, k=0.10 * (1 - u), sy=0.006 * a, py=-0.012 * a)
    elif preset in ("truck_l", "truck_r"):
        d = -1 if preset == "truck_l" else 1
        c.update(z=1.05, sx=-0.016 * a * d, px=0.008 * a * d)
    elif preset in ("ped_up", "ped_down"):
        d = -1 if preset == "ped_up" else 1
        c.update(z=1.07, sy=-0.014 * a * d, py=0.016 * a * d)
    elif preset == "tilt_up":
        c.update(z=1.13, py=0.045 * -a, sy=0.008 * a, k=0.02 * u)
    elif preset in ("arc_l", "arc_r"):
        d = -1 if preset == "arc_l" else 1
        c.update(z=1.07, sx=-0.024 * a * d, px=0.004 * a * d, roll=0.25 * a * d)
    elif preset == "roll_cw":
        c.update(z=1.12 + 0.02 * u, roll=-0.8 + 3.2 * u, sx=0.008 * a)
    elif preset == "handheld":
        c.update(z=1.06 + 0.01 * u, k=0.02 * u)
    else:  # static
        c.update(z=1.02 + 0.012 * u)
    return c


def jitter(t, seed, amp, freq):
    """Smooth pseudo-random 2D jitter (sum of sines) for handheld / shake."""
    rng = np.random.default_rng(seed)
    x = y = 0.0
    for i in range(4):
        fx, fy = rng.uniform(0.6, 1.6, 2) * freq * (1 + i * 0.7)
        px, py = rng.uniform(0, 6.28, 2)
        x += math.sin(2 * math.pi * fx * t + px) / (1 + i)
        y += math.sin(2 * math.pi * fy * t + py) / (1 + i)
    return x * amp, y * amp


class Warper:
    def __init__(self, img, depth, masks=None, focus=None):
        self.img = img  # uint8 BGR, source resolution
        self.hs, self.ws = img.shape[:2]
        d = cv2.dilate(depth, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        self.depth = cv2.GaussianBlur(d, (0, 0), 3.0).astype(np.float32)
        self.focus = float(np.median(depth)) if focus is None else focus
        self.masks = masks or {}
        xs = (np.arange(HW, dtype=np.float32) + 0.5) / HW - 0.5
        ys = (np.arange(HH, dtype=np.float32) + 0.5) / HH - 0.5
        self.nx, self.ny = np.meshgrid(xs, ys)
        self.aspect = W / H

    def maps(self, c):
        """Half-res source maps (pixels) + warped depth for camera state c."""
        nx, ny = self.nx, self.ny
        if c["roll"]:
            th = math.radians(c["roll"])
            cs, sn = math.cos(th), math.sin(th)
            x = nx * self.aspect
            nx, ny = (x * cs + ny * sn) / self.aspect, -x * sn + ny * cs
        wx = nx / c["z"] + c["px"]
        wy = ny / c["z"] + c["py"]
        ux, uy = wx, wy
        for _ in range(3):
            mx = ((ux + 0.5) * self.ws - 0.5).astype(np.float32)
            my = ((uy + 0.5) * self.hs - 0.5).astype(np.float32)
            d = cv2.remap(self.depth, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - self.focus
            ux = wx - d * (c["sx"] + c["k"] * ux)
            uy = wy - d * (c["sy"] + c["k"] * uy)
        mx = ((ux + 0.5) * self.ws - 0.5).astype(np.float32)
        my = ((uy + 0.5) * self.hs - 0.5).astype(np.float32)
        return mx, my

    def render(self, c):
        mx, my = self.maps(c)
        depth = cv2.remap(self.depth, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        masks = {k: cv2.remap(v, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for k, v in self.masks.items()}
        fx = cv2.resize(mx, (W, H), interpolation=cv2.INTER_LINEAR)
        fy = cv2.resize(my, (W, H), interpolation=cv2.INTER_LINEAR)
        frame = cv2.remap(self.img, fx, fy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
        return frame, depth, masks, (fx, fy)


# ------------------------------------------------------------------ grades
GRADES = {
    # name: (gain bgr, contrast, saturation, lift, vignette, fog/haze colour bgr 0-1)
    "neutral": ((1, 1, 1), 1.04, 1.0, 0.0, 0.22, (0.80, 0.80, 0.80)),
    "cold_gold": ((1.03, 1.0, 0.98), 1.06, 0.92, 0.0, 0.30, (0.86, 0.84, 0.82)),
    "amber_night": ((0.97, 1.0, 1.04), 1.06, 1.02, 0.0, 0.34, (0.30, 0.38, 0.52)),
    "sea_night": ((1.04, 1.0, 0.97), 1.05, 0.9, 0.0, 0.36, (0.34, 0.33, 0.30)),
    "sea_grey": ((1.02, 1.0, 0.98), 1.02, 0.85, 0.01, 0.26, (0.80, 0.79, 0.76)),
    "warm_gold": ((0.96, 1.0, 1.04), 1.05, 1.04, 0.0, 0.26, (0.70, 0.82, 0.92)),
    "rose_gold": ((0.98, 0.99, 1.05), 1.05, 1.06, 0.0, 0.26, (0.72, 0.74, 0.95)),
    "epic_gold": ((1.0, 1.0, 1.02), 1.08, 1.04, 0.0, 0.28, (0.92, 0.90, 0.88)),
    "moon_blue": ((1.06, 1.0, 0.95), 1.06, 0.92, 0.0, 0.34, (0.62, 0.55, 0.48)),
    "dawn_jade": ((1.02, 1.02, 0.97), 1.04, 0.96, 0.0, 0.28, (0.80, 0.82, 0.76)),
    "vermilion": ((0.95, 1.0, 1.06), 1.07, 1.08, 0.0, 0.28, (0.55, 0.72, 1.0)),
    "storm": ((1.04, 1.02, 0.94), 1.12, 0.82, -0.01, 0.40, (0.36, 0.38, 0.34)),
    "gold_burst": ((0.94, 1.0, 1.06), 1.08, 1.04, 0.0, 0.34, (0.55, 0.80, 1.0)),
    "celestial": ((0.99, 1.0, 1.03), 1.02, 1.06, 0.015, 0.18, (0.90, 0.95, 1.0)),
    "grey_dawn": ((1.03, 1.0, 0.97), 1.0, 0.72, 0.01, 0.30, (0.74, 0.72, 0.70)),
    "grey_gold": ((1.0, 1.0, 1.01), 1.03, 0.9, 0.0, 0.28, (0.78, 0.82, 0.88)),
    "clear_gold": ((0.98, 1.0, 1.04), 1.07, 1.06, 0.0, 0.24, (0.86, 0.92, 1.0)),
    "jade_gold": ((0.98, 1.03, 1.0), 1.06, 1.05, 0.0, 0.26, (0.80, 0.92, 0.90)),
}

_VIG = {}


def vignette(strength):
    if strength not in _VIG:
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        r2 = ((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2
        _VIG[strength] = (1 - strength * np.clip(r2 / 2, 0, 1) ** 1.3)[..., None].astype(np.float32)
    return _VIG[strength]


def grade(frame, g, dusk=0.0):
    """frame float32 BGR 0-1 -> graded float32."""
    gain, con, sat, lift, vig, _ = g
    f = frame * np.asarray(gain, np.float32)
    if dusk:
        f = f * (1 - 0.62 * dusk) * np.asarray((1.0 + 0.25 * dusk, 1.0, 1.0 - 0.22 * dusk), np.float32)
    f = (f - 0.5) * con + 0.5 + lift
    if sat != 1.0 or dusk:
        s = sat * (1 - 0.3 * dusk)
        l = (f @ np.asarray((0.114, 0.587, 0.299), np.float32))[..., None]
        f = l + (f - l) * s
    return f * vignette(vig)


# ------------------------------------------------------------------ fx
class Particles:
    """Soft sprites drawn on a half-res layer."""

    def __init__(self, seed, n, kind):
        r = np.random.default_rng(seed)
        self.kind = kind
        self.x = r.random(n).astype(np.float32)
        self.y = r.random(n).astype(np.float32)
        self.z = r.random(n).astype(np.float32)  # 0 far .. 1 near
        self.ph = r.random(n).astype(np.float32) * 6.28
        self.rot = r.random(n).astype(np.float32) * 180
        self.n = n

    def draw(self, layer, t, wind=(0.02, 0.1), size=2.0, color=(1, 1, 1), sway=0.01, twinkle=0.0, streak=0.0):
        vx, vy = wind
        sp = 0.4 + 0.9 * self.z
        x = (self.x + vx * t * sp + sway * np.sin(t * 1.3 + self.ph)) % 1.0
        y = (self.y + vy * t * sp + sway * 0.5 * np.cos(t * 0.9 + self.ph)) % 1.0
        px = (x * (HW + 40) - 20).astype(np.int32)
        py = (y * (HH + 40) - 20).astype(np.int32)
        rad = size * (0.5 + 1.4 * self.z)
        for i in range(self.n):
            a = 0.35 + 0.65 * self.z[i]
            if twinkle:
                a *= max(0.0, math.sin(t * (2 + 3 * self.z[i]) * twinkle + self.ph[i])) ** 3
                if a < 0.03:
                    continue
            col = tuple(float(c * a) for c in color)
            if streak:
                L = streak * (0.6 + self.z[i])
                dx, dy = vx / (abs(vx) + abs(vy) + 1e-6) * L, vy / (abs(vx) + abs(vy) + 1e-6) * L
                cv2.line(layer, (int(px[i]), int(py[i])), (int(px[i] - dx), int(py[i] - dy)), col, 1, cv2.LINE_AA)
            elif self.kind == "leaf":
                ang = self.rot[i] + t * 90 * (0.5 + self.z[i])
                cv2.ellipse(layer, (int(px[i]), int(py[i])), (max(1, int(rad[i] * 1.6)), max(1, int(rad[i] * 0.7 * abs(math.cos(t * 2 + self.ph[i])) + 1))),
                            ang, 0, 360, col, -1, cv2.LINE_AA)
            else:
                cv2.circle(layer, (int(px[i]), int(py[i])), max(1, int(rad[i])), col, -1, cv2.LINE_AA)


def bolt(layer, rng, x0, y0=0, y1=None, width=2):
    """Draw a branching lightning bolt on a half-res layer."""
    y1 = HH * 0.75 if y1 is None else y1
    pts = [(x0, y0)]
    x, y = x0, y0
    while y < y1:
        y += rng.uniform(8, 26)
        x += rng.normal(0, 14)
        pts.append((x, y))
        if rng.random() < 0.18 and width > 1:
            bolt(layer, rng, x, y, min(y1, y + rng.uniform(60, 160)), 1)
    cv2.polylines(layer, [np.asarray(pts, np.int32)], False, (1.0, 1.0, 1.0), width, cv2.LINE_AA)


def pose_flow(a, b):
    """Dense motion from still a to still b (same framing, the actor has moved): b(x + f(x)) ~ a(x).

    The rough stand-in for studio.flow, used when a shot has no flow file.  Smoothed, and faded to zero
    where forward and backward estimates disagree or the jump is too large to be a movement, so that
    those places fall back to a plain dissolve."""
    h, w = a.shape[:2]
    k = 0.5
    ga = cv2.cvtColor(cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    gb = cv2.cvtColor(cv2.resize(b, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    fab, fba = dis.calc(ga, gb, None), dis.calc(gb, ga, None)
    gx, gy = np.meshgrid(np.arange(ga.shape[1], dtype=np.float32), np.arange(ga.shape[0], dtype=np.float32))
    back = cv2.remap(fba, gx + fab[..., 0], gy + fab[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    err = np.linalg.norm(fab + back, axis=2)
    ok = sstep(5.0, 1.5, err) * sstep(70.0, 35.0, np.linalg.norm(fab, axis=2))
    ok = cv2.GaussianBlur(ok.astype(np.float32), (0, 0), 5)
    f = cv2.GaussianBlur(fab * ok[..., None], (0, 0), 3)
    return (cv2.resize(f, (w, h), interpolation=cv2.INTER_LINEAR) / k).astype(np.float32)


class Recede:
    """A figure that walks away.  The first still shows it near, the second (an edit of the first) far off.

    The figure is cut out of the first still where the two differ, and shrunk toward the vanishing point over
    the second, so it is seen to go: at an even pace, with the bob of a walk, paling into the distance, until
    it stands where the second still has it.  If the second still shows the place without the figure (`gone`),
    the figure is not handed over at the end: it walks on for as long as the shot lasts."""

    def __init__(self, a, b, x0, y0, x1, y1, scale, wash=0.4, reach=0.02, gone=False, hand=0.86):
        hs, ws = a.shape[:2]
        p0, p1 = np.array([x0 * ws, y0 * hs]), np.array([x1 * ws, y1 * hs])
        diff = np.abs(cv2.GaussianBlur(a, (0, 0), 1.5).astype(np.float32) - cv2.GaussianBlur(b, (0, 0), 1.5).astype(np.float32)).max(axis=2)
        m = (diff > 34).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
        near, far = np.zeros_like(m), np.zeros_like(m)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] < 0.0006 * hs * ws:
                continue
            ys, xs = np.nonzero(lab == i)
            d0, d1 = np.hypot(xs - p0[0], ys - p0[1]).min(), np.hypot(xs - p1[0], ys - p1[1]).min()
            if d0 < reach * ws:
                near[lab == i] = 1          # the figure as the first still has it
            elif d1 < reach * ws:
                far[lab == i] = 1           # the far figure, where it stands clear of the near one
        fill = near.copy()
        cv2.floodFill(fill, np.zeros((hs + 2, ws + 2), np.uint8), (0, 0), 2)
        near[fill != 2] = 1
        self.share = float(near.mean())
        rows = np.nonzero(near.any(axis=1))[0]
        self.tall = float(rows[-1] - rows[0] + 1) if len(rows) else 0.0
        self.a, self.b = a, b
        self.alpha = cv2.GaussianBlur(cv2.erode(near, np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 1.6)
        # a shadow or reflection that runs out of the frame would end in a straight line once it is shrunk: let it fade out
        self.alpha *= sstep(0.0, 0.1 * hs, hs - 1 - np.arange(hs, dtype=np.float32))[:, None]
        # until the figure arrives, the place where the second still has it is empty: the first still's pixels
        self.plate = b
        if far.any():
            e = cv2.GaussianBlur(cv2.dilate(far, np.ones((9, 9), np.uint8)).astype(np.float32), (0, 0), 3)[..., None]
            self.plate = (b * (1 - e) + a * e).astype(np.uint8)
        self.haze = cv2.GaussianBlur(self.plate, (0, 0), 40).astype(np.float32)
        self.scale, self.wash, self.gone, self.hand = scale, wash, gone, hand
        # for the renderer: where the figure is in the frame just made, and the ground point it stands on
        self.p0, self.feet = p0, (float(p0[0]), float(p0[1]))
        self.none = np.zeros((hs, ws), np.float32)
        self.al = self.none
        self.v = (p1 - scale * p0) / (1 - scale)
        self.gx, self.gy = np.meshgrid(np.arange(ws, dtype=np.float32), np.arange(hs, dtype=np.float32))

    def frame(self, p, t):
        if p >= 1 and not self.gone:
            self.al = self.none
            return self.b
        d = 1 + (1 / self.scale - 1) * p        # the distance grows evenly: a steady walk
        self.feet = (float(self.v[0] + (self.p0[0] - self.v[0]) / d), float(self.v[1] + (self.p0[1] - self.v[1]) / d))
        sg = 0.5 * math.sqrt(max(d * d - 1, 0.0))
        a, al = (cv2.GaussianBlur(self.a, (0, 0), sg), cv2.GaussianBlur(self.alpha, (0, 0), sg)) if sg > 0.3 else (self.a, self.alpha)
        step = math.pi * 1.8 * t
        ox, oy = 0.005 * self.tall * math.sin(step) / d, -0.008 * self.tall * abs(math.sin(step)) / d
        mx = (self.v[0] + (self.gx - ox - self.v[0]) * d).astype(np.float32)
        my = (self.v[1] + (self.gy - oy - self.v[1]) * d).astype(np.float32)
        fig = cv2.remap(a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        al = cv2.remap(al, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        h = self.wash * p ** 1.5
        fig = fig * (1 - h) + self.haze * h
        self.al = al if self.gone else al * (1 - float(sstep(self.hand, 1.0, p)))
        al = self.al[..., None]
        return (self.plate * (1 - al) + fig * al).astype(np.uint8)


class Sunrise:
    """The sun of a still, lifted off its sky so that it can rise: the disc with its halo, over the sky that was behind them."""

    def __init__(self, img, cx, cy, r, horizon):
        hs, ws = img.shape[:2]
        cx, cy, r, hz = cx * ws, cy * hs, r * hs, horizon * hs
        yy, xx = np.mgrid[0:hs, 0:ws].astype(np.float32)
        dist = np.hypot(xx - cx, yy - cy)
        above = yy < hz
        hole = (dist < 1.7 * r) & above
        fill = img.astype(np.float32)
        for y in np.nonzero(hole.any(axis=1))[0]:
            xs = np.nonzero(hole[y])[0]
            l, rr = max(xs[0] - 4, 8), min(xs[-1] + 4, ws - 9)
            cl, cr = fill[y, l - 8:l].mean(axis=0), fill[y, rr:rr + 8].mean(axis=0)
            w = np.linspace(0, 1, rr - l, dtype=np.float32)[:, None]
            fill[y, l:rr] = cl * (1 - w) + cr * w          # each row of sky runs on behind the sun
        fill = cv2.GaussianBlur(fill, (0, 0), 6)
        soft = (cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 5) * above)[..., None]
        self.plate = (img * (1 - soft) + fill * soft).astype(np.uint8)
        self.alpha = (np.clip((1.7 * r - dist) / (0.66 * r), 0, 1) ** 1.5 * above).astype(np.float32)
        self.shown = (yy < hz - 0.5).astype(np.float32)
        self.img, self.drop = img, float(hz - (cy - r))

    def frame(self, q):
        """q = 0: the disc is just below the horizon; q = 1: where the still has it."""
        hs, ws = self.img.shape[:2]
        m = np.float32([[1, 0, 0], [0, 1, self.drop * (1 - q)]])
        sun = cv2.warpAffine(self.img, m, (ws, hs), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        al = (cv2.warpAffine(self.alpha, m, (ws, hs), flags=cv2.INTER_LINEAR) * self.shown)[..., None]
        return (self.plate * (1 - al) + sun * al).astype(np.uint8)


class Face:
    """An acted face from studio.face: for every frame of a shot, the part of its key frame around the face."""

    def __init__(self, frames, meta, img):
        self.f, self.n, self.fps, self.box, self.img = frames, len(frames), meta["fps"], meta["box"], img

    def frame(self, t):
        """The key frame with the face as it is at time t."""
        y0, y1, x0, x1 = self.box
        out = self.img.copy()
        out[y0:y1, x0:x1] = self.f[min(self.n - 1, max(0, int(round(t * self.fps))))]
        return out

    def last(self):
        return self.frame((self.n - 1) / self.fps)


def pose_mix(p2, head, t):
    """How far a shot has gone from its picture (0) to its second pose (1) at time t.

    p2 = (what changes, at, seconds the move takes, when it is undone again, rocking per second while it holds,
          seconds after which the move there and back is made again), as in the film script."""
    half = (p2[2] if len(p2) > 2 and p2[2] else 1.4) / 2
    mix = float(sstep(p2[1] + head - half, p2[1] + head + half, t))
    if len(p2) > 3 and p2[3]:
        mix *= 1 - float(sstep(p2[3] + head - half, p2[3] + head + half, t))
        for later in (p2[5] if len(p2) > 5 and p2[5] else ()):
            # the same move, there and back, made again that many seconds later
            x = t - later
            mix = max(mix, float(sstep(p2[1] + head - half, p2[1] + head + half, x))
                      * (1 - float(sstep(p2[3] + head - half, p2[3] + head + half, x))))
    if len(p2) > 4 and p2[4]:
        # laughter: the pose rocks part of the way back and forth, a little unevenly
        tau = max(0.0, t - (p2[1] + head + half))
        ph = 2 * math.pi * (p2[4] * tau + 0.18 * math.sin(2 * math.pi * 0.41 * tau))
        mix *= 1 - 0.62 * (0.5 - 0.5 * math.cos(ph))
    return mix


class Shot:
    def __init__(self, spec, img, depth, masks=None, img2=None, extra=None, seed=0, pflow=None, plate=None, face=None):
        self.s = spec
        self.fx = set(f.split(":")[0] for f in spec["fx"])
        self.face = face
        if face is not None:
            img2 = None     # the actor goes to his second pose himself (studio.face): no morph to a second picture
        self.warp = Warper(img, depth, masks)
        self.warp2 = Warper(img2, depth, masks) if img2 is not None else None
        self.extra = extra  # another still for ghost / ripple overlays, at W x H
        self.g = GRADES.get(spec.get("grade", "neutral"), GRADES["neutral"])
        self.seed = seed_of(spec["id"], seed)
        self.n1, self.n2, self.n3 = Noise(self.seed), Noise(self.seed + 1, beta=2.6), Noise(self.seed + 2, beta=1.8)
        self.nf = Noise(self.seed + 20, size=256, beta=3.4)  # soft billows for fog and haze
        rng = np.random.default_rng(self.seed)
        self.rng = rng
        self.p = {}
        F = self.fx
        if "snow" in F:
            self.p["snow"] = Particles(self.seed + 3, 420, "dot")
        if F & {"rain", "rain_light"}:
            self.p["rain"] = Particles(self.seed + 4, 700 if "rain" in F else 260, "dot")
        if F & {"leaves", "leaves_fast"}:
            self.p["leaves"] = Particles(self.seed + 5, 36 if "leaves" in F else 130, "leaf")
        if F & {"petals", "petals_water"}:
            self.p["petals"] = Particles(self.seed + 6, 60, "leaf")
        if "sparkle" in F:
            self.p["sparkle"] = Particles(self.seed + 7, 150, "dot")
        if F & {"haze", "haze_warm", "dust"}:
            self.p["motes"] = Particles(self.seed + 8, 110, "dot")
        if "stars" in F:
            self.p["stars"] = Particles(self.seed + 9, 220, "dot")
        if "spray" in F:
            self.p["spray"] = Particles(self.seed + 10, 260, "dot")
        if "wind_streaks" in F:
            self.p["streaks"] = Particles(self.seed + 11, 70, "dot")
        if F & {"birds", "cranes"}:
            big = "cranes" in F
            n = int(rng.integers(3, 6) if big else rng.integers(5, 10))
            d = rng.choice([-1.0, 1.0])
            self.flock = dict(
                big=big, n=n, d=d, x0=rng.uniform(0.25, 0.6) if d > 0 else rng.uniform(0.4, 0.75), y0=rng.uniform(0.14, 0.34),
                vx=d * rng.uniform(0.012, 0.02) * (0.7 if big else 1.0), vy=rng.uniform(-0.004, 0.002),
                ox=np.cumsum(rng.uniform(0.012, 0.03, n)) * -d, oy=rng.normal(0, 0.016, n).cumsum() * 0.6,
                ph=rng.uniform(0, 6.28, n), rate=rng.uniform(2.0, 2.6, n) if big else rng.uniform(3.2, 4.6, n),
                size=rng.uniform(4.2, 6.0, n) if big else rng.uniform(2.2, 3.6, n))
        if "lightning" in F:
            # a bolt a moment before each thunderclap in the shot's effects, and sheet lightning (a flash without a bolt) in between
            dur, head = spec["dur"], spec.get("head", 0.0)
            thunder = [max(0.05, x[1] + head - 0.12) for x in spec.get("sfx", []) if str(x[0]).startswith("thunder")]
            if thunder:
                sheet = [e for e in rng.uniform(0.6, dur - 0.8, max(1, int(dur / 3.5))).tolist() if all(abs(e - x) > 0.8 for x in thunder)]
                self.flashes = sorted([(x, True) for x in thunder] + [(e, False) for e in sheet])
            else:
                self.flashes = [(f, True) for f in sorted(rng.uniform(0.2, dur - 0.5, max(2, int(dur / 2.6))).tolist() + [0.25])]
            self.bolts = {round(f, 2): rng.integers(0, 1 << 30) for f, _ in self.flashes}
        if "fracture" in F:
            n = 70
            pts = np.stack([rng.uniform(0, W, n), rng.uniform(0, H, n)], 1)
            seed_img = np.ones((H, W), np.uint8)
            px, py = pts[:, 0].astype(int).clip(0, W - 1), pts[:, 1].astype(int).clip(0, H - 1)
            seed_img[py, px] = 0
            _, lab = cv2.distanceTransformWithLabels(seed_img, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
            lut = np.zeros(lab.max() + 1, np.int32)
            lut[lab[py, px]] = np.arange(n)
            self.cells = lut[lab]
            edge = cv2.morphologyEx(self.cells.astype(np.float32), cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
            self.cracks = cv2.GaussianBlur(edge.astype(np.float32), (0, 0), 1.1)
            p0 = np.array([0.5 * W, 0.42 * H])
            d = np.linalg.norm(pts - p0, axis=1)
            self.cell_d = (d / d.max()).astype(np.float32)
            self.cell_dir = ((pts - p0) / (d[:, None] + 1e-6)).astype(np.float32)
            self.cell_r = rng.random(n).astype(np.float32)
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            self.crack_d = np.hypot(xx - p0[0], yy - p0[1]) / np.hypot(W, H) * 2
            self.grid = (xx, yy)
        self.light = None
        self.gx, self.gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
        self.pflow, self.rec, self.sun = None, None, None
        if img2 is not None and spec.get("pre2") and spec.get("sun"):
            self.sun = Sunrise(img, *spec["sun"])
        if spec.get("pre2") and "godrays" in F:
            self._light_pos(cv2.resize(img, (HW, HH), interpolation=cv2.INTER_AREA).astype(np.float32) / 255)  # rays come from where the light will be
        if img2 is not None and spec.get("recede"):
            r = list(spec["recede"])
            self.rec = Recede(img, img2, *r[:5], **(r[5] if len(r) > 5 else {}))
            # depth and masks of the place without the near figure: the first still's would leave its outline in the air
            self.plate = None
            if plate is not None:
                w = Warper(img2, plate[0], plate[1])
                self.plate = (w.depth, w.masks)
        elif img2 is not None and (spec.get("pose2") or spec.get("pre2")):
            self.pflow = pflow if pflow is not None else pose_flow(img, img2)
            hs, ws = img.shape[:2]
            self.sx, self.sy = np.meshgrid(np.arange(ws, dtype=np.float32), np.arange(hs, dtype=np.float32))

    # -- helpers --------------------------------------------------------
    def _light_pos(self, small):
        if self.light is None:
            l = small.max(-1)
            l = cv2.GaussianBlur(l, (0, 0), 18)
            _, _, _, loc = cv2.minMaxLoc(l)
            self.light = loc
        return self.light

    def frame(self, t, dur):
        s, F, g = self.s, self.fx, self.g
        u = t / max(dur, 1e-6)
        c = camera(s["cam"], u)
        shake = 0.0
        if "shake_small" in F:
            shake = 0.0016
        if "shake_heavy" in F:
            shake = 0.0048
        if s["cam"] == "handheld":
            jx, jy = jitter(t, self.seed, 0.0022, 0.45)
            c["px"] += jx
            c["py"] += jy
            c["roll"] += jitter(t, self.seed + 5, 0.22, 0.3)[0]
        if shake:
            jx, jy = jitter(t, self.seed + 9, shake, 7.0)
            c["px"] += jx
            c["py"] += jy
            c["roll"] += jitter(t, self.seed + 13, shake * 120, 5.0)[0]
            c["z"] += 0.02
        # two-state shots.  A second pose is reached by a morph: the picture moves along the motion between
        # the two stills while it dissolves, so the actor is seen to move.  Any other second still is a dissolve.
        mix, src, ray_gain = 0.0, None, 1.0
        if self.face is not None:
            src = self.face.frame(t)
        if self.warp2 is not None:
            p2 = s.get("pose2") or s.get("pre2")
            if p2:
                # (what changes, at, seconds the move takes, when it is undone again, rocking per second while it holds,
                #  seconds after which the move there and back is made again)
                head = s.get("head", 0.0)
                half = (p2[2] if len(p2) > 2 and p2[2] else 1.4) / 2
                mix = float(sstep(p2[1] + head - half, p2[1] + head + half, t))
                if self.rec is not None:
                    # a figure walking away: not a morph, the figure itself recedes at an even pace
                    p = max(0.0, (t - (p2[1] + head - half)) / (2 * half))
                    src = self.rec.frame(p if self.rec.gone else min(1.0, p), t)
                    if self.plate is not None:
                        # the figure is as far away as the ground under its feet
                        pd, pm = self.plate
                        al, (fx, fy) = self.rec.al, self.rec.feet
                        dz = float(pd[min(pd.shape[0] - 1, max(0, int(fy))), min(pd.shape[1] - 1, max(0, int(fx)))])
                        self.warp.depth = pd * (1 - al) + dz * al
                        self.warp.masks = {k: (np.maximum(v * (1 - al), al) if k == "person" else v * (1 - al)) for k, v in pm.items()}
                    mix = 0.0
                elif s.get("pre2"):
                    mix = 1 - mix           # the shot starts on the re-made frame and becomes the picture
                    ray_gain = 1 - mix      # and its light rays come with the picture
                else:
                    mix = pose_mix(p2, head, t)
                now = self.warp.img
                if self.sun is not None:
                    # the sun comes up from behind the horizon while the dark sky turns into the picture, and settles after
                    q = min(1.0, max(0.0, (t - (p2[1] + head - half)) / (2 * half + 1.5)))
                    if q < 1:
                        now = self.sun.frame(1 - (1 - q) ** 2)
                if self.rec is not None:
                    pass
                elif mix >= 1:
                    src = self.warp2.img
                elif mix <= 0:
                    src = now if now is not self.warp.img else None
                else:
                    f = self.pflow
                    a = cv2.remap(now, self.sx - mix * f[..., 0], self.sy - mix * f[..., 1], cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_REFLECT_101)
                    b = cv2.remap(self.warp2.img, self.sx + (1 - mix) * f[..., 0], self.sy + (1 - mix) * f[..., 1], cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_REFLECT_101)
                    src = cv2.addWeighted(a, 1 - mix, b, mix, 0)
            elif s.get("strike"):
                # the picture with its lightning is seen only while a bolt is live; the re-made dark frame the rest of the time
                w = 0.0
                for f0, is_bolt in self.flashes:
                    dt = t - f0
                    if is_bolt and 0 <= dt < 0.5:
                        w = max(w, min(1.0, 1.8 * math.exp(-dt * 7) * (0.5 + 0.5 * math.cos(dt * 55) ** 2)))
                src = self.warp2.img if w <= 0 else cv2.addWeighted(self.warp2.img, 1 - w, self.warp.img, w, 0)
            else:
                mix = float(sstep(0.34, 0.62, u))
        if src is not None:
            keep, self.warp.img = self.warp.img, src
            frame8, depth, masks, fmap = self.warp.render(c)
            self.warp.img = keep
        else:
            frame8, depth, masks, fmap = self.warp.render(c)
            if mix > 0:
                f2 = self.warp2.render(c)[0]
                frame8 = cv2.addWeighted(frame8, 1 - mix, f2, mix, 0)

        # the lead breathes: in his close shots the figure rises and settles by a pixel or two
        if s.get("libai") and "person" in masks and float(masks["person"].max()) > 0.5:
            pm = cv2.resize(cv2.GaussianBlur(np.clip(masks["person"], 0, 1), (0, 0), 7), (W, H), interpolation=cv2.INTER_LINEAR)
            br = math.sin(2 * math.pi * t / 4.4 + (self.seed % 7)) + 0.3 * math.sin(2 * math.pi * t / 1.7 + (self.seed % 5))
            frame8 = cv2.remap(frame8, self.gx, self.gy + 1.8 * br * pm, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

        # flowing clouds / water: displace the picture with scrolling noise
        flow = None
        if F & {"clouds_drift", "clouds_fast", "clouds_pulse", "water_shimmer", "fog_swallow"}:
            amp = 0.0
            m = np.zeros((HH, HW), np.float32)
            if F & {"clouds_drift", "clouds_pulse"}:
                amp, sp = 7.0, 0.012
            if "clouds_fast" in F:
                amp, sp = 13.0, 0.04
            if amp:
                sky = masks.get("sky")
                m = np.maximum(m, sstep(0.55, 0.2, depth) * (sky if sky is not None else 1.0))
                nx = self.n2.sample(HW, HH, 2.2, t * sp, 0.3) - 0.5
                ny = self.n2.sample(HW, HH, 2.2, 0.7, t * sp * 0.6) - 0.5
                flow = (nx * amp * m * 2, ny * amp * m)
            if "water_shimmer" in F and "water" in masks:
                wm = masks["water"]
                yy = np.arange(HH, dtype=np.float32)[:, None] / HH
                rip = np.sin(yy * 260 + t * 3.1 + 5 * self.n1.sample(HW, HH, 3, t * 0.02, 0)) * 1.6 * wm
                rip2 = np.sin(yy * 120 - t * 2.0) * 1.0 * wm
                fx_, fy_ = (flow if flow is not None else (0, 0))
                flow = (fx_ + rip, fy_ + rip2 * 0.5)
        if flow is not None:
            dx = cv2.resize(flow[0] * 2, (W, H), interpolation=cv2.INTER_LINEAR)
            dy = cv2.resize(np.broadcast_to(flow[1] * 2, (HH, HW)).astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
            frame8 = cv2.remap(frame8, self.gx + dx, self.gy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

        # falling water: the texture inside the waterfall mask streams downward (two phases of a flow map, cross-faded)
        if "falls" in F and "falls" in masks and float(masks["falls"].max()) > 0.2:
            fm = cv2.resize(np.clip(masks["falls"], 0, 1), (W, H), interpolation=cv2.INTER_LINEAR)
            travel, acc = 54.0, np.zeros(frame8.shape, np.float32)
            for k in (0.0, 0.5):
                ph = (t * 0.6 + k) % 1.0
                moved = cv2.remap(frame8, self.gx, self.gy - (ph - 0.5) * travel * fm, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
                acc += moved.astype(np.float32) * (1 - abs(2 * ph - 1))
            frame8 = np.clip(acc, 0, 255).astype(np.uint8)

        if "fracture" in F:
            # each shard starts to slide a little after the crack reaches it, then drops away
            k = np.clip((u - (0.12 + 0.38 * self.cell_d + 0.12 * self.cell_r)) / 0.4, 0, 1)
            pr = float(sstep(0.03, 0.5, u))
            mv = self.cell_dir * (5 * pr + 34 * k[:, None] ** 2)
            mv[:, 1] += 150 * k ** 2.5 * (0.4 + self.cell_r)
            xx, yy = self.grid
            frame8 = cv2.remap(frame8, xx - mv[:, 0][self.cells], yy - mv[:, 1][self.cells], cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            self._shard_dark = (1 - k ** 1.3)[self.cells][..., None].astype(np.float32)

        frame = frame8.astype(np.float32) / 255.0
        small = cv2.resize(frame, (HW, HH), interpolation=cv2.INTER_AREA)

        over_c = np.zeros((HH, HW, 3), np.float32)  # premultiplied colour laid over the picture
        over_t = np.ones((HH, HW), np.float32)       # what is left of the picture underneath
        add = np.zeros((HH, HW, 3), np.float32)      # light added on top
        fogc = np.asarray(g[5], np.float32)

        def lay(alpha, col):
            nonlocal over_c, over_t
            a = np.clip(alpha, 0, 1)
            over_c = over_c * (1 - a[..., None]) + col * a[..., None]
            over_t = over_t * (1 - a)

        far = np.clip(1 - depth, 0, 1)
        # ---- fog / mist: three drifting layers, each hides what is behind it
        fog = 0.0
        if "mist" in F:
            fog = 0.34
        if F & {"fog", "fog_rise"}:
            fog = 0.55
        if "fog_heavy" in F:
            fog = 0.72
        if "dust" in F:
            fog = max(fog, 0.5)
            fogc = fogc * 0.6 + np.asarray((0.30, 0.38, 0.46), np.float32) * 0.4
        sky = masks.get("sky")
        keep = 1.0 if sky is None else 1 - 0.8 * np.clip(sky, 0, 1)   # mist belongs to the land, not the open sky

        def billow(scale, ox, oy, lo=0.3, hi=0.9):
            n = self.nf.sample(HW // 4, HH // 4, scale, ox, oy)
            return sstep(lo, hi, cv2.resize(n, (HW, HH), interpolation=cv2.INTER_CUBIC))

        if fog:
            yy = (np.arange(HH, dtype=np.float32) / HH)[:, None]
            low = 0.5 + 0.5 * sstep(0.2, 0.95, yy) if "fog_rise" not in F else sstep(1.05 - 1.1 * u, 1.3 - 0.9 * u, yy) * 1.3 + 0.2
            for i, (ld, sc, sp) in enumerate(((0.22, 1.0, 0.006), (0.48, 1.5, 0.011), (0.78, 2.1, 0.019))):
                n = billow(sc, t * sp + i * 0.37 + c["sx"] * ld * 8, i * 0.21 + t * sp * 0.15)
                behind = sstep(ld + 0.08, ld - 0.22, depth)
                lay(n * behind * low * fog * keep * (0.7 if i == 2 else 1.0), fogc)
            lay(far ** 1.5 * fog * 0.3 * keep, fogc)
        if "fog_swallow" in F:
            lay(sstep(0.15, 0.95, u) * sstep(0.35, 0.05, depth) * (0.55 + 0.45 * billow(1.6, t * 0.02, 0.5, 0.2, 0.8)), fogc)
        if F & {"haze", "haze_warm"}:
            hc = fogc if "haze" in F else np.asarray((0.45, 0.62, 0.85), np.float32)
            lay(0.03 + 0.11 * billow(1.4, t * 0.008, 0.2, 0.25, 0.85) * far, hc)
        if "spray" in F:
            lay(0.25 * self.n3.sample(HW, HH, 3.0, 0.1, -t * 0.08) * sstep(0.2, 0.8, depth), np.asarray((0.8, 0.8, 0.78), np.float32))

        # ---- light: bloom and god rays from the brightest part of the picture
        lum = small.max(-1)
        if F & {"bloom", "bloom_grow", "glow_seam", "godrays", "flame_to_moon"}:
            hi = np.clip(lum - 0.72, 0, 1) * 3.2
            glow = cv2.GaussianBlur(small * hi[..., None], (0, 0), 16)
            crowd = float(np.clip(0.06 / (float((lum > 0.72).mean()) + 1e-3), 0.2, 1.0))
            amt = 0.42 * crowd
            if "bloom_grow" in F:
                amt = 0.3 + 2.4 * u ** 2
            if "glow_seam" in F:
                amt = 0.7 + 0.4 * math.sin(t * 2.2)
            if "flame_to_moon" in F:
                amt = 0.45 + 2.2 * math.exp(-((u - 0.48) / 0.1) ** 2)
            add += glow * amt * (0.9 + 0.1 * math.sin(t * 1.7))
        if "godrays" in F:
            lx, ly = self._light_pos(small)
            src = cv2.resize(np.clip(lum - 0.6, 0, 1) * 2.0, (HW // 2, HH // 2))
            src *= 0.55 + 0.45 * self.n3.sample(HW // 2, HH // 2, 5.0, t * 0.03, t * 0.011)
            acc = src.copy()
            cx, cy = lx / 2, ly / 2
            for i in range(1, 9):
                sc = 1 + i * 0.07
                M = np.float32([[sc, 0, cx * (1 - sc)], [0, sc, cy * (1 - sc)]])
                acc += cv2.warpAffine(src, M, (HW // 2, HH // 2)) * (0.86 ** i)
            rays = cv2.resize(cv2.GaussianBlur(acc, (0, 0), 3), (HW, HH)) * 0.06 * float(np.clip(0.10 / (float((lum > 0.6).mean()) + 1e-3), 0.25, 1.0))
            tint = small.reshape(-1, 3)[lum.reshape(-1) > np.percentile(lum, 97)].mean(0) if lum.max() > 0.3 else np.ones(3, np.float32)
            add += rays[..., None] * (tint / (tint.max() + 1e-6)) * ray_gain

        # ---- a few distant birds crossing the sky
        if F & {"birds", "cranes"}:
            fk = self.flock
            bl = np.zeros((HH, HW), np.float32)
            for i in range(fk["n"]):
                bx = (fk["x0"] + fk["vx"] * t + fk["ox"][i] + 0.004 * math.sin(t * 0.7 + fk["ph"][i])) * HW
                by = (fk["y0"] + fk["vy"] * t + fk["oy"][i] + 0.006 * math.sin(t * 0.9 + fk["ph"][i] * 1.7)) * HH
                sz = fk["size"][i]
                beat = math.sin(t * fk["rate"][i] * 2 * math.pi + fk["ph"][i])
                lift = sz * (0.15 + 0.6 * beat)                       # wing tips rise and fall
                pts = np.asarray([[bx - sz, by - lift], [bx - sz * 0.45, by - lift * 0.35], [bx, by],
                                  [bx + sz * 0.45, by - lift * 0.35], [bx + sz, by - lift]], np.float32)
                cv2.polylines(bl, [np.round(pts * 16).astype(np.int32)], False, 1.0, 1, cv2.LINE_AA, shift=4)
                if fk["big"]:                                         # long neck and trailing legs of a crane
                    cv2.line(bl, (int(round((bx + fk["d"] * sz * 0.55) * 16)), int(round(by * 16))),
                             (int(round((bx - fk["d"] * sz * 0.6) * 16)), int(round((by + 0.4) * 16))), 1.0, 1, cv2.LINE_AA, shift=4)
            bl *= sstep(0.5, 0.3, depth)                              # hidden behind anything near
            col = np.asarray((0.93, 0.93, 0.92) if fk["big"] else (0.10, 0.09, 0.09), np.float32)
            lay(bl * (0.9 if fk["big"] else 0.8), col)

        # ---- weather and particles
        pl = np.zeros((HH, HW, 3), np.float32)
        P = self.p
        if "snow" in P:
            P["snow"].draw(pl, t, wind=(0.03, 0.09), size=1.5, color=(0.95, 0.95, 0.95), sway=0.012)
        if "rain" in P:
            P["rain"].draw(pl, t, wind=(-0.35, 1.9), size=1, color=(0.5, 0.5, 0.48), sway=0, streak=16)
        if "leaves" in P:
            fast = "leaves_fast" in F
            leaf = (0.07, 0.12, 0.10) if s.get("grade") == "storm" else (0.10, 0.42, 0.62)   # dark in a storm, gold in autumn light
            P["leaves"].draw(pl, t, wind=(0.55, 0.12) if fast else (0.04, 0.07), size=2.6, color=leaf, sway=0.02)
        if "petals" in P:
            if "petals_water" in F:
                P["petals"].draw(pl, t, wind=(0.05, 0.004), size=2.4, color=(0.75, 0.72, 0.9), sway=0.004)
                pl *= sstep(0.45, 0.6, np.arange(HH, dtype=np.float32) / HH)[:, None, None]
            else:
                P["petals"].draw(pl, t, wind=(0.02, 0.05), size=2.2, color=(0.8, 0.78, 0.95), sway=0.02)
        if "motes" in P:
            P["motes"].draw(pl, t, wind=(0.006, -0.004), size=1.2, color=(0.5, 0.55, 0.6), sway=0.01, twinkle=0.35)
        if "spray" in P:
            P["spray"].draw(pl, t, wind=(0.05, -0.12), size=1.0, color=(0.5, 0.5, 0.5), sway=0.01)
        if "streaks" in P:
            P["streaks"].draw(pl, t, wind=(-1.4, 0.05), size=1, color=(0.16, 0.16, 0.16), sway=0, streak=46)
        if pl.any():
            pl = cv2.GaussianBlur(pl, (0, 0), 1.1)
            a = np.clip(pl.max(-1) * 1.4, 0, 1)
            over_c = over_c * (1 - a[..., None]) + pl
            over_t = over_t * (1 - a * 0.85)
        if "sparkle" in P or "stars" in P:
            sl = np.zeros((HH, HW, 3), np.float32)
            if "sparkle" in P:
                P["sparkle"].draw(sl, t, wind=(0.004, -0.01), size=1.0, color=(0.9, 0.95, 1.0), sway=0.006, twinkle=1.0)
            if "stars" in P:
                st = np.zeros((HH, HW, 3), np.float32)
                P["stars"].draw(st, 0.0, wind=(0, 0), size=0.6, color=(1, 1, 1), sway=0)
                tw = 0.6 + 0.4 * self.n3.sample(HW, HH, 40, t * 0.2, 0)
                sky = sstep(0.12, 0.0, depth) * sstep(0.35, 0.1, lum) * sstep(0.7, 0.3, (np.arange(HH, dtype=np.float32) / HH))[:, None]
                sl += st * (tw * sky)[..., None] * 0.9
            add += sl + cv2.GaussianBlur(sl, (0, 0), 2.5) * 1.5

        # ---- lightning
        flash = 0.0
        if "lightning" in F:
            own = self.warp2 is not None and bool(s.get("strike"))   # the picture has its own bolt
            for f0, is_bolt in self.flashes:
                dt = t - f0
                if 0 <= dt < 0.5:
                    fl = math.exp(-dt * 9) * (0.6 + 0.4 * math.cos(dt * 70) ** 2)
                    flash = max(flash, fl * (0.45 if own and is_bolt else 0.7 if not is_bolt else 1.0))
                    if dt < 0.16 and is_bolt and not own:
                        r = np.random.default_rng(self.bolts[round(f0, 2)])
                        bl = np.zeros((HH, HW, 3), np.float32)
                        bolt(bl, r, r.uniform(0.2, 0.8) * HW)
                        bl *= sstep(0.42, 0.16, depth)[..., None]
                        add += bl * 1.4 + cv2.GaussianBlur(bl, (0, 0), 6) * 2.0

        # ---- composite
        if over_t.min() < 0.999:
            frame = frame * cv2.resize(over_t, (W, H), interpolation=cv2.INTER_LINEAR)[..., None] + cv2.resize(over_c, (W, H), interpolation=cv2.INTER_LINEAR)
        if add.any():
            frame = 1 - (1 - np.clip(frame, 0, 1)) * (1 - np.clip(cv2.resize(add, (W, H), interpolation=cv2.INTER_LINEAR), 0, 1))
        if "haze_warm" in F:
            fl = 0.5 * math.sin(t * 7.3) + 0.3 * math.sin(t * 12.1 + 1.0) + 0.2 * math.sin(t * 19.7 + 2.0)
            warm = np.clip(frame[..., 2] - frame[..., 0], 0, 1)[..., None]
            frame = frame * (1 + 0.05 * fl * (0.3 + 2.0 * warm))
        if "clouds_pulse" in F:
            frame *= 0.86 + 0.2 * (0.5 + 0.5 * math.sin(t * 1.15)) * 1.0
        if flash:
            frame = frame * (1 + 1.0 * flash) + np.asarray((0.20, 0.17, 0.14), np.float32) * flash

        # ---- overlays from another still
        if self.extra is not None and "ghost" in F:
            a = 0.55 * float(sstep(0.0, 0.15, u) * sstep(0.62, 0.25, u))
            if a > 0:
                frame = 1 - (1 - np.clip(frame, 0, 1)) * (1 - self.extra * a * self.extra_mask)
        if self.extra is not None and "ripple_memory" in F:
            a = 0.5 * float(sstep(0.04, 0.3, u) * sstep(0.95, 0.5, u))
            gx, gy = self.gx, self.gy
            amp = 3 + 16 * u
            ex = cv2.remap(self.extra, gx + np.sin(gy / 9 + t * 2.6) * amp + np.sin(gy / 31 - t * 1.1) * amp * 0.6 + u * 120,
                           gy + np.sin(gx / 70 + t * 1.3) * 3, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
            m = self.extra_mask
            if "water" in masks and float(masks["water"].mean()) > 0.08:
                m = cv2.resize(np.clip(masks["water"], 0, 1), (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
            lumw = frame.mean(-1, keepdims=True)
            frame = frame * (1 - a * m) + (ex * (0.45 + 0.9 * lumw)) * a * m

        dusk = float(sstep(0.25, 0.95, u)) if "dim_to_dusk" in F else 0.0
        frame = grade(frame, g, dusk)
        if "fracture" in F:
            reach = float(sstep(0.02, 0.45, u)) * 1.25
            cr = (self.cracks * sstep(self.crack_d - 0.03, self.crack_d + 0.04, reach))[..., None]
            flash = max(0.0, 1 - u / 0.3)
            frame = frame * self._shard_dark * (1 - 0.35 * float(sstep(0.3, 0.9, u)))
            frame = frame * (1 - cr * 0.9) + cr * flash * np.asarray((1.0, 0.97, 0.9), np.float32) * 0.9
        if "white_out" in F:
            a = float(sstep(dur - 1.6, dur - 0.1, t))
            frame = frame * (1 - a) + a
        if "black_out" in F:
            frame = frame * (1 - float(sstep(dur - 1.3, dur - 0.15, t)))
        return frame


def finish(frame, i=0):
    """Float BGR -> uint8 RGB.  Highlights roll off softly; grain is added later, in the edit."""
    hi = np.maximum(frame - 0.82, 0)
    frame = np.minimum(frame, 0.82) + 0.18 * np.tanh(hi / 0.18)
    return cv2.cvtColor((np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8), cv2.COLOR_BGR2RGB)


def encoder(path, fps, crf=13, preset="veryfast"):
    return subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
         "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", "-threads", "2", str(path)],
        stdin=subprocess.PIPE)


def match_tone(b, a, sigma=0.05):
    """An edited frame brought back to the light and colour of the frame it was made from.

    Only the broad tone is moved, by what the two frames differ where the picture itself has not
    changed; where it has (a turned head, an opened mouth) the correction is carried over from around it."""
    la = cv2.cvtColor(a, cv2.COLOR_BGR2LAB).astype(np.float32)
    lb = cv2.cvtColor(b, cv2.COLOR_BGR2LAB).astype(np.float32)
    d = cv2.GaussianBlur(lb - la, (0, 0), 6)
    med = np.median(d.reshape(-1, 3), 0)
    same = cv2.erode((np.abs(d - med).max(-1) < 10).astype(np.float32), np.ones((9, 9), np.uint8))
    s = sigma * a.shape[1]
    num = cv2.GaussianBlur((lb - la) * same[..., None], (0, 0), s)
    den = cv2.GaussianBlur(same, (0, 0), s)[..., None]
    low = (num + med * 0.05) / (den + 0.05)
    return cv2.cvtColor(np.clip(lb - low, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)


def load_assets(wd, spec):
    sid = spec.get("reuse") or spec["id"]
    img = cv2.imread(str(wd / "stills" / f"{sid}.png"))
    if spec.get("reuse_last"):  # a shot that carries on from another one starts on that shot's last pose
        last = cv2.imread(str(wd / "stills" / f"{sid}b.png"))
        img = img if last is None else cv2.resize(last, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
    aux = np.load(wd / "depth" / f"{sid}.npz")
    depth = aux["depth"].astype(np.float32)
    if depth.shape[:2] != img.shape[:2]:
        depth = cv2.resize(depth, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
    masks = {k: cv2.resize(aux[k].astype(np.float32), (img.shape[1], img.shape[0])) for k in ("sky", "water", "falls", "person") if k in aux}
    img2 = None
    if spec.get("still2") or spec.get("pose2") or spec.get("pre2") or spec.get("strike"):
        img2 = cv2.imread(str(wd / "stills" / f"{sid}b.png"))  # None when the second frame was not made
        if img2 is not None and img2.shape != img.shape:
            img2 = cv2.resize(img2, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
        if img2 is not None and spec.get("match2"):
            img2 = match_tone(img2, img)
    return img, depth, masks, img2


def load_plate(wd, spec, shape):
    """For a shot whose figure walks away: depth and masks of its second still, or None if they were not made."""
    p = wd / "depth" / f"{spec.get('reuse') or spec['id']}b.npz"
    if not spec.get("recede") or not p.exists():
        return None
    aux = np.load(p)
    depth = aux["depth"].astype(np.float32)
    if depth.shape[:2] != tuple(shape[:2]):
        depth = cv2.resize(depth, (shape[1], shape[0]), interpolation=cv2.INTER_CUBIC)
    return depth, {k: cv2.resize(aux[k].astype(np.float32), (shape[1], shape[0])) for k in ("sky", "water", "falls", "person") if k in aux}


def load_face(wd, spec, img):
    """A shot's acted face from studio.face, or None when the shot asks for none or it was not made for this still."""
    p = wd / "face" / f"{spec['id']}.npy"
    if not spec.get("face") or not p.exists() or not p.with_suffix(".json").exists():
        return None
    meta = json.loads(p.with_suffix(".json").read_text())
    if meta.get("size") != [img.shape[1], img.shape[0]]:
        return None
    return Face(np.load(p, mmap_mode="r"), meta, img)


def load_flow(wd, spec, shape):
    """The motion between a shot's two key frames from studio.flow, or None if it is missing or older than they are."""
    sid = spec["id"]
    p = wd / "flow" / f"{sid}.npy"
    if not (spec.get("pose2") or spec.get("pre2")) or spec.get("reuse") or not p.exists():
        return None
    stills = [wd / "stills" / f"{sid}.png", wd / "stills" / f"{sid}b.png"]
    if any(not q.exists() or q.stat().st_mtime > p.stat().st_mtime for q in stills):
        return None
    f = np.load(p).astype(np.float32)
    return f if f.shape[:2] == tuple(shape[:2]) else None


def render_shot(film_dir, sid, dur=None, fps=24, preview=False, out=None, head=0.0):
    cv2.setNumThreads(1)
    film = load_film(film_dir)
    wd = work_dir(film.SLUG)
    spec = next(s for s in film.all_shots() if s["id"] == sid)
    dur = dur or spec["dur"]
    if spec.get("reuse") and next(s for s in film.all_shots() if s["id"] == spec["reuse"]).get("pose2"):
        spec = dict(spec, reuse_last=True)
    img, depth, masks, img2 = load_assets(wd, spec)
    if spec.get("reuse"):
        # a shot that carries on from an acted one starts on that shot's last frame
        first = cv2.imread(str(wd / "stills" / f"{spec['reuse']}.png"))
        acted = load_face(wd, next(s for s in film.all_shots() if s["id"] == spec["reuse"]), first)
        if acted is not None:
            img = acted.last()
    face = load_face(wd, spec, img)
    shot = Shot(dict(spec, dur=dur, head=head), img, depth, masks, img2, pflow=None if face else load_flow(wd, spec, img.shape),
                plate=load_plate(wd, spec, img.shape), face=face)
    for f in spec["fx"]:
        if ":" in f:
            other = cv2.imread(str(wd / "stills" / f"{f.split(':')[1]}.png"))
            shot.extra = cv2.resize(other, (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
            yy = (np.arange(H, dtype=np.float32) / H)[:, None, None]
            shot.extra_mask = sstep(0.75, 0.3, yy) if f.startswith("ghost") else sstep(0.3, 0.6, yy)
    (wd / "clips").mkdir(exist_ok=True)
    out = out or wd / "clips" / f"{sid}.mp4"
    n = int(round(dur * fps))
    t0 = time.time()
    if preview:
        frames = [shot.frame(dur * k, dur) for k in (0.02, 0.5, 0.98)]
        sheet = np.concatenate([cv2.resize(finish(f, i), (W // 3, H // 3)) for i, f in enumerate(frames)], 1)
        p = wd / "clips" / f"{sid}_preview.jpg"
        cv2.imwrite(str(p), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
        return str(p), time.time() - t0
    enc = encoder(out, fps)
    for i in range(n):
        enc.stdin.write(finish(shot.frame(i / fps, dur), i).tobytes())
    enc.stdin.close()
    enc.wait()
    return str(out), time.time() - t0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    film = load_film(a.film)
    wd = work_dir(film.SLUG)
    durs, heads = {}, {}
    if (wd / "timeline.json").exists():
        tl = json.loads((wd / "timeline.json").read_text())["shots"]
        durs = {s["id"]: s["head"] + s["dur"] + s["tail"] for s in tl}
        heads = {s["id"]: s["head"] for s in tl}
    todo = [s["id"] for s in film.all_shots() if (not a.only or s["id"] in a.only)]
    from . import plan
    away = plan.routed_elsewhere(film)      # clips another route makes are not this step's to write
    for sid in todo:
        if f"video:{sid}" in away:
            print(f"skip {sid}: made by {away[f'video:{sid}']} (python -m studio.produce)", flush=True)
    todo = [sid for sid in todo if f"video:{sid}" not in away]
    if not a.force and not a.preview:
        todo = [s for s in todo if not (wd / "clips" / f"{s}.mp4").exists()]
    with ProcessPoolExecutor(a.workers) as ex:
        futs = {sid: ex.submit(render_shot, a.film, sid, durs.get(sid), 24, a.preview, None, heads.get(sid, 0.0)) for sid in todo}
        for sid, f in futs.items():
            try:
                p, dt = f.result()
                print(f"{sid}: {p} {dt:.0f}s", flush=True)
            except Exception as e:  # keep going; report at the end
                print(f"{sid}: FAILED {type(e).__name__}: {e}", flush=True)


if __name__ == "__main__":
    main()
