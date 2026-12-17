"""Measure what the rendered face does in every frame: how far lips and eyes are open, against the voice."""
import sys, json
import cv2, numpy as np
from studio import load_film, work_dir
from studio import face as fc
sid = sys.argv[1]
film = load_film("films/tianmu")
wd = work_dir(film.SLUG)
spec = next(s for s in film.all_shots() if s["id"] == sid)
times, fps = fc.clip_times(film, wd)
total, head, lines = times[sid]
meta = json.loads((wd / "face" / f"{sid}.json").read_text())
fr = np.load(wd / "face" / f"{sid}.npy", mmap_mode="r")
y0, y1, x0, x1 = meta["box"]
nets = fc.Nets()
ws, hs = meta["size"]
pts = nets.landmarks(cv2.cvtColor(cv2.imread(str(wd / "stills" / f"{sid}.png")), cv2.COLOR_BGR2RGB), spec["face"]["at"]) - (x0, y0)
rows = []
for i in range(len(fr)):
    rgb = cv2.cvtColor(np.ascontiguousarray(fr[i]), cv2.COLOR_BGR2RGB)
    pts = nets.landmarks(rgb, rounds=2, start=pts)          # follow the face from frame to frame
    le, re, lp = fc.ratios(pts)
    rows.append((le, re, lp, float(pts[:, 0].mean()), float(pts[:, 1].mean())))
r = np.array(rows)
np.save(wd / "face" / f"{sid}_track.npy", r)
env = np.zeros(len(fr))
for p, t0 in lines:
    q, _ = fc.envelope(p, fps)
    for i in range(len(fr)):
        j = int(round((i / fps - t0) * fps * 4))
        if 0 <= j < len(q):
            env[i] = q[j]
print("voice lines start at", [round(t0, 2) for _, t0 in lines])
bar = lambda v, hi, n=24: "#" * int(round(min(1, max(0, v / hi)) * n))
for i in range(0, len(fr), int(sys.argv[2]) if len(sys.argv) > 2 else 2):
    print(f"{i:4d} {i / fps:5.2f}s  eyes {r[i, 0]:.2f}  lips {r[i, 2]:.2f} {bar(r[i, 2], 0.4):<24}| voice {bar(env[i], 1.0, 16):<16}| x {r[i, 3]:6.1f} y {r[i, 4]:6.1f}")
