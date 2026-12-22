"""Automatic checks on a film's clips: the faults the frame-by-frame audit of the GPT film found by eye, measured.

    python -m studio.qc films/tianmu [--only B06 C01] [--out qc.json]

Each shot's clip (clips/<id>.mp4) is read over the part the cut uses, plus the second after it, and these are
reported, each with the frames (of the clip) where it happens:

  cut        a hard cut inside the clip: one frame unlike the frame before it
  change     the picture turns into another one within a third of a second: a hidden dissolve, a morph, a jump to
             another set-up. Measured after the camera's own move is taken out, against the clip's usual change.
  dissolve   a change whose middle frames are a mix of the picture before and the picture after it
             (both also over two thirds of a second, for a slow dissolve or fade)
  jump       one frame changes several times as much as those around it, too little for a cut: a door that snaps
             back, carvings that re-form, pebbles that pop in
  jolt       a burst of motion far above the clip's own (a whip pan, a smear, a jump)
  flash      the picture brightens and is back within a second (lightning, a flare): not a fault by
             itself, listed so that an unwanted one is seen
  flicker    the brightness jumps and comes back within three frames
  held       nothing in the picture moves but the camera: a still picture being panned
  replay     the shot opens on a picture from earlier in the shot before it, not from where that shot ends
  mouth      on a shot where someone is seen speaking, the mouth hardly moves while the line is heard
  beat       a frame missing once a second: the motion jumps two frames' worth every 24 frames (a provider's 25 to
             24 fps conversion); python -m studio.mend puts the frames back
  cadence    every 4th step moves about twice as far as the three before it (a provider's 30 to 24 fps conversion,
             which drops every 5th frame; people seem to move in slow motion): the clip's motion folded on 4 phases
             against a fold on 5 (studio.mend.cadence), not on near-still shots; python -m studio.mend retimes it.
             A clip with the cadence is not also reported as a beat

What has to be understood (two suns, a hat, a face that is another man's, the period) is judged by eye against the
shot's checklist; these checks find what can be measured, so that nothing measurable reaches the eye unflagged.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from . import mend

W, H = 160, 90
K = 8                 # frames either side for the change test (a third of a second at 24 fps)
CUT_MAD, CUT_HIST = 22.0, 0.30
CHANGE_RATIO, CHANGE_MIN = 2.4, 0.30
MIX = 0.5
HELD = 0.45
REPLAY_CORR, REPLAY_GAIN = 0.8, 0.2
NOT_FAULTS = {"flash"}
JUMP_MIN, JUMP_RATIO = 3.0, 3.2


def read(path, start=0.0, seconds=None, size=(W, H)):
    """(grey float32 frames, colour histograms) of a video, scaled to size."""
    import cv2
    w, h = size
    cmd = ["ffmpeg", "-loglevel", "error", "-ss", f"{start:.3f}", "-i", str(path)]
    if seconds:
        cmd += ["-t", f"{seconds:.3f}"]
    cmd += ["-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    bgr = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    grey = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in bgr]).astype(np.float32) if len(bgr) else \
        np.zeros((0, h, w), np.float32)
    hists = []
    for f in bgr:
        hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256])
        hists.append(cv2.normalize(hist, hist))
    return grey, hists


def _z(x):
    x = x[6:-6, 6:-6]
    return (x - x.mean()) / (x.std() + 1e-3)


def _align(ref, mov):
    """mov warped onto ref by the affine move that best explains it (the camera's), or as it is."""
    import cv2
    w = np.eye(2, 3, dtype=np.float32)
    (dx, dy), _ = cv2.phaseCorrelate(ref.astype(np.float64), mov.astype(np.float64))
    w[0, 2], w[1, 2] = dx, dy        # start from the shift, so that a fast pan is still followed
    try:
        _, w = cv2.findTransformECC(ref, mov, w, cv2.MOTION_AFFINE,
                                    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 1e-4), None, 3)
    except cv2.error:
        return mov
    return cv2.warpAffine(mov, w, (ref.shape[1], ref.shape[0]), flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP)


def measure(grey, hists):
    """Per frame: change from the frame before (mean abs, histogram distance), motion, brightness, and the change
    over 2K frames with the camera taken out, with how well the middle frame is explained as a mix of the two ends."""
    import cv2
    n = len(grey)
    out = {k: np.zeros(n, np.float32) for k in ("mad", "hist", "flow", "lum", "change", "slow", "mix", "left")}
    blur = [cv2.GaussianBlur(g, (3, 3), 0) for g in grey]
    for i in range(n):
        out["lum"][i] = grey[i].mean()
        if i:
            out["mad"][i] = np.abs(grey[i] - grey[i - 1]).mean()
            out["hist"][i] = cv2.compareHist(hists[i - 1], hists[i], cv2.HISTCMP_BHATTACHARYYA)
            flow = cv2.calcOpticalFlowFarneback(grey[i - 1].astype(np.uint8), grey[i].astype(np.uint8), None,
                                                0.5, 2, 9, 2, 5, 1.1, 0)
            out["flow"][i] = np.linalg.norm(flow, axis=2).mean()
    for i in range(n):
        a, b = max(0, i - K), min(n - 1, i + K)
        if b - a < K:
            continue
        f, pa, pb = blur[i], _align(blur[i], blur[a]), _align(blur[i], blur[b])
        zf, za, zb = _z(f), _z(pa), _z(pb)
        ea, eb = np.sqrt(((zf - za) ** 2).mean()), np.sqrt(((zf - zb) ** 2).mean())
        d = za - zb
        al = float(np.clip(((zf - zb) * d).sum() / ((d * d).sum() + 1e-6), 0, 1))
        out["mix"][i] = np.sqrt(((zf - (al * za + (1 - al) * zb)) ** 2).mean()) / (min(ea, eb) + 1e-6)
        out["change"][i] = np.sqrt(((_z(blur[a]) - _z(_align(blur[a], blur[b]))) ** 2).mean())
        a2, b2 = max(0, i - 2 * K), min(n - 1, i + 2 * K)
        if b2 - a2 >= 2 * K:      # the same over twice the span: a slow dissolve or a fade spread over a second
            out["slow"][i] = np.sqrt(((_z(blur[a2]) - _z(_align(blur[a2], blur[b2]))) ** 2).mean())
        if i + 4 < n:   # how much of the picture still changes over 4 frames once the camera's move is taken out
            raw = np.abs(grey[i] - grey[i + 4])[8:-8, 8:-8].mean()
            left = np.abs(grey[i] - _align(grey[i], grey[i + 4]))[8:-8, 8:-8].mean()
            out["left"][i] = left / (raw + 1e-6) if raw > 0.5 else 1.0
    return out


def _runs(mask, gap=2):
    """[(first, last)] of the true stretches of mask, joining stretches less than gap apart."""
    idx = np.flatnonzero(mask)
    runs = []
    for i in idx:
        if runs and i - runs[-1][1] <= gap:
            runs[-1][1] = int(i)
        else:
            runs.append([int(i), int(i)])
    return [tuple(r) for r in runs]


def findings(m, used=None, fps=24, cadence=None):
    """The faults in one clip's measures. used = the number of frames the cut uses (the rest is the handle):
    a fault beyond it is still reported, as outside the cut. cadence: studio.mend.cadence on the same frames' motion
    (check measures it from the clip), or None if it was not measured."""
    n = len(m["mad"])
    used = n if used is None else min(used, n)
    found = []

    def add(kind, first, last, **detail):
        found.append(dict(kind=kind, frames=[int(first), int(last)], in_cut=bool(first < used),
                          seconds=round(first / fps, 2), **{k: round(float(v), 3) for k, v in detail.items()}))

    lum = m["lum"]
    jumps = [i for i in range(1, n) if m["mad"][i] > CUT_MAD or m["hist"][i] > CUT_HIST]
    # a flash (lightning, a flare): the picture brightens and is back within a second. Not a cut, and
    # the frames it spans are left out of the other tests; it is reported so that an unwanted one can be seen.
    flashes = set()
    for i in jumps:
        if i in flashes:
            continue
        rise = lum[i] - lum[i - 1]
        back = [j for j in range(i + 1, min(n, i + fps + 1)) if lum[j] - lum[i - 1] < 0.35 * rise]
        if rise > 12 and back:
            flashes.update(range(i, back[0] + 1))
            add("flash", i, back[0], jump=lum[i] - lum[i - 1])
    cuts = [i for i in jumps if i not in flashes]
    for i in cuts:
        add("cut", i - 1, i, mad=m["mad"][i], hist=m["hist"][i])
    cuts += sorted(flashes)
    marked = []
    for key, span in (("change", K), ("slow", 2 * K)):
        ch = m.get(key)
        if ch is None:
            continue
        valid = ch > 0
        if valid.sum() < 2 * K:
            continue
        base = float(np.median(ch[valid]))
        hot = valid & (ch > max(CHANGE_MIN, CHANGE_RATIO * base))
        for a, b in _runs(hot):
            if b - a < 2 or any(a - span <= c <= b + span for c in cuts) or any(a <= y and x <= b for x, y in marked):
                continue
            marked.append((a, b))
            seg = slice(a, b + 1)
            kind = "dissolve" if float(m["mix"][seg].min()) < MIX else "change"
            add(kind, a, b, peak=ch[seg].max(), usual=base, mix=m["mix"][seg].min(), over=span * 2)
    # a jump: one frame that changes several times as much as the frames around it, too little for a cut (a door
    # that snaps back, carvings that re-form, pebbles that pop in)
    mad = m["mad"]
    for i in range(2, n - 1):
        local = float(np.median(mad[max(1, i - 12):i + 13]))
        steady = abs(lum[i] - lum[i - 1]) < 1.5          # not a flash of light, which flickers by its nature
        if steady and mad[i] > max(JUMP_MIN, JUMP_RATIO * local) and i not in cuts \
                and not any(x <= i <= y for x, y in marked):
            add("jump", i - 1, i, mad=mad[i], usual=local)
    # the long steps of a 4-step cadence (frame i - 1 to i, i - 1 on the cadence's phase) are that one fault, reported
    # once as the cadence below, not each as a jolt
    long = set()
    if cadence and cadence.get("found"):
        long = {i for i in range(1, n) if (i - 1) % mend.CADENCE == cadence["phase"]}
    fl = m["flow"][1:]
    if len(fl) >= 10:
        med = float(np.median(fl))
        spread = float(np.median(np.abs(fl - med))) + 1e-3
        for a, b in _runs(m["flow"] > med + 12 * spread + 0.6):
            if not any(a - 2 <= c <= b + 2 for c in cuts) and not all(i in long for i in range(a, b + 1)):
                add("jolt", a, b, flow=m["flow"][a:b + 1].max(), usual=med)
    for i in range(2, n - 3):
        if abs(lum[i] - lum[i - 1]) > 5 and abs(lum[i + 2] - lum[i - 1]) < 2 and i not in cuts:
            add("flicker", i, i + 2, jump=lum[i] - lum[i - 1])
    if cadence and cadence.get("found"):
        ks = cadence["doubles"]
        add("cadence", ks[0], ks[-1] + 1, lift=cadence["fold"][cadence["phase"]], control=max(cadence["control"]),
            doubles=len(ks), phase=cadence["phase"], motion=cadence["motion"])
    else:
        gaps = mend.beat(m["mad"][1:], fps)
        if gaps:
            add("beat", gaps[0], gaps[-1] + 1, gaps=len(gaps))
    left = m["left"][: max(0, used - 4)]
    left = left[left > 0]
    if len(left) >= 24 and float(np.median(left)) < HELD:
        add("held", 0, used - 1, left=float(np.median(left)))
    return found


def replay(prev_grey, grey, fps=24, head_frames=48):
    """The opening of a shot against the shot before it: a finding if it matches a picture from earlier in that shot
    much better than the picture that shot ends on (a clip started from the same key frame again)."""
    import cv2
    if len(prev_grey) < 2 or len(grey) < 1:
        return None

    def small(frames):
        x = np.stack([cv2.resize(f, (64, 36), interpolation=cv2.INTER_AREA).ravel() for f in frames])
        return (x - x.mean(1, keepdims=True)) / (x.std(1, keepdims=True) + 1e-6)
    a, p = small(grey[:head_frames]), small(prev_grey)
    corr = a @ p.T / a.shape[1]
    k = int(np.argmax(corr.max(1)))
    j = int(np.argmax(corr[k]))
    best, last = float(corr[k, j]), float(corr[k, -1])
    if best > REPLAY_CORR and best - last > REPLAY_GAIN and j < len(prev_grey) - fps:
        return dict(kind="replay", frames=[k, k], in_cut=True, seconds=round(k / fps, 2), matches_frame=j,
                    corr=round(best, 3), corr_with_end=round(last, 3))
    return None


def mouth(grey, boxes, voice, fps=24):
    """How much the mouth moves while a line is heard, against how much the rest of the face moves.
    boxes: one face box (x, y, w, h) per frame in grey's scale, or None; voice: 0/1 per frame (the line is heard)."""
    lip, rest = [], []
    for i in range(1, len(grey)):
        b = boxes[i] if i < len(boxes) else None
        if b is None or not voice[i]:
            continue
        x, y, w, h = (int(round(v)) for v in b)
        if w < 12:
            continue
        d = np.abs(grey[i] - grey[i - 1])
        lip.append(d[y + int(0.62 * h): y + h, x + int(0.25 * w): x + int(0.75 * w)].mean())
        rest.append(d[y + int(0.15 * h): y + int(0.45 * h), x: x + w].mean())
    if len(lip) < fps:
        return None
    ratio = float(np.median(lip) / (np.median(rest) + 1e-3))
    if ratio < 1.3:
        return dict(kind="mouth", frames=[0, len(grey) - 1], in_cut=True, seconds=0.0, ratio=round(ratio, 2))
    return None


def check(clip, seconds=None, used=None, fps=24):
    """(findings, grey frames) of one clip read from its first frame for `seconds` (all of it if None): the measures
    above, and the 4-step cadence (studio.mend.cadence) on the same frames' motion. used: as findings."""
    grey, hists = read(clip, 0, seconds)
    c = mend.cadence(mend.motion(clip, seconds), fps)
    return findings(measure(grey, hists), used=used, fps=fps, cadence=c), grey


def check_film(film, work, only=None, fps=24):
    """{shot id: [findings]} for every shot whose clip is in the work folder."""
    tl = json.loads((work / "timeline.json").read_text(encoding="utf-8"))
    shots = tl["shots"]
    report, prev = {}, None
    for s in shots:
        clip = work / "clips" / f"{s['id']}.mp4"
        if not clip.is_file() or (only and s["id"] not in only):
            prev = None
            continue
        need = s.get("head", 0) + s["dur"] + s.get("tail", 0)
        found, grey = check(clip, need + 1.0, used=int(round(need * fps)), fps=fps)
        if prev is not None and s.get("trans", "cut") == "cut":
            r = replay(prev, grey[int(round(s.get("head", 0) * fps)):], fps)
            if r:
                found.append(r)
        report[s["id"]] = found
        prev = grey[: int(round(need * fps))]
    return report


def main(argv=None):
    from . import load_film, work_dir
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    film = load_film(a.film)
    work = work_dir(film.SLUG)
    report = check_film(film, work, set(a.only) if a.only else None)
    out = Path(a.out) if a.out else work / "qc.json"
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    faults = {k: [f["kind"] for f in v if f["in_cut"] and f["kind"] not in NOT_FAULTS] for k, v in report.items()}
    bad = {k: v for k, v in faults.items() if v}
    for k, v in bad.items():
        print(f"{k}: {', '.join(v)}")
    print(f"{len(report)} clips checked, {len(bad)} with a fault in the cut -> {out}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
