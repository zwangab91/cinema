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

A provider can also hand over one frame darker or brighter than the frames either side of it, which agree: a flicker
in a still moment (Tianmu's C10 from Omni, frame 189 of 240). `--frames` makes such frames again from their two
neighbours, on the clip as it is in place, with one shot in --only:

    python -m studio.mend films/tianmu --only C10 --frames 192

A mend of a clip that was mended before notes the mend it follows (`follows`), so the journal still sees the clip it
accepted, and studio.lipsync still times lines by the frames put back the first time.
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
SEARCH = 5               # frames either side of the expected place that each gap is looked for in (see follow)
HIT = 1.3                # a plain jump: where the skip is followed from second to second, enough of them make a beat
STEP = 1.45              # a lone double step (see steps)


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
    # a frame is put back only where the jump is seen: one put where nothing was lost makes the motion hesitate
    if meds[ph] >= LIFT and meds[ph] - second >= STANDOUT:
        return [k for k, seen in follow(r, ph, fps) if seen]
    # no one place stands out over the whole clip: the skip may have moved part way through. Follow it from each
    # place in the first second and keep the run that meets a plain jump in most seconds.
    best, hits = None, 0
    for ph in range(fps):
        run = follow(r, ph, fps)
        n = sum(r[k] >= HIT for k, _ in run)
        if n > hits:
            best, hits = run, n
    if best and hits >= max(4, 0.6 * len(best)):
        return [k for k, seen in best if seen]
    return []


def steps(d):
    """Single frames where the picture moves about twice as far as on the frames either side, away from the clip's
    ends: a lone dropped frame (or a seam that pops) outside any once-a-second beat."""
    d = np.asarray(d, np.float32)
    near = np.convolve(d, np.ones(9) / 9, mode="same")
    r = d / np.maximum(near, 1e-3)
    return [int(k) for k in range(2, len(d) - 2) if r[k] >= STEP and r[k - 1] < LIFT and r[k + 1] < LIFT]


def follow(r, start, fps=FPS):
    """The skip followed from second to second: [(frame, seen)]. The skip does not keep one place in the second for
    the whole clip (in several clips it moves by 2-4 frames part way through, and the spacing can run 20-28), so each
    one is looked for within SEARCH frames of where the last one says it should be, and taken where the jump stands
    out (seen). Where none stands out the expected place is kept (not seen), and the search goes on from there."""
    out, pos = [], int(start)
    while pos < len(r) - 1:
        lo, hi = max(1, pos - SEARCH), min(len(r) - 1, pos + SEARCH + 1)
        k = lo + int(np.argmax(r[lo:hi])) if hi > lo else pos
        seen = bool(r[k] >= LIFT)
        pos = k if seen else pos
        out.append((int(pos), seen))
        pos += fps
    return out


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


def mend(src, dst, gaps, fps=FPS, crf=12, swap=()):
    """Write src to dst with a frame put back after each frame in gaps, and each frame in swap (a flicker) made again
    from the frames either side of it. Returns the frames written."""
    w, h = size_of(src)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)], stdin=subprocess.PIPE)

    def read():
        b = dec.stdout.read(w * h * 3)
        return np.frombuffer(b, np.uint8).reshape(h, w, 3) if len(b) == w * h * 3 else None

    want, swap, swapped = set(gaps), set(swap), set()
    before = written = None          # the frame before, as it came and as it was written
    k = n = 0
    try:
        cur = read()
        while cur is not None:
            after = read()
            out = cur
            if k in swap and before is not None and after is not None:
                out = between(before, after)
                swapped.add(k)
            if written is not None and (k - 1) in want:
                enc.stdin.write(between(written, out).tobytes())
                n += 1
            enc.stdin.write(out.tobytes())
            n += 1
            before, written, cur, k = cur, out, after, k + 1
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode:
        raise RuntimeError(f"{dst}: the encoder failed ({enc.returncode})")
    if swap - swapped:
        raise ValueError(f"{src}: frame {', '.join(map(str, sorted(swap - swapped)))} has no frame on both sides "
                         f"(the clip has {k})")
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


def chain(note) -> list:
    """The mends of one clip, first to last: a note and every mend it follows (a later mend of the same clip)."""
    out = []
    while note:
        out.insert(0, note)
        note = note.get("follows")
    return out


def timing_gaps(note) -> list:
    """The frames put back that set the clip's timing against the provider's: a mend that only made frames again
    (`swapped`) adds none, so the mend it follows sets it."""
    while note and not note.get("gaps") and note.get("follows"):
        note = note["follows"]
    return list((note or {}).get("gaps") or [])


def run(film, only=None, dry_run=False, log=print, redo=False, lone=False, frames=None) -> dict:
    """Find and mend every clip of the film with a once-a-second skip. Returns {shot id: note} of what it mended.

    redo: mend again, from the kept original, every clip mended before whose gaps are now found elsewhere (the clip
    as mended is kept in clips/old too). lone: in a clip with no once-a-second beat, mend its lone double steps
    (steps); use it with `only`, on clips looked at, as a flash or a cut inside a clip is a double step too.
    frames: make these frames of the one clip in `only` again from their neighbours (a flicker), counted in the clip
    as it is in place; nothing else is looked for."""
    frames = sorted(set(frames or ()))
    if frames and (not only or len(only) != 1):
        raise SystemExit("--frames: name exactly one shot with --only")
    wd = work_dir(film.SLUG)
    clips, done = wd / "clips", notes(wd)
    mended = {}
    for s in film.all_shots():
        sid = s["id"]
        p = clips / f"{sid}.mp4"
        if (only and sid not in only) or not p.exists():
            continue
        src, earlier = p, None
        if frames:
            gaps = []
            log(f"{sid}: frame {', '.join(map(str, frames))} made again from its neighbours")
        elif redo and sid in done and (wd / done[sid]["replaced"]).exists() and _sha(p) == done[sid]["sha256"]:
            src, earlier = wd / done[sid]["replaced"], done[sid]
            d = change(src)
            gaps = beat(d) or (steps(d) if lone else [])
            if gaps == earlier["gaps"]:
                continue
            log(f"{sid}: mended before at {len(earlier['gaps'])} gaps, {sum(g not in gaps for g in earlier['gaps'])} "
                f"of them off the skip; mending again from {earlier['replaced']}")
        else:
            d = change(p)
            gaps = beat(d) or (steps(d) if lone else [])
        if not gaps and not frames:
            continue
        if gaps:
            log(f"{sid}: a frame missing after frames {gaps[0]}, {gaps[1] if len(gaps) > 1 else ''}... ({len(gaps)} gaps)")
        if dry_run:
            mended[sid] = {"gaps": gaps, **({"swapped": frames} if frames else {})}
            continue
        (clips / "old").mkdir(exist_ok=True)
        k = 1
        while (clips / "old" / f"{sid}.{k}.mp4").exists():
            k += 1
        old = clips / "old" / f"{sid}.{k}.mp4"
        tmp = clips / f".{sid}.mend.mp4"
        try:
            written = mend(src, tmp, gaps, swap=frames)
        except ValueError:
            tmp.unlink(missing_ok=True)
            raise
        before = _sha(p)
        p.rename(old)
        tmp.rename(p)
        note = {"replaced": f"clips/old/{old.name}", "replaced_sha256": before, "sha256": _sha(p), "gaps": gaps,
                "frames": written, **({"swapped": frames} if frames else {})}
        if earlier:   # mended again from the original: the original stays the source, the first mend is kept
            note.update(replaced=earlier["replaced"], replaced_sha256=earlier["replaced_sha256"],
                        superseded=dict(earlier, kept_as=f"clips/old/{old.name}", kept_sha256=before))
        elif sid in done and done[sid].get("sha256") == before:   # a further mend of the clip mended before
            note["follows"] = done[sid]
        elif sid in done:   # a mend of an earlier clip of this shot (the clip has been retaken since)
            note["earlier_clip"] = done[sid]
        done[sid] = mended[sid] = note
        (clips / "mended.json").write_text(json.dumps(done, indent=1) + "\n")
        log(f"{sid}: mended, {written} frames (was kept as {note['replaced']})")
    return mended


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--dry-run", action="store_true", help="say what it would mend; change nothing")
    ap.add_argument("--redo", action="store_true",
                    help="mend again from the kept original any clip whose gaps are now found elsewhere")
    ap.add_argument("--lone", action="store_true",
                    help="in clips with no beat, mend lone double steps too (with --only, on clips looked at)")
    ap.add_argument("--frames", nargs="+", type=int, metavar="N",
                    help="make these frames of the one clip in --only again from their neighbours (a flicker), "
                         "counted from 0 in the clip as it is in place")
    a = ap.parse_args(argv)
    run(load_film(a.film), a.only, a.dry_run, redo=a.redo, lone=a.lone, frames=a.frames)


if __name__ == "__main__":
    main()
