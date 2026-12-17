"""The whole-cut audit's second pass: "only the camera moves" (a still picture being panned) and looser repeats
across cuts. DROPPED on Tianmu as not discriminative; kept here for the record.

Catches (meant to): (a) a shot where nothing moves but the camera (2.5D fake motion): after removing a global affine
move between frame i and i+4 (ECC), how much of the picture still changes; near zero for long stretches is a panned
still. (b) a shot whose opening repeats the shot before, by correlation of small grey frames.

Why dropped: "not discriminative (P07 not flagged)"; the D09 -> E01 replay was not caught. studio/qc.py's `held` and
`replay` rules now do both jobs. It also needs about 1 GB of RAM for a 12-minute cut. Use studio.qc instead.

How: grey 160x90 frames; raw = mean |a - b| (8-px border cut) and res = the same after ECC affine alignment (30
iterations, eps 1e-4); per shot the medians and their ratio. Repeats: z-normalised 64x36 frames; the best correlation
of each of the shot's first 72 frames with every frame of the shot before.

Inputs:  the cut; shots.json (shots.py; default <work>/checks/audit/shots.json).
Outputs: <out-dir>/check2.npz (res, raw) and check2.json {panned_still: [...], repeats: [...]} (default
         <work>/checks/audit/).

Run:     PYTHONPATH=. python -m eval_utils.check2 out/tianmu.mp4 --out-dir work/tianmu/checks/audit

Status on Tianmu: run in the audits, then dropped as not discriminative (13-automated-eval.md: "Drop check2"). This is
audit 3's version, from the bucket's review record (experiments/tianmu_retake_review, rounds_5_7/audit3/).
Pass bar: none; see the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Whole-film flags for the
audit".
"""
import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from eval_utils._common import checks_dir, default_work


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cut")
    ap.add_argument("--shots", type=Path, help="shots.json (default <out-dir>/shots.json)")
    ap.add_argument("--out-dir", type=Path, help="output folder (default <work>/checks/audit)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (for the default folder)")
    a = ap.parse_args(argv)
    D = a.out_dir or checks_dir(a.work) / "audit"
    D.mkdir(parents=True, exist_ok=True)
    V = a.cut; W, H = 160, 90
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", V, "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    fr = []
    while True:
        b = p.stdout.read(W * H)
        if len(b) < W * H: break
        fr.append(np.frombuffer(b, np.uint8).reshape(H, W).astype(np.float32))
    fr = np.stack(fr); N = len(fr)
    res = np.zeros(N); raw = np.zeros(N)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 1e-4)
    for i in range(N - 4):
        x, y = fr[i], fr[i + 4]
        raw[i] = np.abs(x - y)[8:-8, 8:-8].mean()
        w = np.eye(2, 3, dtype=np.float32)
        try:
            _, w = cv2.findTransformECC(x, y, w, cv2.MOTION_AFFINE, crit, None, 3)
            bw = cv2.warpAffine(y, w, (W, H), flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP)
            res[i] = np.abs(x - bw)[8:-8, 8:-8].mean()
        except cv2.error:
            res[i] = raw[i]
    shots = json.load(open(a.shots or D / "shots.json"))
    out = {"panned_still": [], "repeats": []}
    for s in shots:
        x0, x1 = s["frames"]; r = res[x0:x1 - 4]; w = raw[x0:x1 - 4]
        if len(r) < 24: continue
        out["panned_still"].append(dict(shot=s["id"], residual_median=round(float(np.median(r)), 3), raw_median=round(float(np.median(w)), 3),
                                        share_of_change_left_after_camera=round(float(np.median(r) / (np.median(w) + 1e-6)), 2)))
    small = np.stack([cv2.resize(f, (64, 36), interpolation=cv2.INTER_AREA).flatten() for f in fr])
    small = (small - small.mean(1, keepdims=True)) / (small.std(1, keepdims=True) + 1e-6)
    for prev, s in zip(shots, shots[1:]):
        x0, x1 = s["frames"][0], min(s["frames"][0] + 72, s["frames"][1])
        pa, pb = prev["frames"][0], prev["frames"][1]
        C = small[x0:x1] @ small[pa:pb + 1].T / small.shape[1]
        if C.size == 0: continue   # a shot past the end of the cut
        best = C.max(1); k = int(np.argmax(best))
        out["repeats"].append(dict(shot=s["id"], prev=prev["id"], max_corr=round(float(best.max()), 3), at_frame=x0 + k,
                                   matches_prev_frame=pa + int(np.argmax(C[k])), frames_above_0_9=int((best > 0.9).sum())))
    np.savez(D / "check2.npz", res=res, raw=raw)
    json.dump(out, open(D / "check2.json", "w"), indent=1)
    print("CHECK2 DONE")


if __name__ == "__main__":
    main()
