"""Look regression: has a retake drifted away from the look that was approved?

Catches: a retake or a re-grade that changes the film's look while fixing something else. On Tianmu the dream
retakes came back at mean saturation 69-106 where the approved dream frames had 32-61 (about 1.8x); the owner saw
"over-saturated" on the page before any check did. Saturation, its bright end and the light level are what moved.

How: per shot, the frames shown are read (a still whole; a video one frame in every --step, over the span the cut
shows when --work has a timeline with the shot: from clip_in, head + dur + tail). For each it takes OpenCV's HSV S
channel (0-255): the mean and the 95th percentile, and the mean luma (Rec. 709 Y', 0-255). The shot's value is the mean
over its frames. The new take is compared with the approved take of the same shot (files are paired by shot id, the
file name's leading letters and digits: D04_now.jpg -> D04) and, if given, with a film look reference (one or more
approved frames of the film's look, pooled into one set of numbers). A ratio outside 1 +/- --limit (default 0.25)
is flagged. The flag sends the shot to an eye review next to the approved frame; it is not a verdict.

Inputs:  --new and --approved: stills or videos (paired by shot id); --reference (optional): stills or videos of the
         approved look; --work (optional): the work folder whose timeline.json gives each video's span.
Outputs: a table on stdout (per shot: the numbers, the ratios, the flag) and a summary (ranges, the overall and median
         saturation ratio); with --out, the same as JSON.

Run:     PYTHONPATH=. python -m eval_utils.look_regression --approved approved/D0?.jpg --new now/D0?.jpg
         PYTHONPATH=. python -m eval_utils.look_regression --work work/tianmu --approved keep/D04.mp4 \\
             --new work/tianmu/clips/D04.mp4 --reference approved/P01.jpg approved/D01.jpg --out checks/look.json

Status on Tianmu: written after the film (the case file's "Bars" row "Look regression" had no script). Checked on the
nine dream frames of the saturation page (approved D01-D09 against the retakes): saturation 32.6-61.2 -> 69.1-105.9,
overall ratio 1.82 (median 1.71), all nine flagged; the toned-down versions came back at 0.94 (one flag, D06's p95).
See eval_utils/README.md.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md, "Look regression"); Tianmu's numbers are in
the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Look regression").
"""
import argparse
import json
import re
import statistics
import subprocess
from pathlib import Path

import cv2
import numpy as np

VIDEO = (".mp4", ".mov", ".mkv", ".webm")


def shot_id(path):
    m = re.match(r"[A-Za-z0-9]+", Path(path).name)
    return m.group(0) if m else Path(path).stem


def video_frames(path, first=0, count=None, step=6):
    """Every step-th frame from `first` (count frames at most), BGR at the file's own size."""
    cap = cv2.VideoCapture(str(path))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    sel = f"gte(n\\,{first})*not(mod(n-{first}\\,{step}))" + (f"*lt(n\\,{first + count})" if count else "")
    proc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", f"select={sel}", "-vsync", "0",
                             "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    while True:
        buf = proc.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)


def frame_stats(img):
    """(saturation mean, saturation p95, luma mean) of one BGR frame: HSV S and Rec. 709 Y', both 0-255."""
    s = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[:, :, 1]
    hist = np.bincount(s.ravel(), minlength=256)
    p95 = int(np.searchsorted(np.cumsum(hist), 0.95 * s.size))
    b, g, r = (img[:, :, i].astype(np.float64) for i in range(3))
    return float(s.mean()), float(p95), float((0.2126 * r + 0.7152 * g + 0.0722 * b).mean())


def spans(work):
    """{shot: (first frame, frame count)} from <work>/timeline.json, or {}."""
    if not work or not (Path(work) / "timeline.json").exists():
        return {}
    tl = json.loads((Path(work) / "timeline.json").read_text())
    fps = tl.get("fps", 24)
    return {s["id"]: (int(s.get("clip_in") or 0), int(round((s.get("head", 0) + s["dur"] + s.get("tail", 0)) * fps)))
            for s in tl["shots"]}


def measure(paths, span, step):
    """Mean (sat, sat p95, luma) over every frame of the given files, and the frame count."""
    rows = []
    for p in paths:
        if str(p).lower().endswith(VIDEO):
            first, count = span.get(shot_id(p), (0, None))
            rows += [frame_stats(f) for f in video_frames(p, first, count, step)]
        else:
            im = cv2.imread(str(p))
            if im is None:
                raise SystemExit(f"cannot read {p}")
            rows.append(frame_stats(im))
    if not rows:
        raise SystemExit(f"no frames read from {paths}")
    m = np.mean(rows, axis=0)
    return {"sat": round(float(m[0]), 1), "sat_p95": round(float(m[1]), 1), "luma": round(float(m[2]), 1),
            "frames": len(rows)}


def ratios(new, base, limit):
    r = {k: round(new[k] / base[k], 3) if base[k] else None for k in ("sat", "sat_p95", "luma")}
    return r, [k for k, v in r.items() if v is not None and abs(v - 1) > limit]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--new", nargs="+", required=True, help="the new takes (stills or videos)")
    ap.add_argument("--approved", nargs="+", required=True, help="the approved takes, paired with --new by shot id")
    ap.add_argument("--reference", nargs="*", default=[], help="frames or clips of the film's approved look (pooled)")
    ap.add_argument("--work", type=Path, help="work folder: its timeline.json gives each video's span")
    ap.add_argument("--step", type=int, default=6, help="video: one frame in every STEP (default 6)")
    ap.add_argument("--limit", type=float, default=0.25, help="flag a ratio outside 1 +/- LIMIT (default 0.25)")
    ap.add_argument("--out", type=Path, help="also write the results as JSON")
    a = ap.parse_args(argv)
    span = spans(a.work)
    approved = {}
    for p in a.approved:
        approved.setdefault(shot_id(p), []).append(p)
    new = {}
    for p in a.new:
        new.setdefault(shot_id(p), []).append(p)
    ref = measure(a.reference, span, a.step) if a.reference else None
    res = {"limit": a.limit, "reference": ref, "shots": {}}
    print(f"{'shot':6s} {'approved sat/p95/luma':>22s}   {'new sat/p95/luma':>22s}   ratio sat  p95  luma"
          + ("   vs reference sat" if ref else ""))
    for sid in sorted(new):
        n = measure(new[sid], span, a.step)
        row = {"new": n}
        if sid in approved:
            o = measure(approved[sid], span, a.step)
            r, moved = ratios(n, o, a.limit)
            row.update(approved=o, ratio=r, moved=moved)
        else:
            o, r, moved = None, None, []
            row.update(approved=None, ratio=None, moved=[], note="no approved take")
        if ref:
            rr, rmoved = ratios(n, ref, a.limit)
            row.update(ratio_reference=rr, moved_reference=rmoved)
        row["flag"] = bool(moved or (ref and row["moved_reference"]))
        res["shots"][sid] = row
        fmt = lambda x: f"{x['sat']:6.1f} {x['sat_p95']:6.1f} {x['luma']:6.1f}" if x else f"{'-':>20s}"
        rs = f"{r['sat']:5.2f} {r['sat_p95']:5.2f} {r['luma']:5.2f}" if r else "  no approved take"
        print(f"{sid:6s} {fmt(o):>22s}   {fmt(n):>22s}   {rs}"
              + (f"   {row['ratio_reference']['sat']:5.2f}" if ref else "") + ("   FLAG " + ",".join(
                  moved + [f"ref:{k}" for k in row.get("moved_reference", [])]) if row["flag"] else ""))
    paired = [v for v in res["shots"].values() if v["approved"]]
    if paired:
        on, nn = [v["approved"]["sat"] for v in paired], [v["new"]["sat"] for v in paired]
        res["summary"] = {
            "approved_sat": [min(on), max(on)], "new_sat": [min(nn), max(nn)],
            "approved_sat_p95": [min(v["approved"]["sat_p95"] for v in paired),
                                 max(v["approved"]["sat_p95"] for v in paired)],
            "new_sat_p95": [min(v["new"]["sat_p95"] for v in paired), max(v["new"]["sat_p95"] for v in paired)],
            "sat_ratio_overall": round(sum(nn) / sum(on), 3),
            "sat_ratio_median": round(statistics.median(v["ratio"]["sat"] for v in paired), 3),
            "flagged": [k for k, v in res["shots"].items() if v["flag"]]}
        s = res["summary"]
        print(f"saturation approved {s['approved_sat'][0]}-{s['approved_sat'][1]} -> new {s['new_sat'][0]}-"
              f"{s['new_sat'][1]}; p95 {s['approved_sat_p95'][0]:.0f}-{s['approved_sat_p95'][1]:.0f} -> "
              f"{s['new_sat_p95'][0]:.0f}-{s['new_sat_p95'][1]:.0f}; ratio overall {s['sat_ratio_overall']}, "
              f"median {s['sat_ratio_median']}; flagged {len(s['flagged'])} of {len(res['shots'])}")
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
