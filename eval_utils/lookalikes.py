"""Lookalikes: does anyone other than the lead have the lead's face?

Catches: a second person given the lead's face (Tianmu's P07: the default "same man as the reference" line, sent on a
shot where Li Bai was a blurred back, gave his face to the friend facing the camera [O127]); doubles of the lead in a
crowd (D08). idscan.py and idstill.py cannot see this: they keep only the face closest to the sheet, so a lookalike
scores high there.

How: the same YuNet (score 0.8) and SFace models as idscan.py. In each frame every face is scored against every face
on the lead's sheet(s) (the best cosine). The best-scoring face in a frame is taken to be the lead's; every other face
is a non-lead face. For a shot where the lead's face is not in the frame (seen from behind, or not in the shot), pass
--lead-absent <id>: then every face counts as non-lead. Per shot it reports the highest non-lead score, its frame and
box, the lead's score, and how many faces in one frame reached the line. A shot is flagged when a non-lead face
reaches --line (default 0.36, SFace's own same-person line, 0.363, rounded down) or when two faces in one frame reach
it. A flag goes to an eye review against the sheet; it is not a verdict.

Inputs:  stills or videos given as files (the shot id is the file name's leading letters and digits: D04_now.jpg ->
         D04), and/or --clips <ID> (the work folder's clips/<ID>.mp4 over the span the cut shows: from clip_in,
         head + dur + tail), and/or --cut with --shots or --timeline (each shot's frames in the cut); the lead's
         sheet(s) (--sheet, repeat for each look; default <work>/stills/REF_libai.png, and REF_libai_dream.png when
         it is there; it stops when there is no lead sheet). Stills and video frames are scaled to 1920x1080
         (as idstill.py and idscan.py). Faces narrower than --min-face are skipped (default 0 for stills, as
         idstill.py; 70 for video, as idscan.py).
Outputs: one line per file, clip or cut shot on stdout; with --out, JSON {name: {shot, frames, faces, lead,
         lead_absent, other, other_frame, other_box, two_over_line, flag}} (name: the file name, with its folder if two
         files share a name; "clip <ID>" or "cut <ID>"; other_frame is the frame number in that file, clip or cut;
         boxes are x, y, w, h at 1920x1080).

Run:     PYTHONPATH=. python -m eval_utils.lookalikes --work work/tianmu work/tianmu/stills/P07.png --lead-absent P07
         PYTHONPATH=. python -m eval_utils.lookalikes --work work/tianmu --clips F01,D09 --out checks/lookalikes.json

Status on Tianmu: written after the film (the case file's "Bars" row "Lookalikes" had no script). Checked on Tianmu's
frames against the retake's two sheets: it flags every lookalike found by eye: P07's friend with Li Bai's face [O127]
0.61 (the round 5 grid recorded 0.60), the man in crimson behind him 0.43, D08's two near-doubles 0.42 and 0.38, D04's
bearded deity 0.45. Faces passed by eye sat just above the line (P07's final friend 0.41, D04 0.37-0.40), so the line
starts an eye review, not a retake. See eval_utils/README.md.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md, "Lookalikes"); Tianmu's numbers are in the case
file, .claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Lookalikes").
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

import cv2
import numpy as np

from eval_utils._common import default_work
from eval_utils.idscan import cos, faces, feat, references, sheets, shot_table

VIDEO = (".mp4", ".mov", ".mkv", ".webm")


def shot_id(path):
    m = re.match(r"[A-Za-z0-9]+", Path(path).name)
    return m.group(0) if m else Path(path).stem


def video_frames(path, first=0, count=None, step=12, size=(1920, 1080)):
    """Every step-th frame from `first` (count frames at most), as BGR at size, with its frame number in the file."""
    w, h = size
    sel = f"gte(n\\,{first})*not(mod(n-{first}\\,{step}))" + (f"*lt(n\\,{first + count})" if count else "")
    proc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", f"select={sel},scale={w}:{h}",
                             "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    k = 0
    while True:
        buf = proc.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        yield first + k * step, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
        k += 1


def ids(text):
    return [x for x in text.replace(" ", ",").split(",") if x]


def frame_scores(img, allref, min_face):
    """[(score, box)] for every face in the frame wide enough to judge, best first."""
    out = []
    for f in faces(img):
        if f[2] < min_face:
            continue
        out.append((max(cos(feat(img, f), r) for r in allref), [int(v) for v in f[:4]]))
    return sorted(out, key=lambda x: -x[0])


def judge(frames, allref, min_face, lead_absent, line):
    """Per shot: the highest non-lead face over its frames, and the lead's best."""
    res = {"frames": 0, "faces": 0, "lead": None, "lead_absent": lead_absent, "other": None, "other_frame": None,
           "other_box": None, "two_over_line": False}
    for n, img in frames:
        res["frames"] += 1
        sc = frame_scores(img, allref, min_face)
        res["faces"] = max(res["faces"], len(sc))
        if not sc:
            continue
        others = sc if lead_absent else sc[1:]
        if not lead_absent:
            res["lead"] = max(res["lead"] or -1.0, round(sc[0][0], 3))
        if sum(s >= line for s, _ in sc) >= 2:
            res["two_over_line"] = True
        if others and (res["other"] is None or others[0][0] > res["other"]):
            res["other"], res["other_frame"], res["other_box"] = round(others[0][0], 3), n, others[0][1]
    res["flag"] = bool((res["other"] is not None and res["other"] >= line) or res["two_over_line"])
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="*", help="stills or videos (shot id from the file name)")
    ap.add_argument("--clips", type=ids, default=[],
                    help="shot ids, comma-separated: <work>/clips/<ID>.mp4 over the span the cut shows")
    ap.add_argument("--cut", help="a cut; with --shots or --timeline, each shot's frames are read from it")
    ap.add_argument("--shots", help="the audit's shots.json (eval_utils.shots)")
    ap.add_argument("--timeline", help="a timeline.json to make the shot table from")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--sheet", action="append", help="a sheet of the lead (repeat for more; default <work>/stills/REF_libai.png, "
                                                          "and REF_libai_dream.png when it is there)")
    ap.add_argument("--lead-absent", type=ids, default=[],
                    help="shot ids, comma-separated, where the lead's face is not in the frame (every face is non-lead)")
    ap.add_argument("--step", type=int, default=12, help="video: look at one frame in every STEP (default 12)")
    ap.add_argument("--min-face", type=int, help="skip faces narrower than this (default 0 for stills, 70 for video)")
    ap.add_argument("--line", type=float, default=0.36, help="the lookalike line (default 0.36)")
    ap.add_argument("--out", type=Path, help="also write the results as JSON")
    a = ap.parse_args(argv)
    refs = references(sheets(a.sheet, a.work), quiet=True)
    allref = [r for rs in refs.values() for r in rs]
    absent = set(a.lead_absent)
    names = [Path(p).name for p in a.files]
    label = lambda p: Path(p).name if names.count(Path(p).name) == 1 else f"{Path(p).parent.name}/{Path(p).name}"
    jobs = []   # (name, shot, frames iterator, is video)
    for p in a.files:
        sid = shot_id(p)
        if p.lower().endswith(VIDEO):
            jobs.append((label(p), sid, video_frames(p, step=a.step), True))
        else:
            im = cv2.imread(p)
            if im is None:
                raise SystemExit(f"cannot read {p}")
            im = cv2.resize(im, (1920, 1080)) if im.shape[1] != 1920 else im   # as idstill.py
            jobs.append((label(p), sid, iter([(0, im)]), False))
    if a.clips:
        tl = json.loads((a.work / "timeline.json").read_text())
        fps, by_id = tl.get("fps", 24), {s["id"]: s for s in tl["shots"]}
        for sid in a.clips:
            s = by_id[sid]
            n = int(round((s.get("head", 0) + s["dur"] + s.get("tail", 0)) * fps))
            jobs.append((f"clip {sid}", sid, video_frames(a.work / "clips" / f"{sid}.mp4", int(s.get("clip_in") or 0), n,
                                                         a.step), True))
    if a.cut:
        for s in shot_table(a.shots, a.timeline):
            f0, f1 = s["frames"]
            jobs.append((f"cut {s['id']}", s["id"], video_frames(a.cut, f0, f1 - f0 + 1, a.step), True))
    if not jobs:
        ap.error("nothing to look at: give files, --clips or --cut")
    res = {}
    for key, sid, frames, is_video in jobs:
        min_face = a.min_face if a.min_face is not None else (70 if is_video else 0)
        r = {"shot": sid, **judge(frames, allref, min_face, sid in absent, a.line)}
        res[key] = r
        lead = "absent" if r["lead_absent"] else (f"{r['lead']:.3f}" if r["lead"] is not None else "-")
        other = f"{r['other']:.3f}@{r['other_frame']} box {r['other_box']}" if r["other"] is not None else "no other face"
        print(f"{key:24s} {'FLAG' if r['flag'] else 'ok  '} faces {r['faces']:2d}  lead {lead:>6s}  highest other {other}"
              + ("  (two faces over the line in one frame)" if r["two_over_line"] else ""))
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
