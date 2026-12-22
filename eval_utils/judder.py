"""The once-a-second dropped frame: frame-to-frame change that spikes every ~24 frames.

Catches: a provider's 25 -> 24 fps conversion that drops one frame in 25, so the motion jumps two frames' worth once a
second (seen in Omni's and Seedance's own files). studio/mend.py puts the frames back; mend_verify.py checks the mend.
A clip made at 30 fps and handed over at 24 (every 4th step long) also scores a beat here at period 24; it is not one:
studio.mend.cadence finds it and studio.mend retimes it.

How: grey 192x108 frames; each frame's mean absolute change against the 9-frame local mean of changes; a spike is a
ratio over 1.45. It searches periods 23-26 and every phase for the beat with the most spikes.

Inputs:  clip files.
Outputs: one line per clip on stdout: frames, spikes, best beat (hits/beats at period and phase), the median ratio on
         that beat. A beat hit in most seconds means the clip has the drop.

Run:     PYTHONPATH=. python -m eval_utils.judder work/tianmu/clips/P03.mp4 work/tianmu/clips/A04.mp4

Status on Tianmu: used during the film (round 5): it found the drop in 14 clips after a reviewer saw it by eye.
The owner never flagged stutter; this caught it first.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Dropped frames, after the mend").
"""
import argparse
import subprocess

import numpy as np

W, H = 192, 108


def diffs(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    return np.abs(np.diff(f, axis=0)).mean((1, 2))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("clips", nargs="+")
    a = ap.parse_args(argv)
    for p in a.clips:
        d = diffs(p)
        if len(d) < 60: continue
        base = np.convolve(d, np.ones(9) / 9, mode="same")
        r = d / np.maximum(base, 1e-3)
        spikes = np.where(r > 1.45)[0]
        best = (0, 0, 0)
        for period in (23, 24, 25, 26):
            for ph in range(period):
                on = np.arange(ph, len(d), period)
                hits = (r[on] > 1.45).sum()
                if hits > best[0]: best = (hits, period, ph)
        n_beats = len(d) // best[1] if best[1] else 0
        print(f"{p.split('/')[-1]:12s} frames {len(d)+1:4d}  spikes {len(spikes):3d}  best beat: {best[0]}/{n_beats} at period {best[1]} phase {best[2]}  med ratio on beat {np.median(r[np.arange(best[2], len(d), best[1])]):.2f}")


if __name__ == "__main__":
    main()
