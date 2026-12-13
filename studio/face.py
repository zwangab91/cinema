"""Acting for a close-up: the face of a key frame, moved by a portrait-animation model.

    python -m studio.face films/tianmu [--only P08 ...] [--force] [--preview]

A shot with ``face=...`` in the film script gets work/<film>/face/<shot>.npy: for every frame of the shot,
the part of the key frame around the actor's face as it is in that frame (and <shot>.json, which says where
that part lies).  studio.motion lays it into the still before it moves the camera.  The actor blinks, his
head is never quite still, he speaks in time with his line, and he goes to his second pose (pose2) and back
by turning his own head, not by a morph between two pictures: every frame is made from the one key frame,
so the face stays his.  A change of expression too faint for the model to read in the second key frame can
be given by hand (smile=, grin=).

The model is LivePortrait (KwaiVGI, MIT licence), its networks alone, on the CPU: about two seconds a frame.
The networks are defined in studio/lpnets.py; only their weights are downloaded (``studio.fetch liveportrait``).
The face is found from the rough place the script gives and LivePortrait's own landmark network, so the
InsightFace detector the project normally uses (licensed for research only) is not needed.

The model sees the face as a 512 x 512 picture and returns it a little smoother than the key frame.  What it
loses is put back (Stage.patch), in the key frame's own pixels: a face that does not move is the key frame
itself, to the pixel, and where it moves its pores, hairs and grain move with it.

``--preview`` renders every eighth frame and writes only the strip <shot>_preview.jpg: a look at the
performance in a minute instead of ten.
"""
import argparse
import hashlib
import json
import math
import time

import cv2
import numpy as np

from . import load_film, models_dir, work_dir
from .motion import pose_mix, seed_of, sstep

SIZE = 512          # the model's picture of the face
SCALE, VY = 2.3, -0.125   # how much around the face it sees, and how far the face sits below the middle
# What a smile adds to the model's expression: (key point, axis, amount).  The model's key points have no names; this
# is the table LivePortrait's authors give for the smile slider of their own demo (src/gradio_pipeline.py in their
# repository; MIT, the notice is in studio/lpnets.py), in two parts: with the first alone the corners of the mouth
# rise and the lips stay closed; the second lifts the upper lip from the teeth.  Both at 1 are the authors' full smile.
SMILE = ((14, 1, -0.02), (17, 1, 0.0065), (17, 2, 0.003), (13, 1, -0.00275), (16, 1, -0.00275), (3, 1, -0.0035), (7, 1, -0.0035))
GRIN = ((20, 1, -0.01),)


# ------------------------------------------------------------------ the model
def rot(pitch, yaw, roll):
    """Head rotation (degrees) as the model builds it, for row vectors."""
    import torch
    x, y, z = (math.radians(float(v)) for v in (pitch, yaw, roll))
    rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rz = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return torch.from_numpy((rz @ ry @ rx).T.astype(np.float32))[None]


class Nets:
    def __init__(self, threads=4):
        import onnxruntime
        import torch
        from . import lpnets
        torch.set_num_threads(threads)
        root = models_dir() / "liveportrait" / "liveportrait"
        nets = lpnets.load(root)
        self.F, self.M, self.W, self.G = nets["F"], nets["M"], nets["W"], nets["G"]
        self.S = dict(stitching=nets["stitch"], lip=nets["lip"], eye=nets["eye"])
        o = onnxruntime.SessionOptions()
        o.intra_op_num_threads = threads
        self.lmk = onnxruntime.InferenceSession(str(root / "landmark.onnx"), providers=["CPUExecutionProvider"], sess_options=o)
        self.torch = torch

    # ---- where the face is (LivePortrait's own conventions for its crops)
    @staticmethod
    def _rect(pts, scale, vy):
        if len(pts) == 203:
            eye = (pts[[0, 6, 12, 18]].mean(0) + pts[[24, 30, 36, 42]].mean(0)) / 2
            lip = (pts[48] + pts[66]) / 2
        else:                                   # five points: the eyes, the nose, the corners of the mouth
            eye, lip = (pts[0] + pts[1]) / 2, (pts[3] + pts[4]) / 2
        uy = lip - eye
        uy = uy / (np.linalg.norm(uy) + 1e-9)
        ux = np.array([uy[1], -uy[0]])
        c0 = pts.mean(0)
        r = (pts - c0) @ np.array([ux, uy]).T
        lo, hi = r.min(0), r.max(0)
        c1, size = (lo + hi) / 2, float((hi - lo).max()) * scale
        return c0 + ux * c1[0] + uy * c1[1] + uy * vy * size, size, math.atan2(ux[1], ux[0])

    def crop_matrix(self, pts, dsize, scale, vy):
        """3x3 matrix from the picture to an upright square crop around the face."""
        (cx, cy), size, ang = self._rect(np.asarray(pts, np.float64), scale, vy)
        s, c, sn = dsize / size, math.cos(ang), math.sin(ang)
        return np.array([[s * c, s * sn, dsize / 2 - s * (c * cx + sn * cy)],
                         [-s * sn, s * c, dsize / 2 - s * (-sn * cx + c * cy)], [0, 0, 1]], np.float64)

    def _look(self, rgb, pts):
        """One look of the landmark network at the square around the points `pts`: 203 points, in the picture."""
        m = self.crop_matrix(pts, 224, 1.5, -0.1)
        crop = cv2.warpAffine(rgb, m[:2], (224, 224), flags=cv2.INTER_LINEAR)
        out = self.lmk.run(None, {"input": (crop.astype(np.float32) / 255).transpose(2, 0, 1)[None]})[2]
        mi = np.linalg.inv(m)
        return (out[0].reshape(-1, 2) * 224) @ mi[:2, :2].T + mi[:2, 2]

    def _settle(self, rgb, pts, rounds=14):
        """Look again and again, each time at the square the last look gave.  From a fair start the points come to
        rest within five or six looks; from a poor one they wander for ever, and the answer is None."""
        for _ in range(rounds):
            new = self._look(rgb, pts)
            if len(new) == len(pts) and np.abs(new - pts).mean() < 0.002 * np.ptp(new[:, 0]):
                return new
            pts = new
        return None

    def landmarks(self, rgb, at=None, start=None):
        """203 landmarks of the face at the rough place `at` = (x, y, width): the middle of the face (about the tip
        of the nose) as fractions of the picture's width and height, and its width from cheek to cheek as a
        fraction of the picture's width - or near the landmarks `start`, as of the same face a moment before.
        Several starts around the rough place are tried; only a fit that has come to rest is taken."""
        if start is not None:
            fit = self._settle(rgb, start)
            if fit is None:
                raise ValueError("the face was lost")
            return fit
        hs, ws = rgb.shape[:2]
        for k in (1.0, 0.8, 1.25):
            for dx, dy in ((0, 0), (0, -0.2), (0, 0.2), (-0.2, 0), (0.2, 0)):
                w = at[2] * ws * k
                x, y, e = at[0] * ws + dx * w, at[1] * hs + dy * w, w / 2.3          # e: from eye to eye
                fit = self._settle(rgb, np.array([
                    [x - 0.5 * e, y - 0.53 * e], [x + 0.5 * e, y - 0.53 * e], [x, y], [x - 0.4 * e, y + 0.6 * e], [x + 0.4 * e, y + 0.6 * e],
                    [x - 0.5 * w, y], [x + 0.5 * w, y], [x, y - 0.54 * w], [x, y + 0.54 * w]]))   # eyes, nose, mouth; then how far the face reaches
                if fit is not None and np.abs(fit.mean(0) - (at[0] * ws, at[1] * hs)).max() < at[2] * ws and 0.5 < np.ptp(fit[:, 0]) / (at[2] * ws) < 2:
                    return fit
        raise ValueError(f"no face found near {at}")

    # ---- the networks
    def info(self, crop):
        """What the model reads in a face crop: its key points at rest, the head's pose, the expression, size and place."""
        torch = self.torch
        x = torch.from_numpy(cv2.resize(crop, (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32) / 255).permute(2, 0, 1)[None]
        with torch.no_grad():
            k = self.M(x)
        deg = lambda p: float((torch.softmax(p, dim=1) * torch.arange(66, dtype=torch.float32)).sum(1) * 3 - 97.5)
        return dict(kp=k["kp"].reshape(1, -1, 3), exp=k["exp"].reshape(1, -1, 3), t=k["t"], scale=k["scale"],
                    ang=np.array([deg(k["pitch"]), deg(k["yaw"]), deg(k["roll"])])), x

    def feature(self, x):
        with self.torch.no_grad():
            return self.F(x)

    @staticmethod
    def place(kp, R, exp, scale, t):
        x = scale[..., None] * (kp @ R + exp)
        x[..., :2] += t[:, None, :2]
        return x

    def stitch(self, xs, xd):
        """The moved key points, nudged so that shoulders and background stay where the still has them."""
        torch = self.torch
        with torch.no_grad():
            d = self.S["stitching"](torch.cat([xs.reshape(1, -1), xd.reshape(1, -1)], 1))
        n = xs.shape[1]
        out = xd + d[:, :3 * n].reshape(1, n, 3)
        out[..., :2] += d[:, 3 * n:3 * n + 2].reshape(1, 1, 2)
        return out

    def lip(self, xs, have, want):
        torch = self.torch
        with torch.no_grad():
            return self.S["lip"](torch.cat([xs.reshape(1, -1), torch.tensor([[have, want]], dtype=torch.float32)], 1)).reshape(1, -1, 3)

    def eye(self, xs, left, right, want):
        torch = self.torch
        with torch.no_grad():
            return self.S["eye"](torch.cat([xs.reshape(1, -1), torch.tensor([[left, right, want]], dtype=torch.float32)], 1)).reshape(1, -1, 3)

    def render(self, f, xs, xd):
        """The face with its key points moved from xs to xd: the picture (3, 512, 512; 0..1), and for each cell of
        the 16 x 64 x 64 volume behind it the place in the volume at rest that it comes from (x, y, z; -1..1)."""
        torch = self.torch
        with torch.no_grad(), torch.autocast("cpu", dtype=torch.bfloat16):   # half the time of full precision, the same picture
            moved, flow = self.W(f, kp_driving=xd, kp_source=xs)
            out = self.G(moved)
        return out[0].float().clamp(0, 1), flow[0].float()


def ratios(l):
    """How far the left eye, the right eye and the lips are open, from 203 landmarks."""
    d = lambda a, b, c, e: float(np.linalg.norm(l[a] - l[b]) / (np.linalg.norm(l[c] - l[e]) + 1e-6))
    return d(6, 18, 0, 12), d(30, 42, 24, 36), d(90, 102, 48, 66)


# ------------------------------------------------------------------ the performance
def envelope(path, fps, sub=4):
    """How loud a voice clip is, `sub` times a frame: (quick, for the syllables; slow, for the phrase), both 0..1."""
    import soundfile as sf
    from scipy.signal import butter, sosfiltfilt
    x, sr = sf.read(str(path), dtype="float32", always_2d=True)
    x = sosfiltfilt(butter(2, [120, 3800], btype="band", fs=sr, output="sos"), x.mean(1))
    hop = sr / (fps * sub)
    n = int(len(x) / hop)
    win = int(0.03 * sr)
    e = np.array([np.sqrt(np.mean(x[max(0, int(i * hop) - win // 2):int(i * hop) + win // 2 + 1] ** 2) + 1e-12) for i in range(n)])
    e = np.clip(e / (np.percentile(e, 92) + 1e-9), 0, 1.2)
    e = np.clip((e - 0.07) / 0.93, 0, 1.2)
    k = lambda sec: max(1, int(round(sec * fps * sub)))
    quick = np.convolve(e, np.hanning(k(0.07) + 2)[1:-1] / np.hanning(k(0.07) + 2)[1:-1].sum(), "same")
    slow = np.convolve(e, np.hanning(k(0.5) + 2)[1:-1] / np.hanning(k(0.5) + 2)[1:-1].sum(), "same")
    return quick.astype(np.float32), slow.astype(np.float32)


def performance(spec, n, fps, head, lines, seed):
    """What the face does in each frame of the shot: dict of arrays, n long.

    mix    how far it has gone to the second pose (pose2's own timing, with its rocking for laughter)
    talk   0..1: he is speaking;  mouth  0..1: how far the mouth is open for the syllable
    blink  0..1: the eyelids are down;  turn  (pitch, yaw, roll) in degrees on top of the pose
    """
    f = spec["face"]
    t = np.arange(n) / fps
    rng = np.random.default_rng(seed)
    p2 = spec.get("pose2")
    mix = np.array([pose_mix(p2, head, x) for x in t]) if p2 else np.zeros(n)
    talk, mouth, stress = np.zeros(n), np.zeros(n), np.zeros(n)
    sub = 4
    for at, quick, slow in lines:               # at: seconds into the shot's clip at which the line starts
        for i in range(n):
            j = int(round((t[i] - at) * fps * sub))
            if 0 <= j < len(quick):
                seg = quick[max(0, j - 1):j + 2]
                # syllables differ: the same loudness does not open the mouth equally every time
                var = 0.82 + 0.3 * (0.5 + 0.5 * math.sin(t[i] * 5.1 + 1.3 * math.sin(t[i] * 2.3)))
                mouth[i] = max(mouth[i], float(seg.mean()) ** 0.75 * var)
                stress[i] = max(stress[i], float(slow[j]))
        d = len(quick) / (fps * sub)
        talk = np.maximum(talk, sstep(at - 0.22, at + 0.06, t) * sstep(at + d + 0.3, at + d - 0.02, t))
    blink = np.zeros(n)
    if f.get("blink", True):
        x = rng.uniform(0.9, 2.4)
        while x < n / fps - 0.3:
            if not ((talk > 0.5) & (np.abs(t - x) < 0.12) & (mouth > 0.7)).any():
                blink = np.maximum(blink, sstep(x - 0.09, x - 0.01, t) * sstep(x + 0.19, x + 0.04, t))
            x += rng.uniform(2.6, 5.2) if rng.random() > 0.15 else rng.uniform(0.45, 0.7)   # now and then two in a row
    sway = f.get("sway", 1.0)
    ph = rng.uniform(0, 6.28, 6)
    turn = np.stack([
        sway * (0.9 * np.sin(2 * math.pi * t / 6.3 + ph[0]) + 0.4 * np.sin(2 * math.pi * t / 2.9 + ph[1])) + 1.6 * stress * f.get("nod", 1.0),
        sway * (1.5 * np.sin(2 * math.pi * t / 7.7 + ph[2]) + 0.5 * np.sin(2 * math.pi * t / 3.4 + ph[3])),
        sway * (0.6 * np.sin(2 * math.pi * t / 9.1 + ph[4]) + 0.2 * np.sin(2 * math.pi * t / 4.3 + ph[5])),
    ], 1)
    # the shot starts on the key frame as it is, and the face comes to life over the first moments
    turn *= sstep(0.0, 1.2, t)[:, None]
    return dict(mix=mix, talk=talk, mouth=np.clip(mouth, 0, 1.15), blink=blink, turn=turn)


class Stage:
    """The face of one key frame, ready to be moved: what the model reads in it, and all it takes to lay the
    model's pictures of it back into the key frame."""

    def __init__(self, nets, rgb, at):
        torch = nets.torch
        self.nets = nets
        self.pts = nets.landmarks(rgb, at)
        hs, ws = rgb.shape[:2]
        self.at = [round(float(self.pts[:, 0].mean()) / ws, 3), round(float(self.pts[:, 1].mean()) / hs, 3), round(float(np.ptp(self.pts[:, 0])) / ws, 3)]
        self.m = m = nets.crop_matrix(self.pts, SIZE, SCALE, VY)                 # from the key frame to the model's square
        self.crop = cv2.warpAffine(rgb, m[:2], (SIZE, SIZE), flags=cv2.INTER_LINEAR)
        self.s, x = nets.info(self.crop)
        self.feat = nets.feature(x)
        self.R = rot(*self.s["ang"])
        self.xs = nets.place(self.s["kp"], self.R, self.s["exp"], self.s["scale"], self.s["t"])
        self.eyes, self.lips = ratios(self.pts)[:2], ratios(self.pts)[2]
        # the part of the key frame the square covers, and for each of its pixels the place in the square
        back = np.linalg.inv(m)
        mid, reach = (SIZE - 1) / 2, 0.97 * SIZE / 2
        corners = np.array([[mid + i * reach, mid + j * reach, 1] for i in (-1, 1) for j in (-1, 1)]) @ back[:2].T
        x0, y0 = np.maximum(np.floor(corners.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(corners.max(0)).astype(int) + 1, (ws, hs))
        self.box = (int(y0), int(y1), int(x0), int(x1))
        h, w = y1 - y0, x1 - x0
        gx, gy = np.meshgrid(np.arange(x0, x1, dtype=np.float64), np.arange(y0, y1, dtype=np.float64))
        q = np.stack([gx, gy, np.ones_like(gx)], -1) @ m[:2].T                 # (h, w, 2): place in the square, in its pixels
        r = np.abs(q - mid) / (SIZE / 2)
        # all of the model's picture in the middle of the square, none of it at the edge
        self.mask = torch.from_numpy((sstep(0.97, 0.70, r.max(-1)) * sstep(1.30, 0.98, np.hypot(r[..., 0], r[..., 1]))).astype(np.float32))[None]
        self.to_square = torch.from_numpy(((2 * q + 1) / SIZE - 1).astype(np.float32))[None]
        self.back = torch.from_numpy((back[:2, :2] * (SIZE / 2)).astype(np.float32))       # a shift in the square, in the key frame's pixels
        self.here = torch.stack(torch.meshgrid(torch.arange(w, dtype=torch.float32), torch.arange(h, dtype=torch.float32), indexing="xy"), -1)
        self.span = torch.tensor([w, h], dtype=torch.float32)
        cell = torch.linspace(-1, 1, 64)
        self.cells = torch.stack(torch.meshgrid(cell, cell, indexing="xy"), -1)
        self.still = torch.from_numpy(rgb[y0:y1, x0:x1].astype(np.float32) / 255).permute(2, 0, 1)
        self.rest = self.lay(nets.render(self.feat, self.xs, self.xs)[0])       # the model's picture of the face when nothing moves
        self.lost = self.still - self.rest                                       # what it loses of the key frame

    def lay(self, pic, mode="bicubic"):
        """Something the model made in its square, in the key frame's pixels."""
        return self.nets.torch.nn.functional.grid_sample(pic[None], self.to_square, mode=mode, padding_mode="border", align_corners=False)[0]

    def patch(self, xd, parts=False):
        """The part of the key frame around the face (BGR), with the face's key points moved to xd.

        The model's picture of a face is smoother than the key frame: pores, single hairs and the grain of
        the picture go.  What goes is known where nothing moves (self.lost).  The model also knows where
        every part of a moved face comes from, so that difference is moved along with the face and added
        again - except where the frame shows what the key frame does not have (the inside of an opening
        mouth, a lowered eyelid): there the model's picture stands."""
        torch = self.nets.torch
        F = torch.nn.functional
        pic, flow = self.nets.render(self.feat, self.xs, xd)
        pic = self.lay(pic)
        shift = self.lay((flow.mean(0)[..., :2] - self.cells).permute(2, 0, 1), "bilinear").permute(1, 2, 0) @ self.back.T
        there = (2 * (self.here + shift) + 1) / self.span - 1
        moved = F.grid_sample(torch.cat([self.lost, self.rest])[None], there[None], mode="bicubic", padding_mode="border", align_corners=False)[0]
        new = F.avg_pool2d((pic - moved[3:]).abs().mean(0, keepdim=True)[None], 9, 1, 4)[0]
        keep = 1 - ((new - 0.03) / 0.06).clamp(0, 1)
        out = self.still + self.mask * ((pic + keep * moved[:3]).clamp(0, 1) - self.still)
        out = np.ascontiguousarray((out.permute(1, 2, 0).numpy()[..., ::-1] * 255 + 0.5).astype(np.uint8))
        return (out, dict(keep=keep, pic=pic, moved=moved[3:], new=new)) if parts else out


def act(stage, rgb2, spec, n, fps, head, lines, out, frames=None):
    """Render the n frames of a shot's face into the array `out` (or only the frames listed, in that order); returns notes."""
    nets, f = stage.nets, spec["face"]
    s, xs, Rs = stage.s, stage.xs, stage.R
    (le, re), lp = stage.eyes, stage.lips
    b, lpb, eyb = None, lp, (le + re) / 2
    if rgb2 is not None and spec.get("pose2"):
        # the second pose, read from the second key frame in the same square: where the head has gone and what the face does there
        b, _ = nets.info(cv2.warpAffine(rgb2, stage.m[:2], (SIZE, SIZE), flags=cv2.INTER_LINEAR))
        try:
            l2, r2, lpb = ratios(nets.landmarks(rgb2, f.get("at2", f["at"])))
            eyb = (l2 + r2) / 2
        except Exception:
            pass
    perf = performance(spec, n, fps, head, lines, seed_of(spec["id"], "face"))
    to = f.get("to", 1.0)
    smile = nets.torch.zeros_like(s["exp"])                                # what the second pose adds by the smile controls
    for table, much in ((SMILE, f.get("smile", 0.0)), (GRIN, f.get("grin", 0.0))):
        for point, axis, amount in table:
            smile[0, point, axis] += amount * much
    open_eye = float(np.clip(((le + re) / 2 - 0.1) / 0.15, 0, 1))        # eyes creased shut by a laugh have nothing left to blink
    shut = nets.eye(xs, le, re, 0.0) - nets.eye(xs, le, re, (le + re) / 2)
    lip_have = nets.lip(xs, lp, lp)
    lip_b = nets.lip(xs, lp, lpb) - lip_have                               # the part of the second pose that is the mouth opening
    quiet, wide = f.get("lips", (0.06, 0.32))
    lip_tab = [(r, nets.lip(xs, lp, r) - lip_have) for r in np.linspace(0.0, max(wide * 1.2, lp), 25)]

    def lips(r):
        k = min(len(lip_tab) - 2, max(0, int(np.searchsorted([a for a, _ in lip_tab], r)) - 1))
        (r0, d0), (r1, d1) = lip_tab[k], lip_tab[k + 1]
        w = float(np.clip((r - r0) / (r1 - r0 + 1e-9), 0, 1))
        return d0 * (1 - w) + d1 * w

    t0 = time.time()
    for k, i in enumerate(range(n) if frames is None else frames):
        mix = float(perf["mix"][i])
        g = mix * to
        ang, exp, scale, tr = s["ang"].copy(), s["exp"] + mix * smile, s["scale"], s["t"]
        if b is not None and g > 0:
            ang = ang + g * (b["ang"] - s["ang"])
            exp = exp + g * (b["exp"] - s["exp"])
            scale = scale * (1 + g * (b["scale"] / s["scale"] - 1))
            tr = tr + g * (b["t"] - s["t"])
        R = rot(*(ang + perf["turn"][i]))
        xd = nets.place(s["kp"], R, exp, scale, tr)
        turn = Rs.transpose(1, 2) @ R                                      # carries a change made at the still's pose over to this one
        talk, bl = float(perf["talk"][i]), float(perf["blink"][i]) * open_eye
        if talk > 0:
            want = quiet + (wide - quiet) * float(perf["mouth"][i])
            xd = xd + talk * ((lips(want) - g * lip_b) @ turn)
        if bl > 0:
            xd = xd + bl * (1 - g * float(np.clip(1 - eyb / ((le + re) / 2 + 1e-6), 0, 1))) * (shut @ turn)
        still = mix == 0 and talk == 0 and bl == 0 and not perf["turn"][i].any()
        out[k] = stage.patch(xs if still else nets.stitch(xs, xd))        # a face that does nothing is the key frame itself
        if k % 24 == 0:
            print(f"  {spec['id']} frame {i}/{n}  {time.time() - t0:.0f}s", flush=True)
    return dict(eyes=[round(le, 3), round(re, 3)], lips=round(lp, 3), pose=[round(float(v), 1) for v in s["ang"]],
                pose2=None if b is None else [round(float(v), 1) for v in b["ang"]],
                covers=round(SIZE / math.sqrt(abs(np.linalg.det(stage.m[:2, :2])))), at=stage.at)


# ------------------------------------------------------------------ files
def clip_times(film, wd):
    """For each shot: (seconds its clip runs, seconds before the shot proper, [(voice file, seconds into the clip), ...])."""
    tl = json.loads((wd / "timeline.json").read_text())
    out = {}
    for s in tl["shots"]:
        head = s["head"]
        lines = [(wd / v["file"], v["t"] - s["start"] + head) for v in tl["vo"] if v.get("shot") == s["id"]]
        out[s["id"]] = (head + s["dur"] + s["tail"], head, lines)
    return out, tl["fps"]


def signature(spec, total, head, lines, stills):
    blob = json.dumps([spec["face"], spec.get("pose2"), round(total, 4), round(head, 4),
                       [(p.name, round(at, 4), p.stat().st_mtime_ns if p.exists() else 0) for p, at in lines],
                       [(p.name, p.stat().st_mtime_ns) for p in stills if p.exists()], SIZE, SCALE, VY], default=str, sort_keys=True)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def sheet(frames, path, cols=6, labels=None):
    """A strip of the face over the shot, to look at."""
    tiles = []
    for i in np.linspace(0, len(frames) - 1, min(len(frames), cols * 2)).astype(int):
        im = np.array(frames[i])
        cv2.putText(im, str(i if labels is None else labels[i]), (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        tiles.append(im)
    tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % cols)
    img = np.vstack([np.hstack(tiles[k:k + cols]) for k in range(0, len(tiles), cols)])
    k = min(1.0, 2400 / img.shape[1])
    cv2.imwrite(str(path), cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 90])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--preview", action="store_true", help="every eighth frame, and only the strip to look at")
    a = ap.parse_args(argv)
    film = load_film(a.film)
    wd = work_dir(film.SLUG)
    (wd / "face").mkdir(exist_ok=True)
    times, fps = clip_times(film, wd)
    from . import plan
    away = plan.routed_elsewhere(film)      # a clip another route makes brings its own acting
    nets = None
    for spec in film.all_shots():
        sid = spec["id"]
        if not spec.get("face") or (a.only and sid not in a.only):
            continue
        if f"video:{sid}" in away:
            print(f"skip {sid}: made by {away[f'video:{sid}']} (python -m studio.produce)", flush=True)
            continue
        total, head, lines = times[sid]
        stills = [wd / "stills" / f"{sid}.png", wd / "stills" / f"{sid}b.png"]
        sig = signature(spec, total, head, lines, stills)
        meta = wd / "face" / f"{sid}.json"
        if not (a.force or a.preview) and meta.exists() and json.loads(meta.read_text()).get("sig") == sig and (wd / "face" / f"{sid}.npy").exists():
            print(f"{sid}: up to date", flush=True)
            continue
        nets = nets or Nets()
        rgb = cv2.cvtColor(cv2.imread(str(stills[0])), cv2.COLOR_BGR2RGB)
        rgb2 = None
        if spec.get("pose2") and stills[1].exists():
            rgb2 = cv2.cvtColor(cv2.imread(str(stills[1])), cv2.COLOR_BGR2RGB)
            if rgb2.shape != rgb.shape:
                rgb2 = cv2.resize(rgb2, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_CUBIC)
        n = int(round(total * fps))
        voices = [(at, *envelope(p, fps)) for p, at in lines if spec["face"].get("speak") and p.exists()]
        t0 = time.time()
        stage = Stage(nets, rgb, spec["face"]["at"])
        y0, y1, x0, x1 = stage.box
        if a.preview:
            frames = list(range(0, n, 8))
            out = np.zeros((len(frames), y1 - y0, x1 - x0, 3), np.uint8)
            notes = act(stage, rgb2, spec, n, fps, head, voices, out, frames)
            sheet(out, wd / "face" / f"{sid}_preview.jpg", cols=8, labels=frames)
            np.save(wd / "face" / f"{sid}_preview.npy", out)
            print(f"{sid}: preview of {len(frames)} frames, {time.time() - t0:.0f}s  {notes}", flush=True)
            continue
        meta.unlink(missing_ok=True)                                         # no half-written shot passes for a finished one
        out = np.lib.format.open_memmap(wd / "face" / f"{sid}.npy", mode="w+", dtype=np.uint8, shape=(n, y1 - y0, x1 - x0, 3))
        notes = act(stage, rgb2, spec, n, fps, head, voices, out)
        out.flush()
        meta.write_text(json.dumps(dict(sig=sig, fps=fps, n=n, box=list(stage.box), size=[rgb.shape[1], rgb.shape[0]], **notes)))
        sheet(out, wd / "face" / f"{sid}.jpg")
        print(f"{sid}: {n} frames, {time.time() - t0:.0f}s  {notes}", flush=True)


if __name__ == "__main__":
    main()
