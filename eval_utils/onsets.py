"""Onsets: where the hits are in an effect recording or in a span of the mix, in seconds and in frames.

Catches: an effect whose hit is off its picture event after a re-cut, a retake or a mend (case/10, "Spot effects":
re-time every effect after any re-cut, retake or mend; Tianmu measured its onsets inline, with no saved script); and
the anchor of a new recording (where its hit is, for the anchor option in studio/samples.py SFX).

How: librosa's onset detection (the spectral flux of a mel spectrogram) at 22050 Hz with a 128-sample hop (5.8 ms)
finds each onset; peak is the top of the flux. Its attack t is then found on a fine loudness curve (3 ms windows,
1.5 ms apart): the background is the quiet before the onset (the 20th percentile of the 100 ms before librosa's
backtracked start, never under -80 dBFS, since an effects stem is mostly digital silence), and t is the first moment the level stands --over dB (default 10; half the rise, if the rise is
smaller) over that background, as Tianmu measured them ("10 dB over the floor"). level is the loudest point from t to
50 ms after the peak, in dBFS; an onset is kept when it is at least --over dB over the floor of the span (its
10th-percentile loudness, never under -80 dBFS). strength is the onset's flux against the strongest in the span (0-1). frame is the frame
whose start is nearest t: round(t x fps), as studio.edit counts frames (a hit a few ms before a frame's start
belongs to that frame).

Two ways to run it:
  FILE [--span START END]   every onset in the file, or in a span of it (seconds; times stay in the file's seconds,
                            rel counts from the span's start): an effect recording, or the effects stem mix/sfx.wav
                            or the mix over a stretch of the film (the mix starts with the cut, so its seconds and
                            frames are the cut's).
  --work W --sfx            each effect in W/timeline.json ("sfx": name, t, shot): the strongest onset in the effects
                            stem (W/mix/sfx.wav, or --stem) from t - 0.25 to t + 0.75 s. The mix places an effect so
                            that its anchor lands on t, so offset = hit - t shows a wrong anchor; cut_frame and
                            clip_frame (the frame number in the shot's clip, from its clip_in, as clipsheets.py
                            labels its sheets) are where the hit lands in the picture: set them against the frame of
                            the picture event (the cup touching the table) on the sheets.

Inputs:  a sound file (wav, flac, mp3: anything librosa reads); or a work folder's timeline.json and mix/sfx.wav.
Outputs: one row per onset (or per effect) on stdout; --out JSON: a list of rows. File rows: t, peak, rel, frame,
         strength, level. Effect rows: name, shot, placed (t), hit, offset_ms, offset_frames, cut_frame, clip_frame,
         strength, level (or "no onset" when nothing in the window is --over dB over its floor).

Run:     PYTHONPATH=. python -m eval_utils.onsets work/<slug>/mix/sfx.wav --span 40 50
         PYTHONPATH=. python -m eval_utils.onsets models/samples/door_heavy.wav --span 0.2 3.1 --top 3
         PYTHONPATH=. python -m eval_utils.onsets --work work/<slug> --sfx --out work/<slug>/checks/sfx_onsets.json

Status: new (round 12), written after Tianmu. Checked on synthetic hits (tests/test_eval_onsets.py): each attack found
within a few ms. Not yet run on a real effects stem.
Pass bar: none of its own; the hit sits on the picture event's frame, judged on the sheets (case/10, "Spot effects").
"""
import argparse
import json
from pathlib import Path

import numpy as np

from eval_utils._common import default_work

SR, HOP, FINE = 22050, 128, 32
SILENCE = -80.0   # dBFS: the background and the floor are never taken lower (an effects stem is mostly digital silence)


def load(path, span=None):
    """(mono samples at SR, the span's start in seconds)."""
    import librosa
    off = float(span[0]) if span else 0.0
    dur = float(span[1]) - off if span else None
    y, _ = librosa.load(str(path), sr=SR, mono=True, offset=off, duration=dur)
    return y, off


def attack(fine, start, peak, over=10.0):
    """Seconds into y of the attack: the first fine frame from just before START (samples, librosa's backtracked
    start) to PEAK (samples) whose level stands OVER dB (or half the rise, if smaller) over the 100 ms before START."""
    k0, k1 = start // FINE, max(start // FINE + 1, peak // FINE + 1)
    pre = fine[max(0, k0 - int(0.1 * SR / FINE)):k0 + 1]
    background = max(SILENCE, float(np.percentile(pre, 20)) if len(pre) else float(fine[k0]))
    lo = max(0, k0 - int(0.03 * SR / FINE))
    rise = float(fine[lo:k1 + 1].max()) - background
    target = background + min(over, rise / 2)
    above = np.where(fine[lo:k1 + 1] >= target)[0]
    k = lo + int(above[0]) if len(above) else k0
    return k * FINE / SR


def onsets(y, t0=0.0, over=10.0, fps=24):
    """Every onset of y (which starts at t0 seconds) at least OVER dB over the floor: a list of dicts."""
    import librosa
    if len(y) < 4 * HOP:
        return []
    env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP)
    rms = librosa.feature.rms(y=y, frame_length=512, hop_length=HOP)[0]
    n = min(len(env), len(rms))
    env, rms = env[:n], rms[:n]
    peaks = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=HOP, units="frames")
    peaks = peaks[peaks < n]
    if not len(peaks):
        return []
    back = librosa.onset.onset_backtrack(peaks, rms)
    db = 20 * np.log10(rms + 1e-10)
    fine = 20 * np.log10(librosa.feature.rms(y=y, frame_length=64, hop_length=FINE)[0] + 1e-10)
    floor = max(SILENCE, float(np.percentile(db, 10)))
    top = float(env.max()) or 1.0
    span50 = max(1, int(round(0.05 * SR / HOP)))
    rows = []
    for p, b in zip(peaks, back):
        level = float(db[b:b + span50 + (p - b)].max())
        if level < floor + over:
            continue
        rel = attack(fine, b * HOP, p * HOP, over)
        t = t0 + rel
        rows.append({"t": round(t, 3), "peak": round(t0 + p * HOP / SR, 3), "rel": round(rel, 3),
                     "frame": int(round(t * fps)), "strength": round(float(env[p]) / top, 2),
                     "level": round(level, 1)})
    return rows


def effect_hits(work, stem=None, over=10.0, fps=None, before=0.25, after=0.75):
    """Per effect in the timeline: the strongest onset near its placed time, and where it lands in the picture."""
    tl = json.loads((Path(work) / "timeline.json").read_text())
    fps = fps or tl.get("fps", 24)
    shots = {s["id"]: s for s in tl["shots"]}
    stem = Path(stem or Path(work) / "mix" / "sfx.wav")
    if not stem.exists():
        raise SystemExit(f"no effects stem at {stem}: run studio.mix, or pass --stem")
    out = []
    for e in tl.get("sfx", []):
        t = float(e["t"])
        y, off = load(stem, (max(0.0, t - before), t + after))
        found = onsets(y, off, over, fps)
        row = {"name": e["name"], "shot": e.get("shot"), "placed": round(t, 3)}
        if not found:
            out.append({**row, "hit": None, "note": f"no onset {over:g} dB over the floor near {t:.2f} s"})
            continue
        h = max(found, key=lambda r: r["strength"])
        s = shots.get(e.get("shot"))
        clip_frame = None
        if s:
            first_shown = int(round((s["start"] - s.get("head", 0)) * fps))   # studio.edit's f0 for the shot
            clip_frame = int(s.get("clip_in") or 0) + h["frame"] - first_shown
        out.append({**row, "hit": h["t"], "offset_ms": round((h["t"] - t) * 1000), "offset_frames": round((h["t"] - t) * fps, 1),
                    "cut_frame": h["frame"], "clip_frame": clip_frame, "strength": h["strength"], "level": h["level"]})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("file", nargs="?", help="a sound file: an effect recording, the effects stem, the mix")
    ap.add_argument("--span", nargs=2, type=float, metavar=("START", "END"), help="only this stretch, seconds")
    ap.add_argument("--sfx", action="store_true", help="each effect in <work>/timeline.json, found in the effects stem")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (with --sfx)")
    ap.add_argument("--stem", type=Path, help="with --sfx: the effects stem (default <work>/mix/sfx.wav)")
    ap.add_argument("--fps", type=float, help="frames per second for the frame numbers (default 24; the timeline's with --sfx)")
    ap.add_argument("--over", type=float, default=10.0, help="keep onsets this many dB over the floor (default 10)")
    ap.add_argument("--top", type=int, help="only the N strongest onsets (in time order)")
    ap.add_argument("--out", type=Path, help="write the rows as JSON")
    a = ap.parse_args(argv)
    if a.sfx:
        rows = effect_hits(a.work, a.stem, a.over, a.fps)
        for r in rows:
            if r["hit"] is None:
                print(f"{r['name']:16s} {r['shot'] or '':6s} placed {r['placed']:8.3f}  {r['note']}")
            else:
                print(f"{r['name']:16s} {r['shot'] or '':6s} placed {r['placed']:8.3f}  hit {r['hit']:8.3f}  "
                      f"offset {r['offset_ms']:+5d} ms ({r['offset_frames']:+.1f} frames)  cut frame {r['cut_frame']}  "
                      f"clip frame {r['clip_frame']}  level {r['level']:.1f} dBFS")
    else:
        if not a.file:
            ap.error("give a sound file, or --sfx with --work")
        y, off = load(a.file, a.span)
        rows = onsets(y, off, a.over, a.fps or 24)
        if a.top:
            rows = sorted(sorted(rows, key=lambda r: -r["strength"])[:a.top], key=lambda r: r["t"])
        for r in rows:
            print(f"{r['t']:9.3f} s  frame {r['frame']:6d}  (+{r['rel']:.3f} s in the span)  peak {r['peak']:.3f}  "
                  f"strength {r['strength']:.2f}  level {r['level']:.1f} dBFS")
        if not rows:
            print(f"no onset {a.over:g} dB over the floor")
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
