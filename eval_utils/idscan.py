"""Identity scan of a cut: how much each shot's lead looks like the reference sheets, by face embedding.

Catches: the lead's face drifting away from the sheet (another man's face, a younger face, a changed beard).

How: one pass over the cut, a frame every STEP frames (default 12, half a second at 24 fps). YuNet (score 0.8) finds the
faces, SFace embeds them, and each frame keeps the face closest to the sheets (so a crowd does not hide the lead).
Faces narrower than 70 px are skipped (too small to judge). Per shot: the median and the lowest of those closest
scores, the frame and box of the lowest (for checking by eye), and the highest. SFace's own same-person line is 0.363
(cosine); it is not a pass mark. The scan cannot see a lookalike (see lookalikes.py) and is silent on a shot whose
faces are all too small: send such a shot to an eye review.

Inputs:  the cut (an mp4 of --size, default 1920x1080); a shot table, either the audit's shots.json (a list of
         {"id", "frames": [first, last]}, from eval_utils.shots) or --timeline timeline.json (frames from each shot's
         start and dur); the lead's sheet(s) (--sheet, default <work>/stills/REF_libai.png and REF_libai_dream.png,
         Tianmu's two sheets); the models <CINEMA_MODELS>/opencv/{face_detection_yunet_2023mar,
         face_recognition_sface_2021dec}.onnx.
Outputs: <out.json>: {shot: {n, median, low, low_frame, low_box, high}}; one line per shot on stdout.

Run:     PYTHONPATH=. python -m eval_utils.idscan out/tianmu.mp4 audit/shots.json checks/idscan.json --work work/tianmu
         PYTHONPATH=. python -m eval_utils.idscan out/tianmu.mp4 - checks/idscan.json --timeline work/tianmu/timeline.json

Status on Tianmu: written in round 7 (after the owner's identity notes) and run on the round 6 cut: good P08 0.89,
P03 0.81; low E01 0.47, D01 0.59. Its bars were proposed after the film.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (rows "Lead identity" and "Faces under 70 px").
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

from eval_utils._common import SFACE, YUNET, default_work, opencv_model

W, H = 1920, 1080
# Tianmu's setting: the lead's two sheets (his waking look and his dream look), in the work folder's stills.
TIANMU_SHEETS = {"real": "stills/REF_libai.png", "dream": "stills/REF_libai_dream.png"}
_NETS = {}


def nets():
    """YuNet and SFace, made once (as the original script made them at import)."""
    if not _NETS:
        _NETS["det"] = cv2.FaceDetectorYN.create(str(opencv_model(YUNET)), "", (320, 320), 0.8, 0.3, 5000)
        _NETS["rec"] = cv2.FaceRecognizerSF.create(str(opencv_model(SFACE)), "")
    return _NETS["det"], _NETS["rec"]


def faces(img):
    DET, _ = nets()
    DET.setInputSize((img.shape[1], img.shape[0]))
    _, f = DET.detect(img)
    return [] if f is None else list(f)


def feat(img, f):
    _, REC = nets()
    return REC.feature(REC.alignCrop(img, f)).ravel()


def cos(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def sheets(paths=None, work=None):
    """{name: path} of the lead's sheets: the paths given (named by file stem), else Tianmu's two in <work>/stills."""
    if paths:
        return {Path(p).stem: str(p) for p in paths}
    work = Path(work or default_work())
    return {k: str(work / v) for k, v in TIANMU_SHEETS.items()}


def references(sheet_paths, quiet=False):
    """{sheet name: [face features]} for every face found on each sheet."""
    refs = {}
    for k, p in sheet_paths.items():
        im = cv2.imread(p)
        if im is None:
            raise SystemExit(f"cannot read the sheet {p}")
        fs = faces(im)
        refs[k] = [feat(im, f) for f in fs]
        if not quiet:
            print(k, len(fs), "faces on the sheet", file=sys.stderr)
    return refs


def shot_table(shots_json=None, timeline=None, fps=24):
    """The audit's shots.json, or one made from timeline.json (frames from start and dur)."""
    if timeline:
        tl = json.loads(Path(timeline).read_text())
        return [{"id": s["id"], "frames": [round(s["start"] * fps), round((s["start"] + s["dur"]) * fps) - 1]}
                for s in tl["shots"]]
    return json.load(open(shots_json))


def scan(cut, shots, allref, step=12, size=(W, H)):
    w, h = size
    owner = {}
    for s in shots:
        for i in range(s["frames"][0], s["frames"][1] + 1):
            owner[i] = s["id"]
    proc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", cut, "-vf", f"select=not(mod(n\\,{step}))", "-vsync", "0",
                             "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    per = {}
    n = 0
    while True:
        buf = proc.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        i = n * step
        n += 1
        img = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
        best = None
        for f in faces(img):
            if f[2] < 70:  # too small to judge
                continue
            e = feat(img, f)
            sc = max(cos(e, r) for r in allref)
            if best is None or sc > best[0]:
                best = (sc, [int(v) for v in f[:4]])
        if best:
            per.setdefault(owner.get(i, "?"), []).append((i, round(best[0], 3), best[1]))
    res = {}
    for sid, v in per.items():
        sc = [x[1] for x in v]
        lo = min(v, key=lambda x: x[1])
        res[sid] = dict(n=len(v), median=round(float(np.median(sc)), 3), low=lo[1], low_frame=lo[0], low_box=lo[2],
                        high=max(sc))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cut")
    ap.add_argument("shots", help="the audit's shots.json ('-' with --timeline)")
    ap.add_argument("out")
    ap.add_argument("step", nargs="?", type=int, default=12, help="look at one frame in every STEP (default 12)")
    ap.add_argument("--timeline", help="make the shot table from this timeline.json instead of shots.json")
    ap.add_argument("--sheet", action="append", help="a sheet of the lead (repeat for more; default Tianmu's two)")
    ap.add_argument("--work", type=Path, default=default_work(), help="where the default sheets are (stills/)")
    ap.add_argument("--size", default=f"{W}x{H}", help="the cut's frame size (default 1920x1080)")
    a = ap.parse_args(argv)
    refs = references(sheets(a.sheet, a.work))
    allref = [r for rs in refs.values() for r in rs]
    shots = shot_table(None if a.shots == "-" else a.shots, a.timeline)
    res = scan(a.cut, shots, allref, a.step, tuple(int(v) for v in a.size.split("x")))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    for sid in [s["id"] for s in shots]:
        if sid in res:
            r = res[sid]
            print(f"{sid:6s} n={r['n']:3d} median={r['median']:.3f} low={r['low']:.3f}@{r['low_frame']} high={r['high']:.3f}")


if __name__ == "__main__":
    main()
