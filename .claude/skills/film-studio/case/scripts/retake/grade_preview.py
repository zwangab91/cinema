"""Before | after | anchor, one row per graded shot: the CDL from production.json applied to the middle frame the cut shows."""
import json, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, ".")
from grade_match import apply, GROUPS
W = "/dev/shm/rt/work/tianmu"
prod = json.load(open(f"{W}/production.json")); g = prod["grade"]
tl = json.load(open(f"{W}/timeline.json"))
shots = {s["id"]: s for s in (tl["shots"] if isinstance(tl, dict) else tl)}
def frame(sid):
    s = shots.get(sid, {}); t = float(s.get("clip_in", 0) or 0) + float(s.get("dur", s.get("seconds", 6))) / 2
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", f"{W}/clips/{sid}.mp4", "-frames:v", "1",
                          "-vf", "scale=384:216", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(216, 384, 3).astype(np.float32) / 255
anchor = {}
for movers, anchors in GROUPS:
    for m in movers: anchor[m] = [a for a in anchors if a != m][:1] or anchors[:1]
ids = [s for s in g if s in anchor]
rows = []
for sid in ids:
    f = frame(sid); a = anchor[sid][0]
    fa = apply(frame(a), g[a]) if a in g else frame(a)
    tiles = [f, apply(f, g[sid]), fa]
    im = Image.fromarray((np.concatenate(tiles, 1) * 255).astype(np.uint8))
    ImageDraw.Draw(im).text((4, 4), f"{sid} before | after | {a} (as graded)", fill=(255, 255, 0))
    rows.append(im)
out = Image.new("RGB", (384 * 3, 216 * len(rows)))
for i, r in enumerate(rows): out.paste(r, (0, 216 * i))
half = (len(rows) + 1) // 2
out.crop((0, 0, 384 * 3, 216 * half)).save("/dev/shm/rt/fs/r6_checks/sheets/grade_a.jpg", quality=86)
out.crop((0, 216 * half, 384 * 3, 216 * len(rows))).save("/dev/shm/rt/fs/r6_checks/sheets/grade_b.jpg", quality=86)
print(ids)
