"""Lip sync, the whole lag curve: correlation of mouth opening with loudness at every lag from -15 to +15 frames.

Catches: a lip-sync score that looks low or high only because lipscore.py's -6..+6 window stops at its edge; shows
where the peak really is (a mouth that is a quarter second late, say).

Inputs:  a clip's saved mouth series (the <clip>.lips.npy lipscore.py writes) and any sound timed to the clip.
Outputs: one JSON line on stdout: label, line_frames, best_lag, best, at_-6, at_-3, at_0, curve {lag: corr}.

Run:     PYTHONPATH=. python -m eval_utils.lipcurve work/tianmu/clips/P08.lips.npy work/tianmu/voice/parts/libai_intro.wav P08

Status on Tianmu: used during the film (round 7), beside lipscore.py, on P07 and P08. A person signs off.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/09-lipsync-and-dialogue.md, "Checks".
"""
import argparse
import json

import numpy as np

from eval_utils.lipscore import loudness


def curve(lips_npy, sound, label=""):
    lips = np.load(lips_npy)[0]
    e = loudness(sound, len(lips))
    sp = e > 0.12
    lo, hi = np.where(sp)[0][[0, -1]]
    span = np.arange(max(lo - 6, 0), min(hi + 7, len(e)))
    good = ~np.isnan(lips)
    out = {}
    for lag in range(-15, 16):
        idx = span[(span + lag >= 0) & (span + lag < len(lips))]
        m = good[idx + lag]
        out[lag] = round(float(np.corrcoef(e[idx][m], lips[idx + lag][m])[0, 1]), 3)
    best = max(out, key=out.get)
    print(json.dumps({"label": label, "line_frames": [int(lo), int(hi)], "best_lag": best, "best": out[best],
                      "at_-6": out[-6], "at_-3": out[-3], "at_0": out[0], "curve": out}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("lips_npy")
    ap.add_argument("sound")
    ap.add_argument("label", nargs="?", default="")
    a = ap.parse_args()
    curve(a.lips_npy, a.sound, a.label)
