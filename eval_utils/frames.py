"""The whole-cut audit's per-frame measures: every frame's change, motion, brightness, saturation, perceptual hash and
faces.

Catches nothing by itself: flags.py, check2.py and lineup.py read what it writes, and so can look_regression-style
questions (each frame's mean saturation and luminance are kept).

How: the cut at 960x540. For each frame, on a 160x90 copy: grey mean (lum), HSV S mean (sat), the mean absolute grey
change from the previous frame (mad), the Bhattacharyya distance of the 16x8 H-S histogram from the previous frame
(hd), the mean Farneback flow magnitude (flow), and a 63-bit DCT hash of a 32x32 copy. On the 960x540 frame: YuNet
faces (score 0.75), each at least 36 px wide, with box, score and its 128-d SFace feature.

Inputs:  the cut (mp4); the YuNet and SFace models in <CINEMA_MODELS>/opencv.
Outputs: <out-dir>/frames.npz (mad, hd, flow, lum, sat, hash) and <out-dir>/faces.json (per frame, a list of
         {b: box at 960x540, s: score, f: feature}) (default <work>/checks/audit/); progress every 1000 frames.

Run:     PYTHONPATH=. python -m eval_utils.frames out/tianmu.mp4 --out-dir work/tianmu/checks/audit

Status on Tianmu: used during the film by all three audits (513 s for the whole film). This is audit 3's version,
from the bucket's review record (experiments/tianmu_retake_review, rounds_5_7/audit3/).
Pass bar: none of its own (hints for the reviewers); see the playbook's checks.md
(.claude/skills/film-studio/checks.md) and the case file, .claude/skills/film-studio/case/13-automated-eval.md,
"Whole-film flags for the audit".
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np

from eval_utils._common import SFACE, YUNET, checks_dir, default_work, opencv_model

W, H = 960, 540


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cut")
    ap.add_argument("--out-dir", type=Path, help="where frames.npz and faces.json go (default <work>/checks/audit)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (for the default output)")
    a = ap.parse_args(argv)
    out = a.out_dir or checks_dir(a.work) / "audit"
    out.mkdir(parents=True, exist_ok=True)
    V = a.cut
    cmd = ["ffmpeg", "-loglevel", "error", "-i", V, "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=W * H * 3 * 4)
    det = cv2.FaceDetectorYN.create(str(opencv_model(YUNET)), '', (W, H), 0.75)
    rec = cv2.FaceRecognizerSF.create(str(opencv_model(SFACE)), '')
    mad, hd, flow, lum, sat, hashes, faces = [], [], [], [], [], [], []
    prev_g = prev_h = None
    i, t = 0, time.time()
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        f = np.frombuffer(b, np.uint8).reshape(H, W, 3)
        small = cv2.resize(f, (160, 90), interpolation=cv2.INTER_AREA)
        g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        h = cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256]); cv2.normalize(h, h)
        lum.append(float(g.mean())); sat.append(float(hsv[..., 1].mean()))
        if prev_g is None:
            mad.append(0.0); hd.append(0.0); flow.append(0.0)
        else:
            mad.append(float(np.abs(g.astype(np.int16) - prev_g).mean()))
            hd.append(float(cv2.compareHist(prev_h, h, cv2.HISTCMP_BHATTACHARYYA)))
            fl = cv2.calcOpticalFlowFarneback(prev_g, g, None, 0.5, 2, 9, 2, 5, 1.1, 0)
            flow.append(float(np.linalg.norm(fl, axis=2).mean()))
        prev_g, prev_h = g.astype(np.int16), h
        d = cv2.resize(g, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
        c = cv2.dct(d)[:8, :8].flatten()[1:]
        hashes.append(np.packbits(c > np.median(c)))
        _, fs = det.detect(f)
        row = []
        if fs is not None:
            for x in fs:
                if x[2] < 36:
                    continue
                feat = rec.feature(rec.alignCrop(f, x)).flatten()
                row.append(dict(b=[round(float(v), 1) for v in x[:4]], s=round(float(x[14]), 3), f=[round(float(v), 4) for v in feat]))
        faces.append(row)
        i += 1
        if i % 1000 == 0:
            print(i, f"{time.time() - t:.0f}s", flush=True)
    np.savez(out / "frames.npz", mad=mad, hd=hd, flow=flow, lum=lum, sat=sat, hash=np.array(hashes))
    json.dump(faces, open(out / "faces.json", "w"))
    print("FRAMES DONE", i, f"{time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
