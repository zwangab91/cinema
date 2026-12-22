"""Mend clips that skip a frame once a second, and retime clips that step unevenly every 4 frames.

Some providers make a clip at 25 frames a second and hand it over at 24 by dropping one frame in every 25 (seen in
Gemini Omni's and Seedance's own files): the motion jumps two frames' worth once a second, a 1 Hz judder that a
camera move or a wingbeat makes plain. `beat` finds that pattern in a clip's frame-to-frame change; `mend` puts a
frame back at each gap, made from its two neighbours by optical flow. The clip gets one frame longer for each second
and its motion about 4 % slower; nothing else in it changes.

A clip made at 30 frames a second and handed over at 24 by dropping every 5th frame steps unevenly instead: every
4th step from one frame to the next is about twice as long as the three before it. The owner saw it as "everyone
moving in slow motion, unnatural" (Tianmu's F01, round 10). `cadence` finds it in the clip's motion (optical flow on
frames blurred so that the encoder's own pulse is not taken for it, folded on 4 phases and on 5 as a control);
`retime` resamples the clip at an even step, the same length as before, with the frames in between made by optical
flow. A once-a-second mend is the wrong fix for such a clip: `beat` would find a frame missing in each second and
slow the clip down further, so a clip is looked at for the cadence first, and `beat` leaves a 4-step cadence alone.

    python -m studio.mend films/tianmu [--only F04 B12] [--dry-run]

A mended or retimed clip's original is kept as clips/old/<id>.<n>.mp4 and the step is noted in clips/mended.json
(a retime as a note with no gaps and a `retimed` entry), which the journal reads to take the clip in place as the
accepted one (studio.journal). Run it again and a clip already mended or retimed is found steady and left alone. A
clip mended once a second before is looked at again in the original kept: if that runs at the 4-step cadence, the
original is retimed and the mend is kept in the note as `superseded`.

A provider can also hand over one frame darker or brighter than the frames either side of it, which agree: a flicker
in a still moment (Tianmu's C10 from Omni, frame 189 of 240). `--frames` makes such frames again from their two
neighbours, on the clip as it is in place, with one shot in --only:

    python -m studio.mend films/tianmu --only C10 --frames 192

A mend or retime of a clip that a mend put in place notes the mend it follows (`follows`), so the journal still
sees the clip it accepted, and studio.lipsync still times lines by the frames put back the first time.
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

# the 4-step cadence (see cadence): made at 30 frames a second, handed over at 24 by dropping every 5th frame
CADENCE = 4              # one step in CADENCE spans two of the maker's frames: CADENCE steps cover CADENCE + 1
CONTROL = 5              # the fold on 5 phases as a control: no such conversion lifts one of them
FLOW_W, FLOW_H = 480, 270    # the size the motion is measured at ...
BLUR = 4.0               # ... on frames blurred this much (Gaussian sigma), which takes out the encoder's B/P-frame
                         # pulse that otherwise looks like a cadence
BLOCK, TOP = 16, 24      # a step's motion: the mean of the TOP BLOCK x BLOCK blocks that move most
AROUND = 12              # each step is taken against the median of the steps up to AROUND either side of it
FOLD = 1.25              # the long phase of the fold on 4 (the fold's mean is 1) is at least this ...
APART = 0.3              # ... this much above the next phase of it (a once-a-second skip lifts one phase to about
                         # 1.1; an encoder's pulse lifts two together) ...
CLEAR = 0.2              # ... and this much above the highest phase of the fold on 5
DOUBLE = 1.4             # a step this many times the steps around it is a double step ...
SHARE = 0.4              # ... and at least this share of the long phase's steps are double
STILL = 0.3              # px a frame at FLOW_W x FLOW_H: a near-still shot (or stretch) folds to noise, and is left out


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
    that over the clip is compared. A skip lifts one place well above the rest.

    A clip whose every 4th step is long (a 30 to 24 fps conversion, see cadence) lifts six places in 24 and a jump
    stands out near every place, so it would look like a skip; it is not one, and [] is returned for it."""
    d = np.asarray(d, np.float32)
    if len(d) < 2 * fps:
        return []
    near = np.convolve(d, np.ones(9) / 9, mode="same")
    r = d / np.maximum(near, 1e-3)
    four = np.sort([np.median(r[ph::CADENCE]) for ph in range(CADENCE)])
    if four[-1] - four[-2] >= APART:     # one phase in 4 long: the cadence, which a frame put back would not mend
        return []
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


def motion_of(frames) -> np.ndarray:
    """How far the picture moves at each step from one grey frame to the next (one fewer than the frames): the mean
    flow, in px, of the TOP BLOCK x BLOCK blocks that move most, by Farneback optical flow on the frames blurred
    (sigma BLUR). The blocks that move most are the subject, not the still background; the blur takes out the
    encoder's frame-to-frame pulse in fine detail."""
    import cv2
    out, prev = [], None
    for f in frames:
        cur = cv2.GaussianBlur(np.ascontiguousarray(f, np.uint8), (0, 0), BLUR)
        if prev is not None:
            mag = np.linalg.norm(cv2.calcOpticalFlowFarneback(prev, cur, None, 0.5, 3, 15, 3, 5, 1.2, 0), axis=2)
            bh, bw = max(1, mag.shape[0] // BLOCK), max(1, mag.shape[1] // BLOCK)
            sy, sx = mag.shape[0] // bh, mag.shape[1] // bw
            blocks = mag[:bh * sy, :bw * sx].reshape(bh, sy, bw, sx).mean((1, 3)).ravel()
            out.append(float(np.sort(blocks)[-min(TOP, len(blocks)):].mean()))
        prev = cur
    return np.array(out, np.float32)


def motion(path, seconds=None) -> np.ndarray:
    """motion_of the clip's frames at FLOW_W x FLOW_H (its first `seconds` only, if given)."""
    cmd = ["ffmpeg", "-v", "error", "-i", str(path)]
    if seconds:
        cmd += ["-t", f"{seconds:.3f}"]
    raw = subprocess.run(cmd + ["-vf", f"scale={FLOW_W}:{FLOW_H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return motion_of(np.frombuffer(raw, np.uint8).reshape(-1, FLOW_H, FLOW_W))


def _around(v, half=AROUND):
    """The running median of v, over up to `half` steps either side (mirrored at the ends)."""
    if len(v) <= half:
        return np.full(len(v), np.median(v) if len(v) else 0.0, np.float32)
    padded = np.pad(v, half, mode="reflect")
    return np.median(np.lib.stride_tricks.sliding_window_view(padded, 2 * half + 1), axis=1).astype(np.float32)


def cadence(v, fps=FPS) -> dict:
    """Whether a clip steps unevenly every CADENCE frames, from its motion `v` (as `motion` gives it).

    Each step is divided by the running median of the steps around it and folded on CADENCE phases (the mean of the
    steps k with k % CADENCE == phase, the fold scaled to a mean of 1), and on CONTROL phases as a control. A clean
    clip folds to about [1, 1, 1, 1]; a 30 to 24 fps conversion to about [0.82, 0.82, 0.82, 1.45] (F01: [0.83, 0.81,
    0.82, 1.44], 84 double steps in 336, all at k % 4 == 3), with its fold on 5 flat. Steps where the picture moves
    less than STILL are left out, and a clip that moves less than that is not flagged: there the fold is noise.

    -> {found, steps, motion (the median step, px), and once the clip moves: phase (the long step's place in
    CADENCE), fold, control (the fold on CONTROL), doubles (the steps on that phase found double), share (of the
    phase's steps)}."""
    v = np.asarray(v, np.float32)
    n = len(v)
    out = {"found": False, "steps": n, "motion": round(float(np.median(v)), 3) if n else 0.0}
    if n < fps:
        return dict(out, why="short")
    near = _around(v)
    r = np.minimum(v / np.maximum(near, 1e-3), 3.0)
    moving = near >= STILL
    if out["motion"] < STILL or moving.sum() < fps:
        return dict(out, why="still")
    k = np.arange(n)

    def fold(p):
        f = np.array([r[moving & (k % p == q)].mean() if (moving & (k % p == q)).any() else 1.0 for q in range(p)])
        return f / f.mean()

    four, five = fold(CADENCE), fold(CONTROL)
    phase = int(np.argmax(four))
    lift, nxt = float(four[phase]), float(np.sort(four)[-2])
    on = moving & (k % CADENCE == phase)
    doubles = [int(i) for i in np.flatnonzero(on & (r >= DOUBLE))]
    share = len(doubles) / max(1, int(on.sum()))
    found = lift >= FOLD and lift - nxt >= APART and lift - float(five.max()) >= CLEAR and share >= SHARE
    return dict(out, found=bool(found), phase=phase, fold=[round(float(x), 2) for x in four],
                control=[round(float(x), 2) for x in five], doubles=doubles, share=round(share, 2))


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


def between(a, b, t=0.5):
    """The frame a fraction t of the way from frame a to frame b (uint8 RGB; half way by default), by DIS optical
    flow both ways, measured at half size: a moved t of the way along its flow, b moved back the rest of the way
    along its own, and the two mixed by how near each is."""
    import cv2
    t = float(t)        # a numpy float64 would make the maps float64, which remap refuses
    h, w = a.shape[:2]
    sa, sb = (cv2.cvtColor(cv2.resize(x, (w // 2, h // 2), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
              for x in (a, b))
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    fab, fba = dis.calc(sa, sb, None), dis.calc(sb, sa, None)
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))

    def part(img, flow, s):
        f = cv2.resize(flow, (w, h), interpolation=cv2.INTER_LINEAR) * 2.0
        return cv2.remap(img, gx - s * f[..., 0], gy - s * f[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    return cv2.addWeighted(part(a, fab, t), 1.0 - t, part(b, fba, 1.0 - t), t, 0)


def size_of(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout
    w, h = (int(x) for x in out.strip().split(",")[:2])
    return w, h


def frames_in(path) -> int:
    """The number of frames in a clip's video stream (its packets, counted without decoding)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                          "stream=nb_read_packets", "-of", "csv=p=0", str(path)], capture_output=True, text=True,
                         check=True).stdout
    return int(out.strip().split(",")[0])


def _pipes(src, dst, w, h, fps, crf):
    """(decoder of src to RGB frames, encoder of RGB frames to dst): libx264 at crf, fps, as the studio's clips."""
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)], stdin=subprocess.PIPE)
    return dec, enc


def source_times(steps, phase, cadence=CADENCE) -> np.ndarray:
    """When each frame of a clip that steps unevenly was made, in the maker's frames: 1 for each step, 2 across each
    double step (the steps k with k % cadence == phase)."""
    return np.concatenate([[0.0], np.cumsum([2.0 if k % cadence == phase else 1.0 for k in range(steps)])])


def retime(src, dst, phase, cadence=CADENCE, fps=FPS, crf=12) -> dict:
    """Write src to dst at an even step: src's frames were made at the times source_times gives, and dst's are taken
    at the maker's own rate, (cadence + 1) / cadence of its frames a step (1.25: tau = 1.25 j for frame j at 24 fps),
    as many of them as src has, so the clip keeps its length (where src's steps are not a whole number of cadences,
    its end comes up to one frame early or late; the last frame is held). Every cadence-th frame lands on one of
    src's and is that frame; the rest are made between the two nearest by optical flow (between), at the fraction
    of the way they lie. -> {frames, source_steps, double_steps, step, made_between}."""
    n = frames_in(src)
    if n < 2:
        raise ValueError(f"{src}: {n} frames, nothing to retime")
    times = source_times(n - 1, phase, cadence)
    step = (cadence + 1) / cadence
    w, h = size_of(src)
    dec, enc = _pipes(src, dst, w, h, fps, crf)
    size, made, wrote, have, i = w * h * 3, 0, 0, 0, 0

    def take():
        nonlocal have
        b = dec.stdout.read(size)
        if len(b) < size:
            raise RuntimeError(f"{src}: {have} frames decoded, {n} counted")
        have += 1
        return np.frombuffer(b, np.uint8).reshape(h, w, 3)

    try:
        a, b = take(), take()
        for j in range(n):
            tau = min(j * step, float(times[-1]))
            while times[i + 1] < tau - 1e-6:        # move on to the two source frames either side of tau
                a, b, i = b, take(), i + 1
            if abs(tau - times[i]) < 1e-6:
                out = a
            elif abs(tau - times[i + 1]) < 1e-6:
                out = b
            else:
                out = between(a, b, (tau - times[i]) / (times[i + 1] - times[i]))
                made += 1
            enc.stdin.write(np.ascontiguousarray(out).tobytes())
            wrote += 1
        if len(dec.stdout.read(size)) == size:
            raise RuntimeError(f"{src}: more frames decoded than the {n} counted")
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode:
        raise RuntimeError(f"{dst}: the encoder failed ({enc.returncode})")
    return {"frames": wrote, "source_steps": n - 1, "double_steps": sum(k % cadence == phase for k in range(n - 1)),
            "step": round(step, 4), "made_between": made}


def mend(src, dst, gaps, fps=FPS, crf=12, swap=()):
    """Write src to dst with a frame put back after each frame in gaps, and each frame in swap (a flicker) made again
    from the frames either side of it. Returns the frames written."""
    w, h = size_of(src)
    dec, enc = _pipes(src, dst, w, h, fps, crf)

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


def _kept(clips, sid):
    """A free name in clips/old for the clip in place of shot sid."""
    (clips / "old").mkdir(exist_ok=True)
    k = 1
    while (clips / "old" / f"{sid}.{k}.mp4").exists():
        k += 1
    return clips / "old" / f"{sid}.{k}.mp4"


def _install(clips, sid, p, tmp):
    """tmp put in place of p, p kept in clips/old. -> (where p was kept, p's sha256)."""
    old, before = _kept(clips, sid), _sha(p)
    p.rename(old)
    tmp.rename(p)
    return old, before


def _as_made(wd, sid, p, note):
    """(the clip as its provider made it, the mend note of the clip in place if it is this step's own mend). A clip
    mended once a second is looked at in the original kept: the frames put back break a cadence up."""
    if not note:
        return p, None
    here = _sha(p)
    kept = wd / note["replaced"] if note.get("replaced") else None
    if here == note.get("sha256"):
        return (kept, note) if kept and kept.exists() and note.get("gaps") else (p, note)
    if kept and kept.exists() and note.get("gaps"):
        from . import restore
        fixed = restore.notes(wd).get(sid) or {}
        if fixed.get("replaced_sha256") == note.get("sha256") and fixed.get("sha256") == here:
            return kept, dict(note, restored=fixed)      # the clip in place is a restore of the mend
    return p, None


def retime_clip(wd, sid, src, c, earlier=None, log=print, before=None):
    """Retime src (whose cadence c found) into the clip in place for shot sid, keep what was in place in clips/old,
    and note it in clips/mended.json. earlier: the once-a-second mend of src in place now, which the note keeps as
    superseded. before: src's motion, if measured already. -> the note, or None if the retimed clip still steps
    unevenly or could not be made (then nothing is changed)."""
    clips = wd / "clips"
    p, tmp = clips / f"{sid}.mp4", clips / f".{sid}.retime.mp4"
    try:
        made = retime(src, tmp, c["phase"])
        before = motion(src) if before is None else before
        after = motion(tmp)
        check, count = cadence(after), frames_in(tmp)
        problem = f"the retimed clip still folds to {check['fold']}" if check["found"] else \
            f"the retimed clip has {count} frames, not {made['frames']}" if count != made["frames"] else None
        if problem:
            log(f"{sid}: not retimed: {problem}")
            tmp.unlink(missing_ok=True)
            return None
    except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as e:
        log(f"{sid}: not retimed: {e}")
        tmp.unlink(missing_ok=True)
        return None
    old, was = _install(clips, sid, p, tmp)
    note = {"replaced": f"clips/old/{old.name}", "replaced_sha256": was, "sha256": _sha(p), "gaps": [],
            "frames": made["frames"],
            "retimed": {"cadence": CADENCE, "double_steps": made["double_steps"], "phase": c["phase"],
                        "source_steps": made["source_steps"], "step": made["step"],
                        "made_between": made["made_between"], "fold": c["fold"], "control": c["control"],
                        "fold_after": check.get("fold"), "speed": round(float(after.sum() / max(before.sum(), 1e-6)), 3)}}
    done = notes(wd)
    if earlier:     # retimed from the original an earlier mend was made from: the original stays the source
        kept = dict(earlier)
        kept.pop("restored", None)
        note.update(replaced=earlier["replaced"], replaced_sha256=earlier["replaced_sha256"],
                    superseded=dict(kept, kept_as=note["replaced"], kept_sha256=was))
    elif sid in done and done[sid].get("sha256") == was:   # a retime of the clip a mend put in place
        note["follows"] = done[sid]
    elif sid in done:   # a mend of an earlier clip of this shot (the clip has been retaken since)
        note["earlier_clip"] = done[sid]
    done[sid] = note
    (clips / "mended.json").write_text(json.dumps(done, indent=1) + "\n")
    r = note["retimed"]
    log(f"{sid}: retimed, {note['frames']} frames at {r['step']} of the maker's frames a step ({r['made_between']} made "
        f"between), fold {r['fold_after']}, speed {r['speed']} (the clip it replaced kept as clips/old/{old.name})")
    return note


def run(film, only=None, dry_run=False, log=print, redo=False, lone=False, frames=None) -> dict:
    """Find and mend every clip of the film with a once-a-second skip, and retime every clip that steps unevenly
    every 4 frames. Returns {shot id: note} of what it mended or retimed.

    Each clip is looked at for the cadence first, as its provider made it (a clip mended once a second before is
    looked at in the original kept), and retimed from that if it has it; only a clip without it is looked at for the
    skip. redo: mend again, from the kept original, every clip mended before whose gaps are now found elsewhere (the
    clip as mended is kept in clips/old too). lone: in a clip with no once-a-second beat, mend its lone double steps
    (steps); use it with `only`, on clips looked at, as a flash or a cut inside a clip is a double step too.
    frames: make these frames of the one clip in `only` again from their neighbours (a flicker), counted in the clip
    as it is in place; nothing else is looked for (no cadence, no skip)."""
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
        if not frames and (done.get(sid) or {}).get("retimed") and _sha(p) == done[sid].get("sha256"):
            continue        # retimed already
        c = {"found": False}
        if not frames:      # --frames makes the frames named again and looks for nothing else
            made, earlier = _as_made(wd, sid, p, done.get(sid))
            moved = motion(made)
            c = cadence(moved)
        if c["found"]:
            log(f"{sid}: every {CADENCE}th step about twice as long (made at 30 fps, handed over at 24): fold "
                f"{c['fold']}, on {CONTROL} {c['control']}; {len(c['doubles'])} double steps in {c['steps']}, at "
                f"k % {CADENCE} == {c['phase']}" + (f"; in the original, {made.relative_to(wd)}" if made != p else ""))
            if earlier and earlier.get("restored"):
                log(f"{sid}: not retimed: the clip in place is a restore of its once-a-second mend; retiming the "
                    f"original would set the restore aside. Move the restore aside and run this again, then restore")
                continue
            if dry_run:
                mended[sid] = {"gaps": [], "retimed": {"cadence": CADENCE, "phase": c["phase"], "fold": c["fold"],
                                                       "double_steps": len(c["doubles"])}}
                continue
            note = retime_clip(wd, sid, made, c, earlier if made != p else None, log=log, before=moved)
            if note:
                done = notes(wd)
                mended[sid] = note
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
        tmp = clips / f".{sid}.mend.mp4"
        try:
            written = mend(src, tmp, gaps, swap=frames)
        except ValueError:
            tmp.unlink(missing_ok=True)
            raise
        old, before = _install(clips, sid, p, tmp)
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
    ap.add_argument("--dry-run", action="store_true", help="say what it would mend or retime; change nothing")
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
