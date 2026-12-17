"""Frame-to-frame change inside the face region of the acted clips: looks for single-frame pops (a jump that is undone at once)."""
import json, subprocess, sys
import numpy as np

W, H = 960, 540
wd = sys.argv[1]
for sid in sys.argv[2:]:
    meta = json.load(open(f"{wd}/face/{sid}.json"))
    y0, y1, x0, x1 = meta["box"]
    sw, sh = meta["size"]
    # the face box in the clip's frame, a little enlarged (the camera moves it by a few per cent)
    fx0, fx1 = max(0, int((x0 / sw - 0.03) * W)), min(W, int((x1 / sw + 0.03) * W))
    fy0, fy1 = max(0, int((y0 / sh - 0.03) * H)), min(H, int((y1 / sh + 0.03) * H))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f"{wd}/clips/{sid}.mp4", "-vf", f"scale={W}:{H}:flags=area", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    face = f[:, fy0:fy1, fx0:fx1]
    d1 = np.abs(face[1:] - face[:-1]).mean((1, 2))                 # change from one frame to the next
    d2 = np.abs(face[2:] - face[:-2]).mean((1, 2))                 # change over two frames
    # a pop: frame k differs strongly from both neighbours while the neighbours agree with each other
    pop = np.minimum(d1[:-1], d1[1:]) / (d2 + 0.15)
    worst = np.argsort(pop)[::-1][:3] + 1
    rest = np.abs(f[1:] - f[:-1])
    rest[:, fy0:fy1, fx0:fx1] = 0
    print(f"{sid}: {len(f)} frames  face change/frame median {np.median(d1):.2f} p99 {np.percentile(d1, 99):.2f} max {d1.max():.2f} (frame {int(d1.argmax()) + 1})"
          f"  pop score max {pop.max():.2f} at frames {worst.tolist()}  (a pop scores well above 1.5)   outside-face change median {np.median(rest.mean((1, 2))):.2f}")
