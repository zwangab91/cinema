"""Colour match across cuts: measure the shots a review flagged and pull each part way toward its anchors' colour.

Catches: a shot whose colour jumps against its neighbours (a saturated royal-blue shot between two teal-grey ones; a
bright day between two pre-dawn shots). It measures, and (without --dry-run) writes the fix: an ASC CDL per shot in
production.json "grade". It does NOT check a take against the approved look: that is look_regression.py.

How: for each shot it reads the frames the cut shows (from clip_in, head + dur + tail, every 6th frame at 320x180):
mean R, G, B, mean luma (Rec. 709) and mean chroma. A shot that moves is pulled part of the way toward its anchors'
mean (the median when there are more than two anchors): per-channel slope (target / own) ** K and saturation (target
chroma / own chroma) ** K, slopes clamped to 0.8-1.25 and saturation to 0.8-1.2, offset 0, power 1. A shot already
within 2 % is left ungraded; a mover that no longer needs a grade loses its old one.

Inputs:  the work folder's clips/<ID>.mp4, timeline.json and production.json; the groups (--groups FILE: a JSON list of
         [[movers...], [anchors...]]; default Tianmu's round 7 groups below).
Outputs: one line per graded shot on stdout; <work>/checks/grade_match.json (or --out): K, groups, stats, report (before,
         after and the grade). Without --dry-run, production.json "grade" is rewritten; its old copy is kept once as
         --keep (default <work>/production.grade_pre.json). Run studio.timeline after a write.

Run:     PYTHONPATH=. python -m eval_utils.grade_match --work work/tianmu --dry-run

Status on Tianmu: used during the film (round 6, then again in round 7 on the new clips, this version), on the shots the
re-audit flagged. Nothing checked the result against the approved look; the owner later found the film oversaturated.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Catalogue of checks", "Colour".
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from eval_utils._common import checks_dir, default_work

K = 0.5                                   # how far toward the anchors: half way
SLOPE = (0.8, 1.25)
SAT = (0.8, 1.2)
LUMA = np.array([0.2126, 0.7152, 0.0722])

# Tianmu's setting: (shots that move, their anchors), from the round 6 re-audit's notes (r6_checks/new_issues_all.json),
# as run in round 7. A new film passes --groups.
TIANMU_GROUPS = [
    (["B04"], ["B03", "B05"]),            # one moonlit flight: B04 the saturated royal blue between two teal-grey shots
    (["B07"], ["B06", "B08"]),            # B07 a bright day between two pre-dawn shots
    (["C03", "C04", "C05", "C06", "C07", "C08", "C09"], ["C03", "C04", "C05", "C06", "C07", "C08", "C09"]),  # one storm
    (["E04", "E05"], ["E04", "E05"]),     # the same dawn lake, cold mist against warm sunrise: meet half way
    (["E07"], ["E06", "F01"]),            # E07 flat and cool after E06's sunrise
    (["F07"], ["F06"]),                   # the summit and the ridge, one morning
    (["P03"], ["P02"]),                   # the same hall from the reverse angle
    (["P07", "P08"], ["P06"]),            # the pavilion at night (round 7: P08 too, all three shots new)
    (["D01"], ["D02"]),                   # the fairyland's first two shots, one light
]


def frames(work, sid, shot):
    fps = 24
    n0 = int(shot.get("clip_in") or 0)
    n = int(round((shot["head"] + shot["dur"] + shot["tail"]) * fps))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(work / "clips" / f"{sid}.mp4"), "-vf",
                          f"select='between(n\\,{n0}\\,{n0 + n - 1})*not(mod(n\\,6))',scale=320:180", "-vsync", "0",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 180, 320, 3).astype(np.float32) / 255


def stats(f):
    y = f @ LUMA
    chroma = np.abs(f - y[..., None]).mean()
    return {"rgb": [round(float(v), 4) for v in f.reshape(-1, 3).mean(0)], "luma": round(float(y.mean()), 4),
            "chroma": round(float(chroma), 4)}


def apply(f, g):
    x = np.clip(f * np.array(g["slope"]) + np.array(g["offset"]), 0, 1) ** np.array(g["power"])
    y = x @ LUMA
    return np.clip(y[..., None] + g["sat"] * (x - y[..., None]), 0, 1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--groups", type=Path, help="JSON list of [[movers], [anchors]] (default: Tianmu's round 7 groups)")
    ap.add_argument("--k", type=float, default=K, help="how far toward the anchors (default 0.5, half way)")
    ap.add_argument("--dry-run", action="store_true", help="measure and report; do not touch production.json")
    ap.add_argument("--out", type=Path, help="report JSON (default <work>/checks/grade_match.json)")
    ap.add_argument("--keep", type=Path, help="old copy of production.json (default <work>/production.grade_pre.json)")
    a = ap.parse_args(argv)
    WORK, k_ = a.work, a.k
    GROUPS = [tuple(g) for g in json.loads(a.groups.read_text())] if a.groups else TIANMU_GROUPS
    dry = a.dry_run
    tl = json.loads((WORK / "timeline.json").read_text())
    shots = {s["id"]: s for s in tl["shots"]}
    need = sorted({s for m, an in GROUPS for s in m + an})
    missing = [s for s in need if s not in shots]
    if missing:
        raise SystemExit(f"not in {WORK / 'timeline.json'}: {missing}; give this film's groups with --groups")
    st = {sid: stats(frames(WORK, sid, shots[sid])) for sid in need}   # one shot in memory at a time

    class _Lazy(dict):
        def __missing__(self, sid):
            self.clear()
            self[sid] = frames(WORK, sid, shots[sid])
            return self[sid]
    fr = _Lazy()
    grades, report = {}, {}
    for movers, anchors in GROUPS:
        tgt_rgb = np.median([st[x]["rgb"] for x in anchors], axis=0) if len(anchors) > 2 else np.mean([st[x]["rgb"] for x in anchors], axis=0)
        tgt_chroma = float(np.median([st[x]["chroma"] for x in anchors]))
        for sid in movers:
            own = np.array(st[sid]["rgb"])
            slope = np.clip((tgt_rgb / np.maximum(own, 1e-3)) ** k_, *SLOPE)
            # the saturation is set on the graded frames: the slopes change the chroma too
            g = {"slope": [round(float(v), 4) for v in slope], "offset": [0.0, 0.0, 0.0], "power": [1.0, 1.0, 1.0], "sat": 1.0}
            c_after_slope = stats(apply(fr[sid], g))["chroma"]
            c_goal = st[sid]["chroma"] * (tgt_chroma / max(st[sid]["chroma"], 1e-3)) ** k_
            g["sat"] = round(float(np.clip(c_goal / max(c_after_slope, 1e-3), *SAT)), 4)
            if all(abs(v - 1) < 0.02 for v in g["slope"]) and abs(g["sat"] - 1) < 0.02:
                continue  # already close: leave it ungraded
            grades[sid] = g
            report[sid] = {"anchors": anchors, "target": {"rgb": [round(float(v), 4) for v in tgt_rgb], "chroma": round(tgt_chroma, 4)},
                           "before": st[sid], "after": stats(apply(fr[sid], g)), "grade": g}
    for sid, r in report.items():
        print(f"{sid}: luma {r['before']['luma']:.3f} -> {r['after']['luma']:.3f}  chroma {r['before']['chroma']:.3f} -> "
              f"{r['after']['chroma']:.3f}  rgb {r['before']['rgb']} -> {r['after']['rgb']}  (target {r['target']['rgb']})")
    out = a.out or checks_dir(WORK) / "grade_match.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"K": k_, "groups": GROUPS, "stats": st, "report": report}, indent=1))
    if dry:
        return
    prod_p = WORK / "production.json"
    keep = a.keep or WORK / "production.grade_pre.json"
    if not keep.exists():
        keep.write_text(prod_p.read_text())
    prod = json.loads(prod_p.read_text())
    # a mover that no longer needs a grade loses its old one (round 6 merged, which kept stale grades)
    movers = {s for m, an in GROUPS for s in m}
    kept = {k: v for k, v in (prod.get("grade") or {}).items() if k not in movers}
    dropped = sorted(k for k in (prod.get("grade") or {}) if k in movers and k not in grades)
    print("dropped stale grades:", dropped)
    prod["grade"] = {**kept, **grades}
    prod_p.write_text(json.dumps(prod, indent=1) + "\n")
    print(f"graded {len(grades)} shots in {prod_p}")


if __name__ == "__main__":
    main()
