"""Mend clips that skip a frame once a second.

Some providers make a clip at 25 frames a second and hand it over at 24 by dropping one frame in every 25 (seen in
Gemini Omni's and Seedance's own files): the motion jumps two frames' worth once a second, a 1 Hz judder that a
camera move or a wingbeat makes plain. `beat` finds that pattern in a clip's frame-to-frame change; `mend` puts a
frame back at each gap, made from its two neighbours by optical flow. The clip gets one frame longer for each second
and its motion about 4 % slower; nothing else in it changes.

    python -m studio.mend films/tianmu [--only F04 B12] [--dry-run]

A mended clip's original is kept as clips/old/<id>.<n>.mp4 and the mend is noted in clips/mended.json, which the
journal reads to take the mended clip as the accepted one (studio.journal). Run it again and a clip already mended
is found steady and left alone.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from . import load_film, work_dir

FPS = 24
W, H = 192, 108          # the size the change is measured at
LIFT = 1.18              # the frames on the beat change at least this much more than the frames around them ...
STANDOUT = 0.12          # ... and clearly more than on any other beat of the second (a clip's own rhythm, a
                         # wave or a wingbeat, is not tied to one frame in 24)


def change(path) -> np.ndarray:
    """The mean change from each frame to the next (one fewer than the frames), on small grey frames."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={W}:{H}", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    return np.abs(np.diff(f, axis=0)).mean((1, 2)) if len(f) > 1 else np.zeros(0, np.float32)


def beat(d, fps=FPS):
    """The gaps of a once-a-second skip in a clip's frame-to-frame change `d` (as `change` gives it): the frames k
    after which a frame is missing (the jump is from frame k to k+1), or [] if the clip has no such beat.

    Each frame's change is taken against the change around it; for each of the 24 places in a second the median of
    that over the clip is compared. A skip lifts one place well above the rest."""
    d = np.asarray(d, np.float32)
    if len(d) < 2 * fps:
        return []
    near = np.convolve(d, np.ones(9) / 9, mode="same")
    r = d / np.maximum(near, 1e-3)
    meds = np.array([np.median(r[np.arange(ph, len(d), fps)]) for ph in range(fps)])
    ph, second = int(np.argmax(meds)), float(np.sort(meds)[-2])
    if meds[ph] < LIFT or meds[ph] - second < STANDOUT:
        return []
    return [int(k) for k in range(ph, len(d), fps)]


def between(a, b):
    """The frame half way between frames a and b (uint8 RGB), by optical flow both ways, measured at half size."""
    import cv2
    h, w = a.shape[:2]
    sa, sb = (cv2.cvtColor(cv2.resize(x, (w // 2, h // 2), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
              for x in (a, b))
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    fab, fba = dis.calc(sa, sb, None), dis.calc(sb, sa, None)
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))

    def half(img, flow):
        f = cv2.resize(flow, (w, h), interpolation=cv2.INTER_LINEAR) * 2.0
        return cv2.remap(img, gx - 0.5 * f[..., 0], gy - 0.5 * f[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    return cv2.addWeighted(half(a, fab), 0.5, half(b, fba), 0.5, 0)


def size_of(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout
    w, h = (int(x) for x in out.strip().split(",")[:2])
    return w, h


def mend(src, dst, gaps, fps=FPS, crf=12):
    """Write src to dst with a frame put back after each frame in gaps. Returns the frames written."""
    w, h = size_of(src)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)], stdin=subprocess.PIPE)
    want, prev, k, n = set(gaps), None, 0, 0
    try:
        while True:
            b = dec.stdout.read(w * h * 3)
            if len(b) < w * h * 3:
                break
            cur = np.frombuffer(b, np.uint8).reshape(h, w, 3)
            if prev is not None and (k - 1) in want:
                enc.stdin.write(between(prev, cur).tobytes())
                n += 1
            enc.stdin.write(cur.tobytes())
            n += 1
            prev, k = cur, k + 1
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode:
        raise RuntimeError(f"{dst}: the encoder failed ({enc.returncode})")
    return n


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def notes(work) -> dict:
    """{shot id: note} of every clip mended in this work folder (clips/mended.json)."""
    p = Path(work) / "clips" / "mended.json"
    return json.loads(p.read_text()) if p.exists() else {}


def run(film, only=None, dry_run=False, log=print) -> dict:
    """Find and mend every clip of the film with a once-a-second skip. Returns {shot id: note} of what it mended."""
    wd = work_dir(film.SLUG)
    clips, done = wd / "clips", notes(wd)
    mended = {}
    for s in film.all_shots():
        sid = s["id"]
        p = clips / f"{sid}.mp4"
        if (only and sid not in only) or not p.exists():
            continue
        gaps = beat(change(p))
        if not gaps:
            continue
        log(f"{sid}: a frame missing after frames {gaps[0]}, {gaps[1] if len(gaps) > 1 else ''}... ({len(gaps)} gaps)")
        if dry_run:
            mended[sid] = {"gaps": gaps}
            continue
        (clips / "old").mkdir(exist_ok=True)
        k = 1
        while (clips / "old" / f"{sid}.{k}.mp4").exists():
            k += 1
        old = clips / "old" / f"{sid}.{k}.mp4"
        tmp = clips / f".{sid}.mend.mp4"
        frames = mend(p, tmp, gaps)
        before = _sha(p)
        p.rename(old)
        tmp.rename(p)
        note = {"replaced": f"clips/old/{old.name}", "replaced_sha256": before, "sha256": _sha(p), "gaps": gaps,
                "frames": frames}
        done[sid] = mended[sid] = note
        (clips / "mended.json").write_text(json.dumps(done, indent=1) + "\n")
        log(f"{sid}: mended, {frames} frames (was kept as {note['replaced']})")
    return mended


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--dry-run", action="store_true", help="say what it would mend; change nothing")
    a = ap.parse_args(argv)
    run(load_film(a.film), a.only, a.dry_run)


if __name__ == "__main__":
    main()
