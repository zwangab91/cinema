"""Frozen clips: how much each clip moves after its first second.

Catches: a clip that barely moves (Omni sometimes returns the key frame almost still). A frozen clip changes little
between 1 s and its end.

Inputs:  the work folder's clips/<ID>.mp4 and timeline.json (the used span: from the shot's clip_in, a whole number of
         frames, 0 when absent; head + dur + tail long).
Outputs: one line per clip on stdout; <work>/checks/motion.json (or --out), merged with what is already there:
         {ID: {used, late_change, late_area, per_second}} (and clip_in, for a shot that has one).
         late_change = mean |frame[end] - frame[1 s]| (grey 480x270, 5x5 blur); late_area = share of pixels that
         change by more than 12 levels between 1 s and the end; per_second = the change over each second. Times
         count from the start of the used span.

Run:     PYTHONPATH=. python -m eval_utils.motion_check --work work/tianmu P04 B02 A02

Status on Tianmu: used during the film (the round 2 clip gate). A hint only: no floor was recorded, values were judged
by eye. Fine clips scored low (P04 5.67, B02 4.30, A02 6.06) and a camera move inflates it (D08).
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Frozen clip").
"""
import argparse
import glob
import json
import os
from pathlib import Path

import cv2
import numpy as np

from eval_utils._common import checks_dir, default_work


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ids", nargs="*", help="shot ids (default: every clips/*.mp4)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--out", type=Path, help="output JSON (default <work>/checks/motion.json)")
    a = ap.parse_args(argv)
    W = a.work
    tl = {s["id"]: s for s in json.load(open(f"{W}/timeline.json"))["shots"]}
    out_p = a.out or checks_dir(W) / "motion.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out = json.load(open(out_p)) if os.path.exists(out_p) else {}
    ids = a.ids or sorted(os.path.basename(p)[:-4] for p in glob.glob(f"{W}/clips/*.mp4"))
    for i in ids:
        s = tl[i]
        used = s.get("head", 0) + s["dur"] + s.get("tail", 0)
        first = int(s.get("clip_in") or 0)  # the cut starts the clip this many frames in (studio.edit)
        cap = cv2.VideoCapture(f"{W}/clips/{i}.mp4")
        fps = cap.get(cv2.CAP_PROP_FPS) or 24
        for _ in range(first):  # frames before clip_in are never shown
            cap.grab()
        fr = []
        while True:
            ok, f = cap.read()
            if not ok or len(fr) >= int(used * fps):
                break
            fr.append(cv2.GaussianBlur(cv2.cvtColor(cv2.resize(f, (480, 270)), cv2.COLOR_BGR2GRAY), (5, 5), 0).astype(np.float32))
        one = int(fps)
        late = float(np.abs(fr[-1] - fr[one]).mean())
        # the share of the picture that changes by more than 12 levels between 1 s and the end
        area = float((np.abs(fr[-1] - fr[one]) > 12).mean())
        steps = [float(np.abs(fr[k] - fr[k - one]).mean()) for k in range(2 * one, len(fr), one)]
        out[i] = {"used": used, "late_change": round(late, 2), "late_area": round(area, 3),
                  "per_second": [round(x, 2) for x in steps]}
        if first:
            out[i]["clip_in"] = first
        print(f"{i}: change 1s->end {late:5.2f}  area {area:5.1%}  per-second {[round(x, 1) for x in steps]}"
              + (f"  (from frame {first})" if first else ""))
    json.dump(out, open(out_p, "w"), indent=1)


if __name__ == "__main__":
    main()
