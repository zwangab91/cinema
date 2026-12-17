"""fit_recede.py SHOT x0 y0 [smin smax] — where and how small the figure of the first still stands in the second.

The figure (the part of the difference matte above its feet) is shrunk and slid over the second still until it
matches best; prints the recede tuple (x0, y0, x1, y1, scale)."""
import sys, cv2, numpy as np
S = "/tmp/claude-0/s/793216429093/scratchpad/work/tianmu/stills/"
sid, x0, y0 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
smin, smax = (float(sys.argv[4]), float(sys.argv[5])) if len(sys.argv) > 5 else (0.2, 0.8)
a = cv2.imread(S + sid + ".png"); b = cv2.imread(S + sid + "b.png")
hs, ws = a.shape[:2]
diff = np.abs(cv2.GaussianBlur(a, (0, 0), 1.5).astype(np.float32) - cv2.GaussianBlur(b, (0, 0), 1.5).astype(np.float32)).max(axis=2)
m = (diff > 34).astype(np.uint8)
m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
p0 = np.array([x0 * ws, y0 * hs])
near = np.zeros_like(m)
for i in range(1, n):
    ys, xs = np.nonzero(lab == i)
    if stats[i, cv2.CC_STAT_AREA] > 0.0006 * hs * ws and np.hypot(xs - p0[0], ys - p0[1]).min() < 0.02 * ws:
        near[lab == i] = 1
fill = near.copy(); cv2.floodFill(fill, np.zeros((hs + 2, ws + 2), np.uint8), (0, 0), 2); near[fill != 2] = 1
near[int(p0[1]) + 4:] = 0                         # not the shadow or reflection below the feet
ys, xs = np.nonzero(near)
bx0, bx1, by0, by1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
print("figure box x %.4f-%.4f y %.4f-%.4f" % (bx0 / ws, bx1 / ws, by0 / hs, by1 / hs))
ga = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY).astype(np.float32); gb = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(np.float32)
T, M = ga[by0:by1, bx0:bx1], near[by0:by1, bx0:bx1].astype(np.float32)
best = None
for s in np.arange(smin, smax + 1e-9, 0.004):
    tw, th = max(8, int(round(T.shape[1] * s))), max(8, int(round(T.shape[0] * s)))
    t = cv2.resize(T, (tw, th), interpolation=cv2.INTER_AREA); k = (cv2.resize(M, (tw, th), interpolation=cv2.INTER_AREA) > 0.5).astype(np.float32)
    if k.sum() < 50:
        continue
    r = cv2.matchTemplate(gb, t, cv2.TM_SQDIFF, mask=k) / k.sum()
    # only landings on the way to the vanishing area: above the feet line, not far to the side
    _, _, loc, _ = cv2.minMaxLoc(r)
    v = float(r[loc[1], loc[0]])
    if best is None or v < best[0]:
        best = (v, s, loc, tw, th)
v, s, loc, tw, th = best
# the feet point p0 inside the box, carried along
fx, fy = loc[0] + (p0[0] - bx0) * tw / T.shape[1], loc[1] + (p0[1] - by0) * th / T.shape[0]
print("best match rms %.1f at scale %.3f" % (v ** 0.5, s))
print("recede=(%.4f, %.4f, %.4f, %.4f, %.3f)" % (x0, y0, fx / ws, fy / hs, s))
