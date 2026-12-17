"""Softness: how much of its key frame's fine detail each clip keeps.

Catches: a clip that came back soft (Seedance 2.5 clips kept about half of what Omni clips kept).

How: frames 12 and 48 of the clip's used span and the key frame, all at 1920x1080 (the key frame resized with
INTER_AREA); the score is the mean of the two ratios of mean |Laplacian| (grey) of the frame against the key frame. The
used span starts at the shot's clip_in in timeline.json (a whole number of frames; 0 when absent or with no
timeline), so the frames read are clip_in + 12 and clip_in + 48, kept inside the span (head + dur + tail) for a shot
shorter than 2 s. The ratio compares the whole frame: depth of field, motion blur, rain or mist, a push-in or a
subject turning away lower it too, so look at the same crop of the subject in both before paying for a restore.

Inputs:  the work folder's clips/<ID>.mp4 and stills/<ID>.png (the key frame); timeline.json (each shot's clip_in and
         used span, when it is there); journal/accepted.json (only to print each clip's route).
Outputs: one row per clip on stdout: id, ratio, route; <work>/checks/detail_scan.json (or --out): [[id, ratio, route]].

Run:     PYTHONPATH=. python -m eval_utils.detail_scan --work work/tianmu A07 C04

Status on Tianmu: used during the film (round 7): Seedance 2.5 clips 0.49-0.90, the 13 under 0.8 were restored with
Topaz; Omni clips 0.59-1.07, the 11 under 0.8 were left and drew no note.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Softness").
"""
import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from eval_utils._common import checks_dir, default_work


def lap(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return float(np.abs(cv2.Laplacian(g, cv2.CV_32F)).mean())


def frame(clip, n):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-vf", f"select=eq(n\\,{n}),scale=1920:1080",
                          "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1080, 1920, 3) if len(raw) == 1920 * 1080 * 3 else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ids", nargs="*", help="shot ids (default: every clips/*.mp4)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--out", type=Path, help="output JSON (default <work>/checks/detail_scan.json)")
    a = ap.parse_args(argv)
    W = a.work
    acc_p = W / "journal/accepted.json"
    acc = json.loads(acc_p.read_text()) if acc_p.exists() else {}

    def route(sid):
        r = acc.get(f"video:{sid}") or {}
        return (r.get("requested_route") or r.get("route") or "?") if isinstance(r, dict) else "?"

    tl_p = W / "timeline.json"
    tl_all = json.loads(tl_p.read_text()) if tl_p.exists() else {"shots": []}
    tl, fps = {s["id"]: s for s in tl_all["shots"]}, tl_all.get("fps", 24)

    def picks(sid):
        """Frames 12 and 48 of the shot's used span, as frame numbers in its clip (from clip_in, inside the span)."""
        s = tl.get(sid)
        if not s:
            return 12, 48
        first = int(s.get("clip_in") or 0)
        last = first + int(round((s.get("head", 0) + s["dur"] + s.get("tail", 0)) * fps)) - 1
        return tuple(min(first + n, last) for n in (12, 48))

    ids = a.ids or sorted(p.stem for p in (W / "clips").glob("*.mp4"))
    rows = []
    for sid in ids:
        key = W / "stills" / f"{sid}.png"
        if not key.exists():
            continue
        k = cv2.resize(cv2.imread(str(key)), (1920, 1080), interpolation=cv2.INTER_AREA)
        r = [lap(f) / lap(k) for f in (frame(W / "clips" / f"{sid}.mp4", n) for n in picks(sid)) if f is not None]
        if r:
            rows.append((sid, round(float(np.mean(r)), 3), route(sid)))
            print(f"{sid:6s} {rows[-1][1]:.3f}  {rows[-1][2]}", flush=True)
    out = a.out or checks_dir(W) / "detail_scan.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(rows, open(out, "w"), indent=1)


if __name__ == "__main__":
    main()
