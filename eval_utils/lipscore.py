"""Lip sync: how well a clip's mouth follows its line.

Catches: a mouth that does not move with the words, moves late or early, or keeps moving in the silences. (studio.qc's
`mouth` rule only catches a closed mouth; Gemini's lip-sync judgments were unreliable.)

How: the lips' opening frame by frame (LivePortrait's 203-point landmark model, tracked from frame to frame, started
at the face position given) against the line's loudness at the same frame (band-passed 150-3500 Hz, RMS per frame at
24 fps, normalised). For the frames where the line is heard (loudness > 0.12, plus 6 frames either side): the
correlation of mouth opening with loudness at the best lag in -6..+6 frames (+ means the mouth comes late), and the
mouth's spread in the silences (loudness < 0.03, outside the line) against its spread while speaking (near 0 is a still
mouth). Scores of different takes, paced differently, are not comparable.

Inputs:  the clip; the sound (a wav, or the clip itself if it carries the line); the face position as x,y,w fractions
         of the frame; the landmark model <CINEMA_MODELS>/liveportrait/liveportrait/landmark.onnx.
Outputs: one JSON line on stdout: label, frames, tracked, line_frames, corr, lag, silence_motion, mouth_open_talk,
         mouth_open_quiet; the mouth and loudness series as <clip>.lips.npy (or --npy), for lipcurve.py.

Run:     PYTHONPATH=. python -m eval_utils.lipscore work/tianmu/clips/P08.mp4 work/tianmu/clips/P08.mp4 0.45,0.30,0.12 P08

Status on Tianmu: used during the film (round 7) to compare lip-sync routes on P07 and P08 (Omni speaking its own line
scored 0.27 on P07 and 0.41 on P08; P07 reached 0.465 in the film). A person signs off.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/09-lipsync-and-dialogue.md, "Checks" (pointed to from 13-automated-eval.md, "Bars").
"""
import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from studio import models_dir
from studio.face import Nets, ratios


def nets():
    import onnxruntime
    n = Nets.__new__(Nets)
    o = onnxruntime.SessionOptions()
    o.intra_op_num_threads = 4
    n.lmk = onnxruntime.InferenceSession(str(models_dir() / "liveportrait" / "liveportrait" / "landmark.onnx"),
                                         providers=["CPUExecutionProvider"], sess_options=o)
    return n


def frames(path):
    cap = cv2.VideoCapture(str(path))
    while True:
        ok, f = cap.read()
        if not ok:
            break
        yield cv2.cvtColor(f, cv2.COLOR_BGR2RGB)


def loudness(path, n, fps=24):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    from scipy.signal import butter, sosfiltfilt
    x = sosfiltfilt(butter(2, [150, 3500], btype="band", fs=16000, output="sos"), x)
    hop = 16000 // fps
    e = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(x) else 0 for i in range(n)])
    return e / (e.max() + 1e-9)


def main(clip, sound, at, label="", npy=None):
    at = tuple(float(v) for v in at.split(","))
    net = nets()
    lips, pts = [], None
    for k, rgb in enumerate(frames(clip)):
        try:
            pts = net.landmarks(rgb, at=at) if pts is None else net.landmarks(rgb, start=pts)
            lips.append(ratios(pts)[2])
        except ValueError:
            pts = None
            lips.append(np.nan)
    lips = np.array(lips)
    e = loudness(sound, len(lips))
    speaking = e > 0.12
    if speaking.any():
        lo, hi = np.where(speaking)[0][[0, -1]]
    else:
        lo, hi = 0, len(e) - 1
    span = np.arange(max(lo - 6, 0), min(hi + 7, len(e)))
    good = ~np.isnan(lips)
    best = (-2, 0)
    for lag in range(-6, 7):
        idx = span[(span + lag >= 0) & (span + lag < len(lips))]
        m = good[idx + lag]
        if m.sum() > 10:
            c = np.corrcoef(e[idx][m], lips[idx + lag][m])[0, 1]
            if c > best[0]:
                best = (float(c), lag)
    quiet = good & (e < 0.03)
    quiet[max(lo - 6, 0):hi + 7] = False          # the silences around the line, not its own short pauses
    talk = good & speaking
    still = float(np.nanstd(lips[quiet]) / (np.nanstd(lips[talk]) + 1e-9)) if quiet.sum() > 5 and talk.sum() > 5 else None
    out = {"label": label, "clip": str(clip), "frames": len(lips), "tracked": int(good.sum()), "line_frames": [int(lo), int(hi)],
           "corr": round(best[0], 3), "lag": best[1], "silence_motion": None if still is None else round(still, 3),
           "mouth_open_talk": round(float(np.nanmean(lips[talk])), 3) if talk.any() else None,
           "mouth_open_quiet": round(float(np.nanmean(lips[quiet])), 3) if quiet.any() else None}
    print(json.dumps(out))
    np.save(npy or Path(clip).with_suffix(".lips.npy"), np.stack([lips, e]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("clip")
    ap.add_argument("sound", help="a wav of the line timed to the clip, or the clip itself")
    ap.add_argument("at", help="the face's position: x,y,w as fractions of the frame (e.g. 0.45,0.30,0.12)")
    ap.add_argument("label", nargs="?", default="")
    ap.add_argument("--npy", help="where to save the mouth and loudness series (default <clip>.lips.npy)")
    a = ap.parse_args()
    main(a.clip, a.sound, a.at, a.label, a.npy)
