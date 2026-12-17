"""Check each mended clip against its original: double steps left, half steps added.

Catches: a mend (studio/mend.py) that missed a dropped frame, or put a frame where none was missing (in Tianmu the
first mend placed frames up to 4 frames off).

How: studio.mend's frame-to-frame change; each change against the median of the 9 around it. A double step is a ratio
>= 1.45 with both neighbours < 1.18 (a frame still missing); a half step is two neighbouring ratios both between 0.3
and 0.68 (a frame inserted where nothing was missing). Before (the original kept by the mend) and after.

Inputs:  the work folder: clips/<shot>.mp4 (mended), clips/mended.json (its "replaced" entry names the original).
Outputs: one line per shot on stdout; <work>/checks/mend_verify.json (or --out):
         {shot: {before: {frames, double, half}, after: {...}, gaps}}.

Run:     PYTHONPATH=. python -m eval_utils.mend_verify work/tianmu P03 A04 B02

Status on Tianmu: used during the film (round 7), after audit3 found the round 6 mend misplaced: P03 7->0, A04 9->0,
B02 10->0 and more; the residues kept were real flashes or sub-pixel steps on near-still frames.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Dropped frames, after the mend").
"""
import argparse
import json
from pathlib import Path

import numpy as np

from studio.mend import change
from eval_utils._common import checks_dir


def ratio(d):
    pad = np.pad(d, 4, mode="edge")
    local = np.array([np.median(pad[i:i + 9]) for i in range(len(d))])
    return d / np.maximum(local, 1e-6)


def score(path):
    d = change(path)
    r = ratio(d)
    dbl = [int(k) for k in range(2, len(r) - 2) if r[k] >= 1.45 and r[k - 1] < 1.18 and r[k + 1] < 1.18]
    half = [int(k) for k in range(1, len(r) - 1) if 0.3 < r[k] < 0.68 and 0.3 < r[k + 1] < 0.68]
    return {"frames": len(d) + 1, "double": dbl, "half": half}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("work", type=Path, help="the film's work folder")
    ap.add_argument("shots", nargs="+")
    ap.add_argument("--out", type=Path, help="output JSON (default <work>/checks/mend_verify.json)")
    a = ap.parse_args(argv)
    work = a.work
    notes_p = work / "clips/mended.json"
    notes = json.loads(notes_p.read_text()) if notes_p.exists() else {}
    out = {}
    for shot in a.shots:
        n = notes.get(shot, {})
        orig = work / n["replaced"] if isinstance(n.get("replaced"), str) else None
        after = score(work / f"clips/{shot}.mp4")
        before = score(orig) if orig and orig.exists() else None
        out[shot] = {"before": before, "after": after, "gaps": n.get("gaps")}
        b = before or {"double": [], "half": []}
        print(f"{shot}: double {len(b['double'])} -> {len(after['double'])} {after['double'][:8]}; "
              f"half {len(b['half'])} -> {len(after['half'])} {after['half'][:8]}", flush=True)
    out_p = a.out or checks_dir(work) / "mend_verify.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
