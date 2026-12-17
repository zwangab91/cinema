"""The face lineup: the largest face of every shot, cropped from the full-resolution cut with room for the headwear,
on one sheet, so a reviewer can compare the lead (identity, age, hat, hairpin, beard) across the whole film at a
glance.

Catches (by eye): identity drift across shots. In audit 1 it showed the drift "plainly across B12, C02, C04, C08,
D01, E02 and F01".

How: for each shot, the frame with the largest face (YuNet score > 0.8) in frames.py's faces.json (boxes at 960x540,
doubled for the 1920x1080 cut); a crop around it 2.5 face-widths wide, raised for the headwear, resized to 240x270 and
labelled "<shot> f<frame> <width>px"; 8 tiles a row.

Inputs:  the cut (1920x1080); faces.json (frames.py) and shots.json (shots.py) in --dir. Without --dir the folder is
         <work>/checks/audit, where <work> is --work if given, else the work folder the cut is in (a cut at
         <work>/out/<slug>.mp4), else the default work folder; it stops and says so when faces.json is not there.
Outputs: <out-dir>/face_lineup.jpg and every crop at full size in <out-dir>/faces/<shot>_f<frame>.jpg (default: the
         --dir folder); the count on stdout. With no face of score > 0.8 in any shot, it says so and writes no sheet.

Run:     PYTHONPATH=. python -m eval_utils.lineup work/<slug>/out/<slug>.mp4 --dir work/<slug>/checks/audit

Status on Tianmu: used during the film by all three audits (24 faces; 23 in audit 3). This is audit 3's version, from
the bucket's review record (experiments/tianmu_retake_review, rounds_5_7/audit3/).
Pass bar: none of its own (an eye check); the identity bars are in the playbook's checks.md
(.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" and "Identity".
"""
import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from eval_utils._common import checks_dir, default_work


def audit_dir(cut, work=None):
    """<work>/checks/audit: <work> is the one given, else the work folder the cut sits in (<work>/out/<slug>.mp4),
    else the default work folder."""
    if work is None:
        c = Path(cut).resolve()
        work = c.parent.parent if c.parent.name == "out" else default_work()
    return checks_dir(work) / "audit"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cut", help="the cut the faces were measured on, at 1920x1080")
    ap.add_argument("--dir", type=Path, help="folder with faces.json and shots.json (default <work>/checks/audit, "
                                             "<work> from --work or from a cut at <work>/out/)")
    ap.add_argument("--out-dir", type=Path, help="where the lineup and crops go (default: --dir)")
    ap.add_argument("--work", type=Path, help="the film's work folder (for the default --dir)")
    a = ap.parse_args(argv)
    D = a.dir or audit_dir(a.cut, a.work)
    for need in ("faces.json", "shots.json"):
        if not (D / need).exists():
            raise SystemExit(f"lineup: no {need} in {D}. Pass --dir <work>/checks/audit (the folder frames.py and "
                             f"shots.py wrote for this cut), or --work <work>.")
    O = a.out_dir or D
    (O / "faces").mkdir(parents=True, exist_ok=True)
    V = a.cut
    faces = json.load(open(D / "faces.json")); shots = json.load(open(D / "shots.json"))
    tiles = []
    for s in shots:
        x0, x1 = s["frames"]
        best = None
        for i in range(x0, x1 + 1):
            for x in (faces[i] if i < len(faces) else []):
                if x["s"] > 0.8 and (best is None or x["b"][2] * x["b"][3] > best[1]["b"][2] * best[1]["b"][3]):
                    best = (i, x)
        if not best: continue
        i, x = best
        img = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(i / 24), "-i", V, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
        f = np.frombuffer(img, np.uint8).reshape(1080, 1920, 3)
        bx, by, bw, bh = [v * 2 for v in x["b"]]
        cx, cy = bx + bw / 2, by + bh / 2 - 0.35 * bh
        half = max(bw, bh) * 1.25
        y0, y1 = int(max(0, cy - half * 1.15)), int(min(1080, cy + half))
        xa, xb = int(max(0, cx - half)), int(min(1920, cx + half))
        crop = cv2.resize(f[y0:y1, xa:xb], (240, 270), interpolation=cv2.INTER_AREA)
        cv2.rectangle(crop, (0, 0), (240, 22), (0, 0, 0), -1)
        cv2.putText(crop, f"{s['id']} f{i} {int(bw)}px", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
        tiles.append(crop); cv2.imwrite(str(O / "faces" / f"{s['id']}_f{i}.jpg"), f[y0:y1, xa:xb])
    if not tiles:
        print(f"0 faces: no shot has a face of score > 0.8 in {D / 'faces.json'}; no lineup written")
        return
    cols = 8
    rows = [np.hstack(tiles[k:k + cols] + [np.zeros_like(tiles[0])] * (cols - len(tiles[k:k + cols]))) for k in range(0, len(tiles), cols)]
    cv2.imwrite(str(O / "face_lineup.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(len(tiles), "faces")


if __name__ == "__main__":
    main()
