"""Identity scan of a cut: how much each shot's lead looks like the reference sheets, by face embedding.

Catches: the lead's face drifting away from the sheet (another man's face, a younger face, a changed beard).

How: one pass over the cut, a frame every STEP frames (default 12, half a second at 24 fps). YuNet (score 0.8) finds the
faces, SFace embeds them, and each frame keeps the face closest to the sheets (so a crowd does not hide the lead).
Faces narrower than 70 px are skipped (too small to judge). Per shot: the median and the lowest of those closest
scores, the frame and box of the lowest (for checking by eye), and the highest. SFace's own same-person line is 0.363
(cosine); it is not a pass mark. The scan cannot see a lookalike (see lookalikes.py) and is silent on a shot whose
faces are all too small: send such a shot to an eye review.

Inputs:  the cut (an mp4; its frame size is read from the file), or one clip with --one ID (only its used span,
         from frame --clip-in, the timeline's clip_in, for --dur seconds); a shot table, either the audit's shots.json (a list of
         {"id", "frames": [first, last]}, from eval_utils.shots) or --timeline timeline.json (frames from each shot's
         start and dur); the lead's sheet(s) (--sheet, default <work>/stills/REF_libai.png, plus REF_libai_dream.png
         when the film has one); the models <CINEMA_MODELS>/opencv/{face_detection_yunet_2023mar,
         face_recognition_sface_2021dec}.onnx.
Outputs: <out.json>: {shot: {n, median, low, low_frame, low_box, high}}, or {n: 0, no_face: true} for a shot with no
         face of 70 px or more; one line per shot on stdout.

Run:     PYTHONPATH=. python -m eval_utils.idscan out/tianmu.mp4 audit/shots.json checks/idscan.json --work work/tianmu
         PYTHONPATH=. python -m eval_utils.idscan out/tianmu.mp4 - checks/idscan.json --timeline work/tianmu/timeline.json
         PYTHONPATH=. python -m eval_utils.idscan work/<film>/clips/A03.mp4 - checks/idscan_A03.json --one A03 \
             --clip-in 48 --dur 8 --sheet work/<film>/stills/REF_libai.png      # one clip as it lands, its used span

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
    """{name: path} of the lead's sheets: the paths given (named by file stem), else the studio's lead sheet
    <work>/stills/REF_libai.png and, when the film has one, its dream look REF_libai_dream.png (as Tianmu had).
    A film with other looks passes each sheet with --sheet."""
    if paths:
        return {Path(p).stem: str(p) for p in paths}
    work = Path(work or default_work())
    found = {k: str(work / v) for k, v in TIANMU_SHEETS.items() if (work / v).exists()}
    if "real" not in found:
        raise SystemExit(f"no lead sheet at {work / TIANMU_SHEETS['real']}: pass --work, or --sheet for each sheet of the lead")
    return found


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


def frame_size(path):
    """(width, height) of a video, read from the file."""
    cap = cv2.VideoCapture(str(path))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps, n = cap.get(cv2.CAP_PROP_FPS) or 24.0, int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    if not w or not h:
        raise SystemExit(f"cannot read the frame size of {path}")
    return w, h, fps, n


def one_clip(shot_id, clip_in=0, dur=None, fps=24.0, frames=None):
    """A one-shot table for a single clip: the used span from frame clip_in (frames, as the timeline counts it) for
    dur seconds (to the end when no dur)."""
    a = int(clip_in)
    b = a + round(dur * fps) - 1 if dur else (frames - 1 if frames else 10 ** 9)
    return [{"id": shot_id, "frames": [a, b]}]


def scan(cut, shots, allref, step=12, size=(W, H), unowned=True):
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
        if best and (unowned or i in owner):
            per.setdefault(owner.get(i, "?"), []).append((i, round(best[0], 3), best[1]))
    res = {}
    for sid, v in per.items():
        sc = [x[1] for x in v]
        lo = min(v, key=lambda x: x[1])
        res[sid] = dict(n=len(v), median=round(float(np.median(sc)), 3), low=lo[1], low_frame=lo[0], low_box=lo[2],
                        high=max(sc))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 epilog="One clip as it lands: idscan.py clips/A03.mp4 - out.json --one A03 "
                                        "[--clip-in 48 --dur 8] --sheet stills/REF_libai.png")
    ap.add_argument("cut", help="the cut, or one clip with --one")
    ap.add_argument("shots", help="the audit's shots.json ('-' with --timeline or --one)")
    ap.add_argument("out")
    ap.add_argument("step", nargs="?", type=int, default=12, help="look at one frame in every STEP (default 12)")
    ap.add_argument("--timeline", help="make the shot table from this timeline.json instead of shots.json")
    ap.add_argument("--sheet", action="append", help="a sheet of the lead (repeat for more; default <work>/stills/REF_libai.png, plus REF_libai_dream.png if present)")
    ap.add_argument("--work", type=Path, default=default_work(), help="where the default sheets are (stills/)")
    ap.add_argument("--size", help="the frame size, WxH (default: read from the file)")
    ap.add_argument("--one", metavar="ID", help="CUT is one clip of shot ID: score only its used span")
    ap.add_argument("--clip-in", type=int, default=0,
                    help="with --one: the frame the used span starts at (the timeline's clip_in, in frames)")
    ap.add_argument("--dur", type=float, help="with --one: the used span's length, seconds (default: to the end)")
    a = ap.parse_args(argv)
    refs = references(sheets(a.sheet, a.work))
    allref = [r for rs in refs.values() for r in rs]
    w, h, fps, nframes = frame_size(a.cut)
    size = tuple(int(v) for v in a.size.split("x")) if a.size else (w, h)
    if a.one:
        shots = one_clip(a.one, a.clip_in, a.dur, fps, nframes)
    else:
        shots = shot_table(None if a.shots == "-" else a.shots, a.timeline)
    res = scan(a.cut, shots, allref, a.step, size, unowned=not a.one)
    # a shot with no face of 70 px or more gets no score: say so, so it goes to an eye review instead of passing silently
    for sid in [s["id"] for s in shots]:
        res.setdefault(sid, {"n": 0, "no_face": True})
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    for sid in [s["id"] for s in shots]:
        r = res[sid]
        if r.get("no_face"):
            print(f"{sid:6s} no face of 70 px or more: not scored, send it to an eye review")
        else:
            print(f"{sid:6s} n={r['n']:3d} median={r['median']:.3f} low={r['low']:.3f}@{r['low_frame']} high={r['high']:.3f}")


if __name__ == "__main__":
    main()
