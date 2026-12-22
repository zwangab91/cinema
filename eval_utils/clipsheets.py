"""Contact sheets of every frame of a clip's used part (plus its spare second), for a reviewer to look at.

Catches nothing by itself: it makes "every frame" reviewing possible. An eye reviewer reads the sheets for faults the
measures miss (morphs, extra limbs, a face that changes, a cut a few frames long).

How: the clip's used span + 1 s, at 240x135, 8 x 6 = 48 frames a sheet. The used span starts at the shot's clip_in
(timeline.json, a whole number of frames; 0 when absent) and lasts head + dur + tail; the clip_in frames before it are
never shown in the cut and are not drawn. Each frame is labelled with its frame number in the clip and its time in the
clip (at --fps, default 24); frames past the end of the cut's use are marked "spare" in red.

Inputs:  the work folder's clips/<ID>.mp4 and timeline.json (clip_in; used = head + dur + tail).
Outputs: <out-dir>/<ID>_NN.jpg (default <work>/checks/clips/); a JSON list on stdout: id, frames, used_frames, sheets
         (and clip_in, for a shot that has one). Old sheets of the same clip in that folder are removed first.

Run:     PYTHONPATH=. python -m eval_utils.clipsheets --work work/tianmu B08 F01

Status on Tianmu: used during the film: the eye reviewers' input in the retake rounds (their verdict per clip,
use | trim | retake, was the only binding clip check).
Pass bar: none of its own; the eye review's is in the playbook's checks.md (.claude/skills/film-studio/checks.md);
Tianmu's numbers are in the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Binding
clip verdict").
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from eval_utils._common import checks_dir, default_work

TW, TH, COLS, ROWS = 240, 135, 8, 6


def frames(clip, seconds, first=0):
    """Frames of the clip from frame FIRST (its clip_in) for SECONDS, at TWxTH."""
    vf = f"scale={TW}:{TH}" if not first else f"trim=start_frame={first},setpts=PTS-STARTPTS,scale={TW}:{TH}"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-t", f"{seconds:.3f}", "-vf", vf,
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, TH, TW, 3)


def sheets(W, OUT, sid, fps=24):
    tl = {s["id"]: s for s in json.loads((W / "timeline.json").read_text())["shots"]}[sid]
    used = tl.get("head", 0) + tl["dur"] + tl.get("tail", 0)
    first = int(tl.get("clip_in") or 0)  # the cut starts the clip this many frames in (studio.edit)
    f = frames(W / "clips" / f"{sid}.mp4", used + 1.0, first)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob(f"{sid}_*.jpg"):
        old.unlink()
    per = COLS * ROWS
    names = []
    for n, start in enumerate(range(0, len(f), per)):
        sheet = Image.new("RGB", (COLS * TW, ROWS * TH), "black")
        d = ImageDraw.Draw(sheet)
        for k, fr in enumerate(f[start:start + per]):
            i = first + start + k  # the frame number in the clip
            x, y = (k % COLS) * TW, (k // COLS) * TH
            sheet.paste(Image.fromarray(fr), (x, y))
            spare = i - first >= round(used * fps)
            d.rectangle([x, y, x + 92, y + 13], fill="red" if spare else "black")
            d.text((x + 2, y + 1), f"{i} {i / fps:.2f}s" + (" spare" if spare else ""), fill="white")
        p = OUT / f"{sid}_{n:02d}.jpg"
        sheet.save(p, quality=80)
        names.append(p.name)
    row = {"id": sid, "frames": len(f), "used_frames": round(used * fps), "sheets": names}
    if first:
        row["clip_in"] = first
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--out-dir", type=Path, help="where the sheets go (default <work>/checks/clips)")
    ap.add_argument("--fps", type=int, default=24)
    a = ap.parse_args()
    out_dir = a.out_dir or checks_dir(a.work) / "clips"
    print(json.dumps([sheets(a.work, out_dir, s, a.fps) for s in a.ids]))
