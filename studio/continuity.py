"""Generate a review queue for the joins in an edit. Decisions require seeing and hearing the footage."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from statistics import median
import subprocess

from . import ROOT

FIELDS = ("intent", "outgoing_action", "incoming_action", "sound_bridge", "decision", "evidence")
OPTIONS = {"keep", "intentional_break", "recut", "remix", "pickup", "regenerate_pair", "restage"}


def joins(tl):
    fps = float(tl["fps"])
    duration = float(tl["duration"])
    shots = tl["shots"]
    if not (math.isfinite(fps) and fps > 0 and math.isfinite(duration) and duration > 0 and len(shots) >= 2):
        raise ValueError("Need a valid frame rate, duration and at least two shots.")
    sec = [float(s["start"]) for s in shots]
    if not all(0 <= t < duration for t in sec) or any(b <= a for a, b in zip(sec, sec[1:])):
        raise ValueError("Invalid or non-chronological shot starts.")
    events = tl.get("vo", [])
    out = []
    for n, (left, right) in enumerate(zip(shots, shots[1:]), 1):
        t = sec[n]
        frame = round(t * fps)
        end = float(left["start"]) + float(left["dur"])
        row = dict(index=n, outgoing=left["id"], incoming=right["id"], frame=frame,
                   transition=right.get("trans", "cut"), overlap_frames=round(right.get("xfade", 0) * fps),
                   gap_frames=frame - round(end * fps),
                   voice_across=[v["id"] for v in events if v["t"] < t < v["t"] + v["dur"]],
                   context=[max(0.0, t - 3), min(duration, t + 3)])
        row.update(dict.fromkeys(FIELDS, ""))
        row.update(entry_state="", exit_state="", motion_prompt="", acceptance_test="")
        out.append(row)
    intervals = [b - a for a, b in zip(sec, sec[1:])]
    return {"fps": fps, "seconds": duration, "shot_count": len(shots),
            "median_start_interval": round(median(intervals), 3),
            "decisions": sorted(OPTIONS), "joins": out}


def audit(tl, report):
    expected = joins(tl)
    errors = []
    rows = report["joins"]
    if len(rows) != len(expected["joins"]) or report["fps"] != expected["fps"] or report["seconds"] != expected["seconds"]:
        return ["The timeline changed. Reconcile the review against the current cut."]
    for target, row in zip(expected["joins"], rows):
        i = target["index"]
        if any(row.get(k) != value for k, value in target.items() if value != ""):
            errors.append(f"{i}: stale boundary, review the current cut")
        if row.get("decision") not in OPTIONS:
            errors.append(f"{i}: classify the join")
        keys = list(FIELDS)
        if row.get("decision") in {"pickup", "regenerate_pair", "restage"}:
            keys += ["entry_state", "exit_state", "motion_prompt", "acceptance_test"]
        missing = [k for k in keys if not str(row.get(k) or "").strip()]
        if missing:
            errors.append(f"{i}: missing " + ", ".join(missing))
    return errors


def preview(movie, report, out):
    """Extract moving context with the original sound, only from a matching local review export."""
    meta = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(movie)
    ]))
    kinds = {s["codec_type"] for s in meta["streams"]}
    if not {"video", "audio"} <= kinds or abs(float(meta["format"]["duration"]) - report["seconds"]) > 0.25:
        raise ValueError("Supply a picture-and-sound export of this exact cut.")
    out.mkdir(parents=True, exist_ok=False)
    for row in report["joins"]:
        start, end = row["context"]
        subprocess.run(["ffmpeg", "-nostdin", "-n", "-loglevel", "error", "-ss", str(start), "-i", str(movie),
                        "-t", str(end - start), "-map", "0:v:0", "-map", "0:a:0", "-vf", "scale=-2:540",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-c:a", "aac", "-b:a", "160k",
                        str(out / f"join-{row['index']:03d}.mp4")], check=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("timeline", type=Path)
    p.add_argument("report", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check completeness, not artistic quality")
    mode.add_argument("--movie", type=Path, help="Extract moving previews from the matching export")
    a = p.parse_args(argv)
    work = ROOT / "work"
    if work.is_symlink() or not a.report.resolve().is_relative_to(work):
        p.error("Keep the report and previews under ignored work/.")
    tl = json.loads(a.timeline.read_text(encoding="utf-8"))
    if a.check:
        errors = audit(tl, json.loads(a.report.read_text(encoding="utf-8")))
        for entry in errors:
            print(entry)
        return int(bool(errors))
    report = joins(tl)
    a.report.parent.mkdir(parents=True, exist_ok=True)
    with a.report.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")
    if a.movie:
        preview(a.movie.resolve(strict=True), report, a.report.with_suffix(".previews"))
    print(len(report["joins"]), "joins to review. Also watch each full sequence at speed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
